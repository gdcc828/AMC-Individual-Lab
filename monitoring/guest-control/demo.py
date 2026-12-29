"""Rehearse the same bounded call on the real lab; never restart the call on error."""
import argparse
import base64
from contextlib import contextmanager
import json
from pathlib import Path
import shlex
import signal
import struct
import time
from urllib.request import urlopen

from console import Console, console_lock
from metrics import AsteriskState, asterisk_channels, call_id, channelstats_diagnostic, require_asterisk_idle
from probe import CONTACTS, CONTROL, STATS, stamp
from traffic import start

CALL_FILE = Path(__file__).resolve().parent / '.runtime' / 'demo-call.json'


@contextmanager
def node(name):
    with console_lock(name), Console(name) as conn:
        yield conn


def ready(a):
    clients = a.linux(CONTACTS)
    if not all(any(f'{ext}/sip:' in line and ' Avail ' in line for line in clients.splitlines()) for ext in (1001, 1002)):
        raise RuntimeError('both contacts must be registered and available')
    require_asterisk_idle(a.linux(STATS))


def audio(a, enable):
    ready(a)
    if enable:
        if a.linux('cd ~/voip-lab && grep -E "^--play-file=" 1001.cfg || true'):
            if a.linux('cd ~/voip-lab && test -f 1001.cfg.pre-dashboard && echo ready || true') == 'ready':
                return
            raise RuntimeError('PJSUA already has unrelated playback configuration')
        code = ('import math,struct,wave;w=wave.open("dashboard-tone.wav","wb");w.setparams((1,2,8000,0,"NONE",""));'
                'w.writeframes(b"".join(struct.pack("<h",int(5000*math.sin(2*math.pi*440*i/8000))) for i in range(8000)));w.close()')
        change = ('test ! -e 1001.cfg.pre-dashboard && cp -p 1001.cfg 1001.cfg.pre-dashboard && '
                  f'python3 -c {shlex.quote(code)} && '
                  'printf "\\n--play-file=%s/dashboard-tone.wav\\n--auto-play\\n" "$PWD" >> 1001.cfg')
    else:
        if not a.linux('cd ~/voip-lab && test -f 1001.cfg.pre-dashboard && echo yes || true'):
            return
        change = 'mv 1001.cfg.pre-dashboard 1001.cfg && rm -f dashboard-tone.wav'
    a.linux('cd ~/voip-lab && python3 voip.py stop && if test -f 1001.wav; then '
            'cp -p 1001.wav "1001.$(date -u +%Y%m%dT%H%M%SZ).wav"; fi', 5)
    try:
        a.linux('cd ~/voip-lab && ' + change)
    finally:
        stamp(a.linux(CONTROL + ' start', 5))


def snapshot():
    with urlopen('http://127.0.0.1:9786/metrics', timeout=2) as response:
        return response.read().decode()


def capture(b):
    b.linux('''(umask 077; nohup sudo -n timeout 12 tcpdump -U -i eth1 -c 16 -w - 'udp and src host 10.10.10.10 and src portrange 10000-10100 and dst host 10.10.30.10 and udp[4:2] = 180' > /tmp/voip-dashboard.pcap 2>/dev/null < /dev/null &)''')


def verify_audio(b):
    raw = base64.b64decode(b.linux('base64 /tmp/voip-dashboard.pcap'))
    if raw[:4] != bytes.fromhex('d4c3b2a1') or struct.unpack_from('<I', raw, 20)[0] != 1:
        raise ValueError('unexpected capture format')
    offset = 24
    timestamps, tones = [], 0
    while offset < len(raw):
        size = struct.unpack_from('<I', raw, offset + 8)[0]
        frame = raw[offset + 16:offset + 16 + size]
        offset += 16 + size
        if frame[12:14] != b'\x08\x00':
            continue
        rtp_offset = 14 + (frame[14] & 15)*4 + 8
        packet = frame[rtp_offset:]
        if len(packet) != 172 or packet[0] != 0x80 or packet[1] & 127:
            continue
        timestamps.append(struct.unpack_from('!I', packet, 4)[0])
        payload = packet[12:]
        changes = sum(bool((a ^ b) & 128) for a, b in zip(payload, payload[1:]))
        tones += 16 <= changes <= 19 and any(value not in (0x7f, 0xff) for value in payload)
    consecutive = sum((b - a) % 2**32 == 160 for a, b in zip(timestamps, timestamps[1:]))
    if len(timestamps) < 10 or consecutive < 8 or tones < 6:
        raise RuntimeError('capture did not verify PCMU / 20 ms and the 440 Hz tone at SIP-C')
    stamp(f'SIP-C eth1: {len(timestamps)} PCMU RTP packets with 160-octet payloads; {consecutive} timestamp increments of 160; {tones} packets consistent with a 440 Hz tone')


def monitoring_ready(data):
    if not any(line.startswith('voip_wan_cml_limit_kbps{') and float(line.split()[-1]) == 125 for line in data.splitlines()):
        raise RuntimeError('CML operational limit of 125 kbps not confirmed')
    if sum(line.startswith('voip_source_up{') and line.endswith(' 1') for line in data.splitlines()) != 6:
        raise RuntimeError('collector has unhealthy sources')


def saved_call(a):
    if not CALL_FILE.exists():
        raise RuntimeError('no saved demo call; use the call command first')
    if call_id(a.linux(STATS)) != tuple(json.loads(CALL_FILE.read_text())):
        raise RuntimeError('the active bridge does not match the saved demo call')


def confirm_call(a, on_dial=lambda: None, attempts=10):
    on_dial()
    a.linux(CONTROL + ' call 1001 1002')
    for _ in range(attempts):
        time.sleep(.35)
        if pair := call_id(a.linux(STATS)):
            return pair
    raise RuntimeError('no confirmed demo bridge; inspect Asterisk before retrying')


def hangup_owned(a, pair):
    text = a.linux(STATS)
    current = asterisk_channels(text)
    if current.state is AsteriskState.IDLE:
        return False
    if current.state is AsteriskState.UNKNOWN:
        raise RuntimeError(f'Asterisk call state unknown; leaving it alone ({channelstats_diagnostic(text)})')
    if pair is None or current.pair != pair:
        raise RuntimeError('the active bridge does not match the owned call; leaving it alone')
    a.linux(CONTROL + ' hangup 1001')
    return True


def udp_ready(data):
    monitoring_ready(data)
    lines = data.splitlines()
    if any(line.startswith('voip_iperf_active{') and line.endswith(' 1') for line in lines):
        raise RuntimeError('an iperf3 test is already active')
    if not any(line.startswith('voip_rtp_rx_pps{') for line in lines):
        raise RuntimeError('wait for the voice-only RTP baseline first')


def manual(action, kbps, seconds):
    with node('desktop-0') as a:
        if action == 'call':
            ready(a)
            if a.linux(CONTROL + ' status') != '1001 running' or not a.linux('grep -F -- --play-file= ~/voip-lab/1001.cfg || true'):
                raise RuntimeError('prepare 1001 with demo.py tone-on first')
            CALL_FILE.parent.mkdir(exist_ok=True)
            CALL_FILE.unlink(missing_ok=True)
            pair = confirm_call(a)
            CALL_FILE.write_text(json.dumps(pair))
            stamp('Demo call active', pair)
            return
        if action == 'stats':
            stamp(a.linux(STATS))
            return
        saved_call(a)
        if action == 'hangup':
            a.linux(CONTROL + ' hangup 1001')
            CALL_FILE.unlink()
            stamp('Demo call hung up')
        elif action == 'udp':
            udp_ready(snapshot())
            with node('SIP-C') as b:
                start(b, a, kbps, seconds)
            stamp(f'iperf3 connected on port 5203: desktop-0 → SIP-C, {kbps} kbps for {seconds} s')


def rehearse(kbps, seconds, check_packets):
    if not 10 <= kbps <= 180 or not 9 <= seconds <= 45:
        raise ValueError('allowed UDP range: 10–180 kbps and 9–45 seconds')
    monitoring_ready(snapshot())
    planned, pair = False, None
    try:
        with node('SIP-C') as b:
            if b.linux(CONTROL + ' status') != '1002 running' or not b.linux('command -v iperf3'):
                raise RuntimeError('SIP-C not ready')
            if check_packets:
                capture(b)
        with node('desktop-0') as a:
            ready(a)
            if a.linux(CONTROL + ' status') != '1001 running' or not a.linux('command -v iperf3'):
                raise RuntimeError('desktop-0 not ready')
            if not a.linux('grep -F -- --play-file= ~/voip-lab/1001.cfg || true'):
                raise RuntimeError('enable repeatable audio first: demo.py tone-on')
            planned = True
            pair = confirm_call(a, attempts=6)
            stamp('Voice only', pair)
        time.sleep(12)
        with node('desktop-0') as a, node('SIP-C') as b:
            if call_id(a.linux(STATS)) != pair:
                raise RuntimeError('test call no longer present')
            udp_ready(snapshot())
            if check_packets:
                verify_audio(b)
            start(b, a, kbps, seconds)
            stamp(f'Voice + UDP connected: {kbps} kbps target for {seconds} s')
        time.sleep(seconds + 2)
        stamp('Nominal UDP send period elapsed; waiting for the queue and final reports')
        time.sleep(45)
    finally:
        if planned:
            with node('desktop-0') as a:
                current = call_id(a.linux(STATS))
                if current is not None and current == pair:
                    a.linux(CONTROL + ' hangup 1001')
                    stamp('Demo call hung up')
                elif current is not None:
                    stamp('The active bridge does not match the demo call; leaving it alone')
    time.sleep(5)
    stamp(*[line for line in snapshot().splitlines() if 'voip_call_active' in line or 'voip_source_up' in line])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('tone-on', 'tone-off', 'call', 'stats', 'udp', 'hangup', 'run'))
    parser.add_argument('--kbps', type=int, default=60)
    parser.add_argument('--seconds', type=int, default=24)
    parser.add_argument('--check-packets', action='store_true')
    parser.add_argument('--presentation', action='store_true', help='own and run the complete presentation lifecycle')
    args = parser.parse_args()
    if args.presentation:
        if args.action != 'run' or (args.kbps, args.seconds) != (60, 24) or args.check_packets:
            parser.error('--presentation requires run, 60 kbps, 24 seconds, and no packet capture')
        import sys
        from presentation import run
        raise SystemExit(run(sys.modules[__name__]))
    if args.action == 'run':
        def terminate(*_):
            raise SystemExit(143)
        signal.signal(signal.SIGTERM, terminate)
        rehearse(args.kbps, args.seconds, args.check_packets)
    elif args.action in {'tone-on', 'tone-off'}:
        with node('desktop-0') as console:
            audio(console, args.action == 'tone-on')
    else:
        manual(args.action, args.kbps, args.seconds)
