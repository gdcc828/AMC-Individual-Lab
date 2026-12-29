#!/usr/bin/env python3
"""Read the final campaign journal, or supervise one durable launch/resume."""

import argparse
from collections import Counter
from contextlib import ExitStack
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

import final_campaign as f


OPERATIONS = f.BASE / (f.ID + '-operations')
UNIT = f.ID + '.service'


def summary(root=None, operations=None, reconciled=None):
    root = f.ROOT if root is None else root
    operations = OPERATIONS if operations is None else operations
    slots = f.load_schedule()
    by_id = {s.id: s for s in slots}
    events = [f.run.r.read_json(p) for p in f.files(root)]
    accepted, blocked = set(), set()
    counts = {(s.title, s.alias): Counter(planned=7) for s in slots}
    active = None
    held = None
    interruption = f.recovery(root)
    for event in events:
        if event['kind'] == 'provider_restored':
            blocked.discard(event['alias'])
            continue
        slot = by_id[event['slot_id']]
        cell = counts[slot.title, slot.alias]
        if interruption and event['sequence'] == interruption['sequence']:
            cell['infrastructure_interruptions'] += 1
            continue
        if 'run_id' not in event:
            active = slot.id
            continue
        row = f.run.r.read_json(root / slot.title / event['run_id'] / 'metrics.json')
        cell['model_seconds'] += row['diagnosis_seconds'] or 0
        cell['attempts'] += 1
        if event['ordinary_attempt'] > 1 and event['outcome'] != 'deferred_quota':
            cell['ordinary_retries'] += 1
        if event['outcome'] == 'deferred_quota':
            cell['quota_interruptions'] += 1
            blocked.add(slot.alias)
        elif event['outcome'] == 'accepted':
            accepted.add(slot.id)
            cell['accepted'] += 1
        else:
            if row['process_status'] in f.run.RETRYABLE and not event.get('quota'):
                cell['ordinary_failed_attempts'] += 1
            if event['outcome'] == 'hold' and not (reconciled and reconciled(root, event, row)):
                held = slot.id
    for slot in slots:
        if slot.id not in accepted and slot.alias in blocked:
            counts[slot.title, slot.alias]['quota_deferred_slots'] += 1
    timings = [f.run.r.read_json(p) for p in sorted(operations.glob('invocation-*.json'))]
    now = datetime.fromisoformat(f.now())
    elapsed = lambda start, end: ((datetime.fromisoformat(end) if end else now) - datetime.fromisoformat(start)).total_seconds()
    last = timings[-1] if timings else {}
    state = last.get('status', 'not_started')
    marker = root / 'active-fixture.json'
    fixture = f.run.r.read_json(marker)['title'] if marker.is_file() else None
    if state == 'running' and last.get('invocation_id'):
        unit = subprocess.run(['systemctl', '--user', 'show', UNIT, '-p', 'ActiveState', '-p', 'InvocationID'],
                              capture_output=True, text=True, timeout=10)
        fields = dict(line.split('=', 1) for line in unit.stdout.splitlines() if '=' in line)
        if unit.returncode or fields.get('InvocationID') != last['invocation_id'] or fields.get('ActiveState') not in (
                'active', 'activating', 'deactivating'):
            state = 'stale_running'
    if held and state != 'running':
        state = 'held'
    return {'status': state, 'accepted': len(accepted), 'planned': len(slots),
            'current_slot': active if state == 'running' else None,
            'current_topology': fixture or (by_id[active].title if active and state == 'running' else None),
            'last_attempted_topology': next((by_id[e['slot_id']].title for e in reversed(events) if 'slot_id' in e), None),
            'held_slot': held, 'pause_requested': (root / 'pause.request').exists(), 'quota_blocked': sorted(blocked),
            'recorded_model_seconds': round(sum(c['model_seconds'] for c in counts.values()), 3),
            'campaign_wall_seconds': round(elapsed(timings[0]['started_at'], last.get('ended_at')), 3) if timings else 0,
            'controller_wall_seconds': round(sum(elapsed(t['started_at'], t.get('ended_at')) for t in timings), 3),
            'by_topology_and_model': {title: {f.MODELS[a]: dict(counts[title, a]) for a in f.MODELS} for title in f.ORDER}}


def verify():
    os.environ['XDG_CONFIG_HOME'] = str(f.PROFILE)
    f.verify_controls(f.ROOT, f.controls())
    state = f.replay(f.ROOT, f.load_schedule())
    for path in f.files(f.ROOT):
        event = f.run.r.read_json(path)
        if event.get('outcome') != 'accepted':
            continue
        slot = state.slots[event['slot_id']]
        attempt = f.ROOT / slot.title / event['run_id']
        row = f.run.r.read_json(attempt / 'metrics.json')
        stream, malformed = f.run.r.events(attempt / 'stdout.jsonl')
        audit, reconciled, text = f.run.evidence(slot.title, attempt, row['session_id'], f.run.prompt(slot.title),
                                                   stream, malformed, True, row['model'])
        if not reconciled or text != row['final_diagnostic_report'] or audit != f.run.r.read_json(attempt / 'audit.json'):
            raise ValueError(f'accepted evidence replay failed: {attempt.name}')
    return {'verified': True, 'accepted': len(state.accepted), 'planned': len(state.slots),
            'complete': len(state.accepted) == len(state.slots), 'held_slot': state.hold}


def supervise(args):
    os.umask(0o077)
    OPERATIONS.mkdir(mode=0o700, exist_ok=True)
    started = f.now()
    receipt = OPERATIONS / f'invocation-{started}.json'
    info = {'started_at': started, 'status': 'running', 'pid': os.getpid(), 'action': args[0]}
    if os.environ.get('INVOCATION_ID'):
        info['invocation_id'] = os.environ['INVOCATION_ID']
    f.write(receipt, info)
    code = subprocess.call([sys.executable, '-B', str(Path(f.__file__).resolve()), *args])
    info.update(ended_at=f.now(), runner_exit_code=code,
                status='infrastructure_interrupted' if code < 0 else {0: 'complete', 2: 'stopped'}.get(code, 'operational_hold'))
    try:
        info['verification'] = verify()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        if info['status'] != 'infrastructure_interrupted':
            info['status'] = 'operational_hold'
        info['verification'] = {'verified': False, 'error': str(error)}
        code = code or 1
    f.write(receipt, info)
    f.write(OPERATIONS / 'latest-summary.json', {**summary(), 'closeout': info})
    print(json.dumps(info, indent=2), flush=True)
    return code


def service_stop():
    owner = os.environ['INVOCATION_ID']
    marker = f.ROOT / 'active-fixture.json'
    record = {k.lower(): os.environ.get(k) for k in ('SERVICE_RESULT', 'EXIT_CODE', 'EXIT_STATUS')}
    if marker.is_file():
        fixture = f.run.r.read_json(marker)
        if fixture['invocation_id'] == owner:
            try:
                with ExitStack() as stack:
                    for archive in (f.run.PRIVATE, f.BASE / 'unified-v2-iosv'):
                        lock = stack.enter_context((archive / '.lock').open('rb'))
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    record['fixture_stop'] = f.cml('stop', 'IOL', fixture['title'])
                    marker.unlink()
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                record['cleanup_error'] = str(error)
    for path in OPERATIONS.glob('invocation-*.json'):
        info = f.run.r.read_json(path)
        if info.get('invocation_id') != owner:
            continue
        if info['status'] == 'running':
            info.update(status='infrastructure_interrupted', ended_at=f.now(), runner_exit_code=None)
        info.update(systemd=record)
        f.write(path, info)
        f.write(OPERATIONS / 'latest-summary.json', {**summary(), 'closeout': info})
        break
    print(json.dumps(record), flush=True)
    return int('cleanup_error' in record)


if __name__ == '__main__':
    argv = sys.argv[1:]
    if argv == ['service-stop']:
        sys.exit(service_stop())
    if argv[:1] == ['supervise'] and argv[1:2] in (['launch'], ['resume']):
        sys.exit(supervise(argv[1:]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('status', 'verify'))
    args = parser.parse_args()
    print(json.dumps(summary() if args.action == 'status' else verify(), indent=2))
