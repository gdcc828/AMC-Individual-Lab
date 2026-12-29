"""Initial live survey (run without the collector owning the serial console)."""
from datetime import datetime, timezone
import time

from console import Console
from metrics import require_asterisk_idle

STATS = 'sudo -n asterisk -rx "pjsip show channelstats"'
CONTACTS = 'sudo -n asterisk -rx "pjsip show contacts"'
CONTROL = 'python3 ~/voip-lab/voip.py'
RX = "cd ~/voip-lab && n=$(wc -c < 1002.log) && timeout 1 sh -c \"printf 'dq\\\\n' > 1002.control\" && sleep .25 && tail -c +$((n+1)) 1002.log"
WAN = 'show interfaces Ethernet0/0 | include packets input|packets output'


def stamp(*items):
    print(datetime.now(timezone.utc).isoformat(timespec='milliseconds'), *items, flush=True)


if __name__ == '__main__':
    with Console('desktop-0') as a, Console('SIP-C') as b, Console('R2-IOL') as r:
        contacts, stats = a.linux(CONTACTS), a.linux(STATS)
        if not all(f'{ext} sip:' in contacts or f'{ext}/sip:' in contacts for ext in (1001, 1002)) or contacts.count('Avail ') != 2:
            raise SystemExit('Both registered and idle required')
        try:
            require_asterisk_idle(stats)
        except RuntimeError as error:
            raise SystemExit(str(error)) from None
        stamp(a.linux(CONTROL + ' status'), b.linux(CONTROL + ' status'), contacts, stats, r.ios(WAN))
        try:
            stamp(a.linux(CONTROL + ' call 1001 1002'))
            start = time.monotonic()
            for i in range(1, 11):
                time.sleep(max(0, start + 3*i - time.monotonic()))
                stamp(a.linux(STATS), b.linux(RX), r.ios(WAN))
        finally:
            stamp(a.linux(CONTROL + ' hangup 1001'))
        time.sleep(2)
        stamp(a.linux(STATS), b.linux(RX), r.ios(WAN))
