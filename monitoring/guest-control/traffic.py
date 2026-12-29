"""Bounded one-shot iperf3 runs confined to the two VoIP lab endpoints."""
import time

from metrics import ParseError, udp_stream

PORT = 5203
RX_LOG = '/tmp/voip-dashboard-iperf-rx.jsonl'
TX_LOG = '/tmp/voip-dashboard-iperf-tx.jsonl'
MAX_LOG_BYTES = 32768
LISTENER = f"netstat -lnt | awk '$1 == \"tcp\" && $4 == \"10.10.30.10:{PORT}\" && $NF == \"LISTEN\" {{print \"ready\"}}'"


def wait_for(check, seconds, failure):
    deadline = time.monotonic() + seconds
    while True:
        value = check()
        if value:
            return value
        if time.monotonic() >= deadline:
            raise RuntimeError(failure)
        time.sleep(.1)


def launch(console, path, command):
    # Rename rather than copy/truncate: a late writer retains the old inode.
    console.linux(f'(umask 077; if test -e {path}; then '
                  f'previous=$(mktemp {path}.previous.XXXXXXXX) && mv -f {path} "$previous" || exit 1; '
                  f'fi; nohup timeout 70 {command} > {path} 2>&1 < /dev/null &)')


def start(receiver, sender, kbps, seconds):
    if not 10 <= kbps <= 180 or not 9 <= seconds <= 45:
        raise ValueError('allowed UDP range: 10–180 kbps and 9–45 seconds')
    if receiver.linux(LISTENER):
        raise RuntimeError('iperf3 receiver port is already in use')
    launch(receiver, RX_LOG, f'iperf3 -s -1 -B 10.10.30.10 -p {PORT} -i 3 --json-stream --forceflush')
    wait_for(lambda: receiver.linux(LISTENER), 2, 'iperf3 receiver did not bind')
    launch(sender, TX_LOG, f'iperf3 -c 10.10.30.10 -B 10.10.10.10 -p {PORT} -u -b {kbps}K -l 300 '
           f'-t {seconds} -i 3 --connect-timeout 2500 --json-stream --forceflush')

    def connected():
        tx = udp_stream(read_log(sender, TX_LOG), True)
        rx = udp_stream(read_log(receiver, RX_LOG), False)
        if tx and rx:
            if tx.ports != rx.ports[::-1]:
                raise ParseError('iperf3 sender and receiver connections do not match')
            return tx, rx
        return False

    try:
        return wait_for(connected, 3, 'iperf3 connection was not confirmed on both endpoints')
    except ParseError as error:
        raise RuntimeError(f'iperf3 startup failed: {error}') from None


def read_log(console, path):
    return read_live_log(console, path)[1]


def read_live_log(console, path):
    # Take the guest clock and a bounded prefix. Reject overflow instead of
    # dropping metadata or accidentally sampling an old interval.
    if path not in (RX_LOG, TX_LOG):
        raise ValueError('unexpected iperf3 log path')
    text = console.linux(f'date +%s; if test -f {path}; then '
                         f'printf "present\\n"; head -c {MAX_LOG_BYTES + 1} {path}; '
                         'else printf "missing\\n"; fi', strip=False)
    clock, _, rest = text.partition('\n')
    state, _, data = rest.partition('\n')
    if not clock.isascii() or not clock.isdigit() or state not in ('present', 'missing'):
        raise ParseError('invalid iperf3 log header')
    if len(data.encode()) > MAX_LOG_BYTES:
        raise ParseError('iperf3 log exceeds bounded read')
    return int(clock), data if state == 'present' else None
