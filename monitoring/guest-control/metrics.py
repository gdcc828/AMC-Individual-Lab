"""Parsers for the live lab sources. An unrecognized observation is not zero."""
from dataclasses import dataclass
from enum import Enum
import json
import math
import re


class ParseError(ValueError):
    """A parser failure with a safe-to-log reason."""


class MediaInitializing(ParseError):
    """Recognized SIP-C report before its receive stream has a peer."""


class AsteriskState(Enum):
    IDLE = 'idle'
    BUSY = 'busy'
    UNKNOWN = 'unknown'


@dataclass(frozen=True)
class AsteriskChannels:
    state: AsteriskState
    pair: tuple[str, str] | None = None


# Cursor-position report: CSI row ; column R. The postflight sample actually
# contained a printable ^[ in place of ESC. Remove only complete line prefixes.
CURSOR_REPORT = r'(?:\x1b|\^\[)\[[1-9][0-9]{0,3};[1-9][0-9]{0,3}R'
CURSOR_PREFIX = re.compile(rf'^(?:[ \t]*{CURSOR_REPORT})+')
CHANNEL_HEADER = ('BridgeId ChannelId ........ UpTime.. Codec. Count Lost Pct Jitter Count Lost Pct Jitter RTT....').split()
CHANNEL_COUNTER = re.compile(r'(?:-?[0-9]+(?:\.[0-9]+)?%?|N/A|-)')


def normalize_channelstats(text):
    return '\n'.join(CURSOR_PREFIX.sub('', line).strip(' \t')
                     for line in text.replace('\r\n', '\n').split('\n')).strip(' \t\r\n')


def asterisk_channels(text):
    output = normalize_channelstats(text)
    if output == 'No objects found.':
        return AsteriskChannels(AsteriskState.IDLE)
    lines = [line for line in output.split('\n') if line]
    unknown = AsteriskChannels(AsteriskState.UNKNOWN)
    if len(lines) < 5 or (lines[0].split() != ['...........Receive.........', '.........Transmit..........']
                          or lines[1].split() != CHANNEL_HEADER or not re.fullmatch(r'=+', lines[2])):
        return unknown
    if lines[-1] != f'Objects found: {len(lines)-4}':
        return unknown
    grouped = {}
    for line in lines[3:-1]:
        fields = re.split(r'[ \t]+', line)
        if (len(fields) != 13 or not re.fullmatch(r'[A-Za-z0-9_-]+|\(None\)', fields[0])
                or not re.fullmatch(r'[A-Za-z0-9_.+@-]+', fields[1])
                or not re.fullmatch(r'[0-9]+:[0-9]{2}:[0-9]{2}', fields[2])
                or not re.fullmatch(r'[A-Za-z0-9_.+-]+', fields[3])
                or not all(CHANNEL_COUNTER.fullmatch(field) for field in fields[4:])):
            return unknown
        if fields[0] != '(None)':
            grouped.setdefault(fields[0], []).append(fields[1])
    pairs = [tuple(pair) for channels in grouped.values() if len(channels) == 2
             for pair in [sorted(channels)] if re.fullmatch(r'1001-[0-9a-f]+', pair[0])
             and re.fullmatch(r'1002-[0-9a-f]+', pair[1])]
    return AsteriskChannels(AsteriskState.BUSY, pairs[0] if len(pairs) == 1 else None)


def channelstats_diagnostic(text):
    """Keep terminal clues without logging arbitrary CLI text or channel IDs."""
    prefixes = []
    for match in re.finditer(CURSOR_REPORT, text):
        prefixes.append(ascii(match[0]))
        if len(prefixes) == 4:
            break
    controls = []
    for ch in text:
        if not ch.isprintable() and ch not in '\t\r\n' and ch not in controls:
            controls.append(ch)
            if len(controls) == 8:
                break
    return (f'chars={len(text)}, cursor_reports=[{", ".join(prefixes)}], '
            f'controls=[{", ".join(map(ascii, controls))}]; CLI text redacted')


def require_asterisk_idle(text):
    state = asterisk_channels(text).state
    if state is not AsteriskState.IDLE:
        reason = 'Asterisk has active channels' if state is AsteriskState.BUSY else 'Asterisk idle state unknown'
        raise RuntimeError(f'{reason} ({channelstats_diagnostic(text)})')


def call_id(text):
    observation = asterisk_channels(text)
    if observation.state is AsteriskState.UNKNOWN:
        raise ParseError(f'unrecognized Asterisk table ({channelstats_diagnostic(text)})')
    return observation.pair


def bounded_bytes(value):
    # PJSIP 2.16 pjsua_dump.c:good_number() truncates in decimal, not binary.
    if re.fullmatch(r'[0-9]+', value):
        return int(value), int(value)
    for suffix, pattern, scale, quantum in (
            ('K', r'([1-9][0-9]{0,2})\.([0-9])', 1000, 100),
            ('M', r'([1-9][0-9]*)\.([0-9]{2})', 1000000, 10000)):
        if value.endswith(suffix) and (parts := re.fullmatch(pattern, value[:-1])):
            first = int(parts[1])*scale + int(parts[2])*quantum
            return first, first + quantum - 1
    raise ValueError('unsupported PJSUA counter format')


def rtp_packet_count(count, payload, with_headers):
    if re.fullmatch(r'[0-9]+', count):
        return int(count)
    # Validated lab stream: 160 PCMU payload bytes per packet. PJSUA adds
    # a synthetic 40 bytes per packet to display the header-inclusive total.
    try:
        low, high = bounded_bytes(count)
        for field, size in ((payload, 160), (with_headers, 200)):
            first, last = bounded_bytes(field)
            low, high = max(low, (first + size - 1)//size), min(high, last//size)
    except ValueError:
        return None
    return low if low == high else None


RTP_FIXED = r'[0-9]+\.[0-9]{3}'  # PJSUA 2.16 dumps all five jitter columns with %7.3f.
RTP_JITTER = re.compile(rf'^[ \t]*jitter[ \t]*:(?:[ \t]+-?{RTP_FIXED}){{3}}'
                        rf'[ \t]+({RTP_FIXED})[ \t]+-?{RTP_FIXED}[ \t]*$', re.M)


def rtp(text):
    text = text.replace('\r\n', '\n')
    if 'No current call' in text:
        return None
    tag = re.search(r'(?m)^[ \t]*\[CONFIRMED\] To: <sip:1001@10\.10\.10\.10>;tag=(\S+)', text)
    report = re.split(r'(?m)^[ \t]*\[[A-Z_]+\] (?:To|From):', text[tag.end():], maxsplit=1)[0] if tag else ''
    media = re.search(r'(?m)^[ \t]*#[0-9]+ audio PCMU @8kHz, sendrecv, peer=(10\.10\.10\.10:10[01][0-9]{2}|-)[ \t]*$', report)
    block = re.split(r'(?m)^[ \t]*#[0-9]+ ', report[media.end():], maxsplit=1)[0] if media else ''
    rx = re.search(r'(?ms)^[ \t]*RX pt=0,[^\n]*\n(.*?)^[ \t]*TX pt=([^\n]*)', block)
    if not rx:
        raise ParseError('unrecognized SIP-C RX report')
    totals = re.search(r'(?m)^[ \t]*total (\S+)pkt (\S+)B \((\S+)B \+IP hdr\)(?=[ \t]|$)', rx[1])
    loss = re.search(r'(?m)^[ \t]*pkt loss=([0-9]+)(?=[ \t(]|$)', rx[1])
    jitter = RTP_JITTER.search(rx[1])
    if not (totals and loss and jitter) or not totals.start() < loss.start() < jitter.start():
        raise ParseError('unrecognized SIP-C RX report')
    try:
        last = float(jitter[1])
        if not math.isfinite(last) or last < 0:
            raise ValueError
        lost = int(loss[1])
        if media[1] != '-':
            return tag[1], rtp_packet_count(*totals.groups()), lost, last
    except ValueError:
        raise ParseError('invalid SIP-C RX numbers') from None
    # PJSUA 2.16 prints '-' before learning the RTP originator. Require a
    # complete zero-counter RX block with the formatter's explicit never state.
    if (re.match(r'^[ \t]*RX pt=0, last update:never[ \t]*\n', rx[0])
            and totals.groups() == ('0', '0', '0') and last == 0
            and re.fullmatch(r'[ \t]*pkt loss=0 \(0\.0%\), discrd=0 \(0\.0%\), '
                             r'dup=0 \(0\.0%\), reord=0 \(0\.0%\)[ \t]*',
                             rx[1][loss.start():].partition('\n')[0])
            and rx[2].rstrip(' \t') == '0, ptime=20, last update:never'):
        raise MediaInitializing('confirmed SIP-C stream awaiting its first RTP peer')
    raise ParseError('unrecognized SIP-C RX report')


def wan(text):
    counters = [re.search(rf'^\s*\d+ packets {direction}, (\d+) bytes,', text, re.M) for direction in ('input', 'output')]
    if not all(counters):
        raise ParseError('WAN octet counters missing')
    return tuple(int(match[1]) for match in counters)


@dataclass(frozen=True)
class UDPStream:
    timestamp: int
    ports: tuple
    interval: dict | None
    ended: bool

    def identity(self):
        return [self.timestamp, *self.ports]


@dataclass(frozen=True)
class UDPObservation:
    status: str
    active: int = 0
    kbps: float | None = None
    loss: float | None = None


def udp_stream(text, sender):
    """Read one complete start and the latest complete interval, if present."""
    if not text:
        return None
    events = []
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            if i == len(lines) - 1 and not line.endswith('\n') and line.startswith('{'):
                break  # concurrent read of an event still being written
            raise ParseError('malformed iperf3 JSONL') from None
        if not isinstance(row, dict) or row.get('event') not in ('start', 'interval', 'end', 'error'):
            raise ParseError('invalid iperf3 event')
        if row['event'] == 'error':
            raise ParseError('iperf3 reported an error')
        events.append(row)
    if not events:
        return None
    kinds = [row['event'] for row in events]
    if kinds[0] != 'start':
        raise ParseError('iperf3 start event missing')
    ended = kinds[-1] == 'end'
    if any(kind != 'interval' for kind in (kinds[1:-1] if ended else kinds[1:])):
        raise ParseError('invalid iperf3 event order')
    src, dst = ('10.10.10.10', '10.10.30.10') if sender else ('10.10.30.10', '10.10.10.10')
    try:
        start = events[0]['data']
        connection, = start['connected']
        ports = (connection['local_port'], connection['remote_port'])
        test = start['test_start']
        timestamp = start['timestamp']['timesecs']
        if ((connection['local_host'], connection['remote_host']) != (src, dst)
                or test['protocol'] != 'UDP' or test['reverse']
                or any(type(p) is not int or not 1 <= p <= 65535 for p in ports)
                or ports[1 if sender else 0] != 5203 or type(timestamp) is not int):
            raise ParseError('unexpected iperf3 flow')
        latest = events[-2 if ended else -1]
        interval = latest['data']['sum'] if latest['event'] == 'interval' else None
        if latest['event'] == 'interval' and not isinstance(interval, dict):
            raise ParseError('invalid iperf3 interval')
    except ParseError:
        raise
    except (KeyError, TypeError, ValueError):
        raise ParseError('incomplete iperf3 event fields') from None
    return UDPStream(timestamp, ports, interval, ended)


def udp(text, sender, now):
    if text is None:
        return UDPObservation('missing')
    return udp_observation(udp_stream(text, sender), sender, now)


def udp_observation(stream, sender, now):
    if stream is None:
        return UDPObservation('starting')
    since = now - stream.timestamp
    if since < -1:
        raise ParseError('iperf3 start timestamp is in the future')
    # CML queues can keep the receiver live several seconds after the sender stops.
    active = int(not stream.ended)
    if since >= 73:
        if stream.ended:
            return UDPObservation('idle')
        raise ParseError('expired iperf3 stream without end')
    interval = stream.interval
    if interval is None:
        return UDPObservation('starting' if active else 'idle', active)
    try:
        end, seconds, rate = (interval[key] for key in ('end', 'seconds', 'bits_per_second'))
        if (interval['sender'] is not sender or type(interval['omitted']) is not bool
                or any(type(n) not in (int, float) or not math.isfinite(n) or n < 0 for n in (end, seconds, rate))):
            raise ParseError('invalid iperf3 interval')
        loss = None
        if not sender:
            packets = interval['packets']
            if type(packets) is not int or packets < 0:
                raise ParseError('invalid iperf3 packet count')
            if packets:
                loss = interval['lost_percent']
                if type(loss) not in (int, float) or not math.isfinite(loss) or not 0 <= loss <= 100:
                    raise ParseError('invalid iperf3 loss')
    except (KeyError, TypeError, OverflowError):
        raise ParseError('incomplete iperf3 interval fields') from None
    if since - end > 5.5:
        return UDPObservation('stale', active)
    if interval['omitted'] or seconds < 2:
        return UDPObservation('unusable interval', active)
    return UDPObservation('fresh', active, rate/1000, loss)
