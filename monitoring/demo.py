#!/usr/bin/env python3
"""One bounded pilot demonstration. CML console is used for control only."""
import fcntl
import json
import os
import signal
import subprocess
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

URL = 'http://127.0.0.1:13000/d/amc-voip-qos-v2?kiosk&from=now-3m&to=now'
LAB_ID = os.environ['AMC_LAB_ID']
WAN_ID = os.environ['AMC_WAN_ID']


def query(expr):
    url = 'http://127.0.0.1:19090/api/v1/query?' + urlencode({'query': expr})
    with urlopen(url, timeout=4) as r:
        return [float(x['value'][1]) for x in json.load(r)['data']['result']]


def sample(label):
    metrics = {'calls': 'asterisk_calls_active', 'answered_channels': 'asterisk_channels{state="up"}',
               'offered_bps': 'pilot_wan_egress_bits_per_second{router="R1-IOL"}',
               'received_bps': 'pilot_wan_ingress_bits_per_second{router="R2-IOL"}',
               'rtp_pps': 'pilot_rtp_rx_packets_per_second', 'rtp_jitter_ms':'pilot_rtp_rx_jitter_ms',
               'rtcp_jitter_ms': 'pilot_rtcp_rx_jitter_ms', 'rtcp_loss_percent':'pilot_rtcp_rx_loss_percent',
               'udp_tx_bps':'pilot_udp_sender_bits_per_second', 'udp_rx_bps':'pilot_udp_receiver_bits_per_second'}
    out = {}
    for key, expr in metrics.items():
        try:
            v = query(expr)
            out[key] = round(v[0], 2) if len(v) == 1 else None
        except (OSError, ValueError, KeyError):
            out[key] = None
    print(label, json.dumps(out), flush=True)
    return out


def interruption(*_):
    raise KeyboardInterrupt


def main():
    # Reuse the lab's bounded guest control and iperf launcher, without its collector or presentation runner.
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    import console
    import importlib.util
    import traffic
    from virl2_client import ClientLibrary
    helper_path = Path(console.__file__).with_name('demo.py')
    spec = importlib.util.spec_from_file_location('amc_guest_controls', helper_path)
    controls = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controls)
    signal.signal(signal.SIGTERM, interruption)
    if sorted(query('up{job="pilot-router-snmp"}')) != [1,1] or query('asterisk_up') != [1]:
        raise SystemExit('Required WAN and AMI sources not ready; no call started.')
    print('Media source:', query('pilot_rtp_source_up'), 'UDP sources:', query('pilot_udp_source_up'), flush=True)
    client=ClientLibrary(os.environ['CML_URL'], os.environ['CML_USERNAME'], os.environ['CML_PASSWORD'],
        ssl_verify=os.getenv('CML_VERIFY_SSL','true').lower() in ('true','1','yes'))
    lab=client.join_existing_lab(LAB_ID)
    assert lab.title == 'VoIP-QoS-Analysis-v2'
    wan=next(x for x in lab.links() if x.id==WAN_ID)
    setting=wan.get_condition()
    assert setting['enabled'] and setting['operational']['bandwidth']==125
    console.LAB=lab.title
    traffic.RX_LOG, traffic.TX_LOG='/tmp/amc-v2-iperf-rx.jsonl','/tmp/amc-v2-iperf-tx.jsonl'

    with ExitStack() as stack:
        lock=stack.enter_context((Path.home()/'.config/amc-voip-qos-v2/demo.lock').open('a'))
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        a = stack.enter_context(console.Console('desktop-0'))
        b = stack.enter_context(console.Console('SIP-C'))
        controls.ready(a)
        assert all(not c.linux('pidof iperf3 || :') for c in (a,b))
        if os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY'):
            subprocess.Popen(['xdg-open',URL], stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        print(URL, flush=True)
        replay_from = int((time.time() - 10) * 1000)
        sample('Idle')
        pair=None
        valid=False
        try:
            pair=controls.confirm_call(a)
            time.sleep(30)
            voice=sample('Voice baseline')
            traffic.start(b,a,60,30)
            start=time.monotonic()
            time.sleep(18)
            load=sample('UDP load')
            time.sleep(max(0,30+45-(time.monotonic()-start)))
            recovery=sample('Voice recovery')
            def end(node,path):
                raw=traffic.read_log(node,path) or ''
                return next((e['data'] for row in raw.splitlines() if row.startswith('{')
                             and (e:=json.loads(row))['event']=='end'), None)
            sent, received=end(a,traffic.TX_LOG),end(b,traffic.RX_LOG)
            if sent and received:
                tx,rx=sent['sum_sent'],received['sum_received']
                print('iperf3 final',json.dumps({'tx_bps':tx['bits_per_second'], 'rx_bps':rx['bits_per_second'],
                    'tx_s':tx['seconds'],'rx_s':rx['seconds'],'lost_packets':rx['lost_packets'],
                    'rx_packets':rx['packets'],'lost_percent':rx['lost_percent']}),flush=True)
            valid=bool(sent and received and all(p['calls']==1 and p['answered_channels']==2 and
                       all(p[k] is not None for k in ('offered_bps','received_bps','rtp_pps','rtp_jitter_ms',
                                                       'rtcp_jitter_ms','rtcp_loss_percent')) for p in (voice,load,recovery))
                       and all(load[k] is not None for k in ('udp_tx_bps','udp_rx_bps')))
        finally:
            if pair is not None:
                controls.hangup_owned(a,pair)
            for c,path in ((a,traffic.TX_LOG),(b,traffic.RX_LOG)):
                c.linux(f'for p in $(pidof iperf3); do '
                        f'test "$(readlink /proc/$p/fd/1)" = {path} && kill "$p"; done; :')
            traffic.wait_for(lambda: '0 active channels' in a.linux('sudo -n asterisk -rx "core show channels count"'),6,'hangup not verified')
            traffic.wait_for(lambda: all(not c.linux('pidof iperf3 || :') for c in (a,b)),6,'traffic cleanup not verified')
            print('Owned call and workload cleaned up.', flush=True)
        print('Measurement verdict:', 'complete' if valid else 'incomplete (see missing samples above)',flush=True)
        print(f'Replay: {URL.split("?")[0]}?kiosk&from={replay_from}&to={int((time.time()+8)*1000)}', flush=True)
        return 0 if valid else 2


if __name__ == '__main__':
    raise SystemExit(main())
