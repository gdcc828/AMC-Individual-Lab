#!/usr/bin/env python3
"""Translate bounded TShark fields and native iperf3 JSONL into pilot metrics."""
import collections
import json
import math
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

RTP_FIELDS = ('frame.time_epoch', 'ip.src', 'ip.dst', 'udp.srcport', 'udp.dstport',
              'rtp.p_type', 'rtp.ssrc', 'rtp.seq', 'rtp.timestamp', 'rtcp.pt',
              'rtcp.rc', 'rtcp.ssrc.identifier', 'rtcp.ssrc.fraction',
              'rtcp.ssrc.cum_nr', 'rtcp.ssrc.jitter')
SIP_C, PBX = '10.10.30.10', '10.10.10.10'
RTP_FILTER = (f'(ip.src == {PBX} && ip.dst == {SIP_C} && rtp.p_type == 0) || '
              f'(ip.src == {SIP_C} && ip.dst == {PBX} && rtcp)')


def fields_args():
    return ['-n', '-l', '-Y', RTP_FILTER, '-T', 'fields', '-E', 'occurrence=a',
            *[x for f in RTP_FIELDS for x in ('-e', f)]]


class Media:
    def __init__(self):
        self.key = None
        self.last = 0
        self.arrivals = collections.deque(maxlen=400)
        self.jitter = 0.0
        self.previous = None
        self.rtcp = None
        self.highest = self.next = None
        self.seen = set()
        self.gaps = self.reordered = 0

    def packet(self, key, time_wall, seq, stamp, now):
        if self.key != key or now - self.last > 3:
            self.__init__()
            self.key = key
        if self.highest is None:
            self.highest = self.next = seq
        extended = self.highest + ((seq - self.highest + 32768) % 65536 - 32768)
        if extended > self.highest + 1024:
            self.__init__()
            self.key, self.highest, self.next = key, seq, seq
            extended = seq
        self.last = now
        # Rate counts wire observations, including duplicates. Sequence accounting does not.
        self.arrivals.append(time_wall)
        if extended < self.next or extended in self.seen:
            return
        if extended < self.highest:
            self.reordered += 1
        self.highest = max(extended, self.highest)
        self.seen.add(extended)
        if self.previous is not None:
            previous_time, previous_stamp = self.previous
            rtp_delta = (stamp - previous_stamp + 2**31) % 2**32 - 2**31
            d = abs((time_wall - previous_time) * 8000 - rtp_delta)
            self.jitter += (d - self.jitter) / 16
        self.previous = (time_wall, stamp)
        # Only declare a gap once it falls behind a 64-packet reordering horizon.
        while self.next <= self.highest - 64:
            if self.next not in self.seen:
                self.gaps += 1
            self.seen.discard(self.next)
            self.next += 1

    def fields(self, row, now):
        ts, src, dst, sport, dport, pt, ssrc, seq, stamp, rtcp_pt, rc, ids, fraction, loss, jitter = row
        if src == PBX and dst == SIP_C and pt == '0':
            self.packet((sport, dport, int(ssrc, 16)), float(ts), int(seq), int(stamp), now)
        elif src == SIP_C and dst == PBX and self.key and now - self.last < 3:
            # A single report block is unambiguous. Additional IDs can be SDES chunks.
            if rtcp_pt.split(',')[0] not in ('200', '201') or rc.split(',')[0] != '1':
                return
            if int(ids.split(',')[0], 16) != self.key[2] or any(',' in x for x in (fraction, loss, jitter)):
                return
            fraction = int(fraction)
            if 0 <= fraction <= 255:
                self.rtcp = (now, int(jitter) / 8, 100 * fraction / 256, int(loss))

    def metrics(self, now):
        if now - self.last > 3 or len(self.arrivals) < 2:
            return {}
        end = self.arrivals[-1]
        recent = [t for t in self.arrivals if end - t <= 3]
        data = {'pilot_rtp_rx_jitter_ms': self.jitter / 8,
                'pilot_rtp_rx_sequence_gaps': self.gaps,
                'pilot_rtp_rx_reordered_packets': self.reordered}
        if len(recent) >= 2 and end > recent[0]:
            data['pilot_rtp_rx_packets_per_second'] = (len(recent)-1) / (end-recent[0])
        if self.rtcp and now-self.rtcp[0] <= 12:
            data.update(zip(('pilot_rtcp_rx_jitter_ms', 'pilot_rtcp_rx_loss_percent',
                             'pilot_rtcp_rx_cumulative_lost_packets'), self.rtcp[1:]))
        return data


class Workload:
    def __init__(self, role):
        self.role = role
        self.running = False
        self.sample = self.final = None

    def event(self, obj, now):
        event, data = obj['event'], obj['data']
        if event == 'start':
            self.running = (data.get('test_start', {}).get('protocol') == 'UDP' and
                            abs(time.time()-data.get('timestamp', {}).get('timesecs', 0)) <= 10)
            self.sample = self.final = None
        elif self.running and event == 'interval':
            value = float(data['sum']['bits_per_second'])
            if math.isfinite(value) and value >= 0:
                self.sample = now, value
        elif self.running and event in ('end', 'error'):
            self.running, self.sample = False, None
            received = data.get('sum_received', {})
            if self.role == 'receiver' and event == 'end' and {'lost_packets','packets','lost_percent'} <= received.keys():
                self.final = now, {k:float(received[k]) for k in ('lost_packets','packets','lost_percent')}

    def metrics(self, now):
        data = {}
        if self.sample and now-self.sample[0] <= 7:
            data[f'pilot_udp_{self.role}_bits_per_second'] = self.sample[1]
        if self.final and now-self.final[0] <= 300:
            for name, value in self.final[1].items():
                data[f'pilot_udp_final_{name}'] = value
        return data


def main():
    from pathlib import Path

    media, tx, rx = Media(), Workload('sender'), Workload('receiver')
    health = dict(capture=False, sender=False, receiver=False)
    guard = threading.Lock()
    ssh = ['ssh', '-F', str(Path.home()/'.config/amc-voip-qos-v2/ssh_config'), '-T', '-oBatchMode=yes', '-oStrictHostKeyChecking=yes',
           '-oConnectTimeout=3', '-oServerAliveInterval=5', '-oServerAliveCountMax=2']

    def worker(name, host, command, consume, reset):
        if not host:
            return
        while True:
            try:
                with subprocess.Popen(ssh+[host, command], stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, text=True) as proc:
                    for line in proc.stdout:
                        line = line.rstrip('\r\n')
                        with guard:
                            if line == 'SOURCE_READY':
                                health[name] = True
                            elif health[name]:
                                try:
                                    consume(line, time.monotonic())
                                except (ValueError, KeyError, TypeError):
                                    continue
            except OSError:
                pass
            finally:
                with guard:
                    health[name] = False
                    reset()
            time.sleep(3)

    sipc = os.getenv('AMC_SIPC_SSH')
    desktop = os.getenv('AMC_DESKTOP_SSH')

    def live_media(line, now):
        fields = line.split('\t')
        if len(fields) == len(RTP_FIELDS) and abs(time.time() - float(fields[0])) <= 5:
            media.fields(fields, now)

    # Emit only decoded header fields. The capture runs at SIP-C with no file or packet mirroring.
    for spec in (('capture', sipc, 'capture', live_media, media.__init__),
                 ('sender', desktop, 'sender',
                  lambda l,n:tx.event(json.loads(l),n), lambda:tx.__init__('sender')),
                 ('receiver', sipc, 'receiver',
                  lambda l,n:rx.event(json.loads(l),n), lambda:rx.__init__('receiver'))):
        threading.Thread(target=worker, args=spec, daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != '/metrics':
                self.send_error(404)
                return
            with guard:
                now = time.monotonic()
                data = {**media.metrics(now), **tx.metrics(now), **rx.metrics(now)}
                body = [f'{k} {v}\n' for k,v in sorted(data.items())]
                body += [f'pilot_rtp_source_up {int(health["capture"])}\n']
                body += [f'pilot_udp_source_up{{role="{role}"}} {int(health[role])}\n' for role in ('sender','receiver')]
            self.send_response(200)
            self.send_header('Content-Type','text/plain; version=0.0.4')
            self.end_headers()
            self.wfile.write(''.join(body).encode())

        def log_message(self, *_):
            pass

    HTTPServer(('127.0.0.1', 19651), Handler).serve_forever()


if __name__ == '__main__':
    main()
