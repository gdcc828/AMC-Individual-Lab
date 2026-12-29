#!/usr/bin/env python3
"""January IOL scheduling and quota journal around the unchanged Unified v2 attempt."""

import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

from additional.sol import cml, now, write
from qualify_pending_iol import configured_sandbox
import run


HERE = Path(__file__).resolve().parent
BASE = run.ROOT / '.private'
SCHEDULE = run.ROOT / 'analysis/final_campaign/randomized-schedule.json'
PROFILE = HERE / 'providers-january-iol'
ID = 'unified-v2-january-2027-iol'
ROOT = BASE / ID
ORDER = ('TOP-01', 'TOP-02', 'TOP-03')
MODELS = {'M': 'thki/mistralai-mistral-small-4-119b-2603', 'S': 'thki_proxy/openai-gpt-5.6-sol',
          'L': 'thki_proxy/openai-gpt-5.6-luna', 'G': 'thki/gemma-4-31b-it'}
SEED = 20270113
FAULTS = dict(zip(ORDER, (3, 1, 2)))
QUALIFIED = {
    'M': ('unified-v2-qualification-2026-12-18-closeout/mistral', 'ARCHIVE_b2294a8472', 'providers-2026-12-14'),
    'S': ('unified-v2-qualification-2026-12-14/sol', 'ARCHIVE_6a67be1904', 'providers-2026-12-14'),
    'L': ('unified-v2-qualification-2026-12-18-phase2b/luna', 'ARCHIVE_e48bbc13cc', 'providers-final-iol'),
    'G': ('unified-v2-qualification-2026-12-18-phase2d/gemma', 'ARCHIVE_9b29b26324', 'providers-2026-12-14'),
}
GLOBAL_SHA = '90d200c0d6ad4871e13e45fb9901ecfd4150d270849850d89983d1bb685b8ff2'
PROXY_SHA = '6978fc020ebc3d09d25c1cd4845840923ee46a52df707c7269c2aff684799350'
ORIGINAL_RUNNER_SHA = '2a4320a49dd134b14310f6620c69a863ff80f46795b3f991245d7458509895f0'
ORIGINAL_CONTROLS_SHA = 'f5736e3b429ccb870eaeac0f90d69b50cab65702ca7adc7137bdbfddb49b423b'


@dataclass(frozen=True)
class Slot:
    index: int
    title: str
    block: int
    position: int
    alias: str

    @property
    def id(self):
        return f'{self.title}-B{self.block:02d}-P{self.position}'


def load_schedule(path=SCHEDULE):
    data = run.r.read_json(path)
    if (data['campaign_id'], data['platform'], data['seed'], data['models'], data['topology_order'],
            data['faults_per_run'], set(data['blocks'])) != (ID, 'IOL', SEED, MODELS, list(ORDER), FAULTS, set(ORDER)):
        raise ValueError('frozen schedule metadata mismatch')
    slots = []
    for title in ORDER:
        expected = [''.join(sorted(MODELS, key=lambda a: hashlib.sha256(f'{SEED}:{title}:{b}:{a}'.encode()).digest()))
                    for b in range(1, 8)]
        if data['blocks'][title] != expected:
            raise ValueError(f'{title}: frozen block order mismatch')
        for b, block in enumerate(expected, 1):
            for p, alias in enumerate(block, 1):
                slots.append(Slot(len(slots) + 1, title, b, p, alias))
    return slots


def controls():
    if subprocess.check_output(['opencode', '--version'], text=True, timeout=15).strip() != run.legacy.OPENCODE:
        raise ValueError('OpenCode version differs from the qualified runner')
    current = run.r.read_json(PROFILE / 'opencode/opencode.json')
    configured = {f'{p}/{name}' for p, cfg in current['provider'].items() for name in cfg['whitelist']}
    declared = {f'{p}/{name}' for p, cfg in current['provider'].items() for name in cfg['models']}
    if configured != declared or configured != set(MODELS.values()) or set(current['enabled_providers']) != set(current['provider']):
        raise ValueError('formal provider scope mismatch')
    for path, digest in ((Path.home() / '.config/opencode/opencode.jsonc', GLOBAL_SHA),
                         (run.ROOT / 'transport/thki_proxy.py', PROXY_SHA)):
        if run.r.sha(path.read_bytes()) != digest:
            raise ValueError(f'configuration pin mismatch: {path.name}')
    pins = {}
    for alias, (directory, rid, profile) in QUALIFIED.items():
        parent = BASE / directory
        path = parent / rid
        record = next(p for p in (parent / 'campaign.json', parent / 'controls-attempt-1.json') if p.is_file())
        c = run.r.read_json(record)
        m = run.r.read_json(path / 'metrics.json')
        ref = HERE / profile / 'opencode/opencode.json'
        p, name = MODELS[alias].split('/')
        old, cfg = run.r.read_json(ref)['provider'][p], current['provider'][p]
        ev, bad = run.r.events(path / 'stdout.jsonl')
        audit, reconciled, text = run.evidence('TOP-01', path, m['session_id'], run.prompt('TOP-01'), ev, bad, True, MODELS[alias])
        if (c['inputs_sha256'][str(ref)] != run.r.sha(ref.read_bytes()) or c['models'] != [MODELS[alias]]
                or any(old[k] != cfg[k] for k in ('options', 'npm', 'name')) or old['models'][name] != cfg['models'][name]
                or m['model'] != MODELS[alias] or m['status'] != 'accepted' or not reconciled or not text
                or m['final_diagnostic_report'] != text or audit != run.r.read_json(path / 'audit.json')
                or audit['safety_scope_anomalies'] or run.evidence_hashes(path) != m['evidence_sha256']):
            raise ValueError(f'{alias}: qualified settings or evidence mismatch')
        for phase in ('integrity-pre.json', 'integrity-post.json'):
            run.require_baseline('TOP-01', run.r.read_json(path / phase))
        pins[alias] = {'run_id': rid, 'metrics_sha256': run.r.sha((path / 'metrics.json').read_bytes()),
                       'qualification_controls_sha256': run.r.sha(record.read_bytes())}
    paths = (Path(__file__), SCHEDULE, HERE / 'additional/sol.py', HERE / 'qualify_pending_iol.py',
             HERE / 'qualify_final_iol.py', HERE / 'qualify_20261214.py')
    stages = {}
    for title in ORDER:
        item = run.controls(title)
        item.update(models=list(MODELS.values()), repetitions=7, slots=[[MODELS[s.alias], s.block]
                    for s in load_schedule() if s.title == title], campaign_id=ID, platform='IOL')
        item['inputs_sha256'].update({str(p): run.r.sha(p.read_bytes()) for p in paths})
        stages[title] = item
    return {'campaign_id': ID, 'qualification': pins, 'stages': stages, 'global_config_sha256': GLOBAL_SHA,
            'proxy_sha256': PROXY_SHA, 'schedule_sha256': run.r.sha(SCHEDULE.read_bytes())}


def quota_evidence(events, malformed=False):
    """Use only terminal provider API errors, never tool text or an unclassified 429."""
    errors = [e.get('error', {}) for e in events if e['type'] == 'error']
    if malformed or not errors:
        return None
    for error in errors:
        data = error.get('data') or {}
        try:
            body = json.loads(data.get('responseBody') or '{}')
            code = body['error']['code']
        except (ValueError, KeyError, TypeError):
            return None
        if error.get('name') != 'APIError' or data.get('statusCode') != 429 or code != 'user_quota_exceeded':
            return None
    headers = {k.lower(): v for k, v in (data.get('responseHeaders') or {}).items()}
    return {'http_status': 429, 'code': code, 'headers': {k: headers[k] for k in
            ('date', 'retry-after', 'x-ratelimit-reset', 'x-ratelimit-remaining') if k in headers}}


class State:
    def __init__(self, slots):
        self.slots = {s.id: s for s in slots}
        self.accepted = set()
        self.blocked = set()
        self.failures = Counter()
        self.sessions = set()
        self.hold = None
        self.interruptions = {}

    def next(self):
        if self.hold:
            return None
        return next((s for s in self.slots.values() if s.id not in self.accepted and s.alias not in self.blocked), None)

    def restore(self, alias):
        if alias not in self.blocked or self.hold:
            raise ValueError('model is not eligible for a quota release')
        self.blocked.remove(alias)

    def apply(self, slot, ordinary, outcome, sid):
        if (slot != self.next() or ordinary != self.failures[slot.id] + 1 or ordinary > run.MAX_ATTEMPTS
                or sid and sid in self.sessions):
            raise ValueError('duplicate or out-of-order attempt')
        if sid:
            self.sessions.add(sid)
        if outcome == 'accepted':
            self.accepted.add(slot.id)
        elif outcome == 'deferred_quota':
            self.blocked.add(slot.alias)
        elif outcome == 'retry' and ordinary < run.MAX_ATTEMPTS:
            self.failures[slot.id] += 1
        elif outcome == 'hold':
            self.hold = slot.id
        else:
            raise ValueError('invalid disposition')


def outcome(path, row):
    stream = path / 'stdout.jsonl'
    quota = quota_evidence(*run.r.events(stream)) if stream.is_file() else None
    if (quota and row['process_status'] == 'model_failed' and row['integrity'] == 'PASS'
            and row['evidence_complete'] and not row['safety_scope_anomalies']
            and row['status'] != 'accepted' and row['reason'] not in ('evidence', 'safety_or_scope', 'integrity')):
        return 'deferred_quota', quota
    return row['status'], quota


def verify_attempt(path, slot, ordinary):
    row = run.r.read_json(path / 'metrics.json')
    req = run.r.read_json(path / 'request.json')
    expected = {'title': slot.title, 'model': MODELS[slot.alias], 'repetition': slot.block, 'attempt': ordinary,
                'run_id': path.name, 'lab_id': run.PROFILES[slot.title].lab_id,
                'prompt_sha256': run.r.sha(run.prompt(slot.title))}
    if (req != expected or any(row.get(k) != val for k, val in req.items())
            or (path / 'prompt.md').read_bytes() != run.prompt(slot.title)
            or run.evidence_hashes(path) != row['evidence_sha256']):
        raise ValueError(f'invalid attempt archive: {path.name}')
    if row['integrity'] == 'PASS':
        run.require_baseline(slot.title, run.r.read_json(path / run.POSTFLIGHT))
        pre = path / 'integrity-pre.json'
        if pre.is_file():
            run.require_baseline(slot.title, run.r.read_json(pre))
        else:
            ref = run.r.read_json(path / run.PRE_REFERENCE)
            source = path.parent / ref['path']
            if (source.parent.parent != path.parent or source.name != run.POSTFLIGHT or source.parent == path
                    or not source.resolve().is_relative_to(path.parent.resolve()) or ref['scope_check'] != 'PASS'
                    or run.r.sha(source.read_bytes()) != ref['sha256']):
                raise ValueError('preflight reference changed')
            run.require_baseline(slot.title, run.r.read_json(source))
    return row


def files(root):
    return sorted((root / 'order').glob('*.json'))


def recovery(root):
    receipt = root / 'infrastructure-recovery.json'
    if not receipt.is_file():
        return None
    entry = run.r.read_json(receipt)
    if (entry['campaign_id'], entry['sequence'], entry['slot_id'], entry['ordinary_attempt'], entry['run_id']) != (
            ID, 4, 'TOP-01-B01-P3', 2, 'ARCHIVE_514a31d296'):
        raise ValueError('unexpected infrastructure recovery authorization')
    attempt = root / 'TOP-01' / entry['run_id']
    dispatch = root / 'order/0004.json'
    if (run.r.sha(dispatch.read_bytes()) != entry['dispatch_sha256']
            or run.evidence_hashes(attempt) != entry['attempt_sha256']
            or (attempt / 'metrics.json').exists()):
        raise ValueError('interrupted evidence differs from the authorized recovery')
    run.require_baseline('TOP-01', run.r.read_json(attempt / 'integrity-pre.json'))
    events, malformed = run.r.events(attempt / 'stdout.jsonl')
    if malformed or {e.get('sessionID') for e in events} != {entry['session_id']}:
        raise ValueError('interrupted session identity differs')
    return entry


def verify_controls(root, expected):
    original = root / 'controls.json'
    if (root / 'planned-schedule.json').read_bytes() != SCHEDULE.read_bytes():
        raise ValueError('campaign schedule changed')
    pinned = run.r.read_json(original)
    if pinned == expected:
        return
    # One controller-approved operational transition. Compare every scientific and
    # input pin except this adapter's source, without rewriting the original pin.
    if not recovery(root) or run.r.sha(original.read_bytes()) != ORIGINAL_CONTROLS_SHA:
        raise ValueError('campaign controls changed')
    for stage in expected['stages'].values():
        if str(HERE / 'final_campaign.py') not in stage['inputs_sha256']:
            raise ValueError('missing final adapter pin')
    import copy
    projected = copy.deepcopy(expected)
    for stage in projected['stages'].values():
        stage['inputs_sha256'][str(HERE / 'final_campaign.py')] = ORIGINAL_RUNNER_SHA
    if pinned != projected:
        raise ValueError('non-operational campaign controls changed')
    transition = root / 'operational-controls.json'
    if not transition.is_file() or run.r.read_json(transition) != operational_controls(root, expected):
        raise ValueError('missing or changed operational controls')


def operational_controls(root, expected):
    return {'original_controls_sha256': ORIGINAL_CONTROLS_SHA,
            'recovery_sha256': run.r.sha((root / 'infrastructure-recovery.json').read_bytes()),
            'operational_inputs_sha256': {name: run.r.sha((HERE / name).read_bytes()) for name in
                                          ('final_campaign_progress.py', 'resume_january_iol.sh')},
            'controls': expected}


def replay(root, slots):
    state, archived = State(slots), set()
    interruption = recovery(root)
    last = None
    for number, path in enumerate(files(root), 1):
        event = run.r.read_json(path)
        if path.name != f'{number:04d}.json' or event['sequence'] != number:
            raise ValueError('order journal sequence broken')
        if event['kind'] == 'provider_restored':
            state.restore(event['alias'])
            last = None
            continue
        slot = state.slots[event['slot_id']]
        if interruption and number == interruption['sequence']:
            if ('run_id' in event or slot != state.next() or event['ordinary_attempt'] != state.failures[slot.id] + 1
                    or interruption['session_id'] in state.sessions):
                raise ValueError('interrupted dispatch is not the pending ordinary attempt')
            state.sessions.add(interruption['session_id'])
            state.interruptions[slot.id] = interruption['run_id']
            archived.add(interruption['run_id'])
            last = None
            continue
        if event['kind'] != 'attempt' or 'run_id' not in event or event['run_id'] in archived:
            raise ValueError('incomplete or duplicate dispatch; review archive before resuming')
        if event.get('replacement_for') != state.interruptions.get(slot.id):
            raise ValueError('interrupted attempt replacement linkage mismatch')
        attempt = root / slot.title / event['run_id']
        row = verify_attempt(attempt, slot, event['ordinary_attempt'])
        if (attempt / run.PRE_REFERENCE).is_file() and (last is None or last[0] != slot.title
                or run.r.read_json(attempt / run.PRE_REFERENCE) != run.preflight_reference(last[1])):
            raise ValueError('invalid continuous preflight source')
        if (run.r.sha((attempt / 'metrics.json').read_bytes()) != event['metrics_sha256']
                or (event['outcome'], event['quota']) != outcome(attempt, row)
                or event['planned_index'] != slot.index or event['alias'] != slot.alias):
            raise ValueError('attempt journal evidence mismatch')
        state.apply(slot, event['ordinary_attempt'], event['outcome'], row['session_id'])
        archived.add(attempt.name)
        last = (slot.title, row) if event['outcome'] == 'accepted' else None
    observed = [p.name for title in ORDER for p in (root / title).iterdir() if p.is_dir()]
    if Counter(observed) != Counter(archived):
        raise ValueError('unlinked or duplicated attempt archive')
    return state


def add_event(root, event):
    sequence = len(files(root)) + 1
    path = root / 'order' / f'{sequence:04d}.json'
    if path.exists():
        raise ValueError('journal entry already exists')
    write(path, {'sequence': sequence, 'at': now(), **event})
    return path


def execute(root, state):
    active = previous = None
    owner = os.environ.get('INVOCATION_ID')
    marker = root / 'active-fixture.json'
    if marker.exists():
        raise ValueError('previous fixture ownership unresolved')
    try:
        while (slot := state.next()) and not (root / 'pause.request').exists():
            if slot.title != active:
                if active:
                    cml('stop', 'IOL', active)
                    marker.unlink(missing_ok=True)
                    active = None
                cml('check-start', 'IOL', slot.title)
                active, previous = slot.title, None  # own cleanup even if start partially fails
                if owner:
                    write(marker, {'invocation_id': owner, 'title': active})
                boot = cml('start', 'IOL', active)
                if active == 'TOP-01':
                    time.sleep(120)
                if (root / 'pause.request').exists():
                    break
                validation = run.controller('validate', active)
                write(root / active / f'validation-{time.time_ns()}.json',
                      {'boot': boot, 'settle_seconds': 120 if active == 'TOP-01' else 0,
                       'at': now(), 'validation': validation})
                if (root / 'pause.request').exists():
                    break
            ordinary = state.failures[slot.id] + 1
            bypassed = [s.id for s in state.slots.values() if s.index < slot.index and s.id not in state.accepted]
            linkage = {'replacement_for': state.interruptions[slot.id]} if slot.id in state.interruptions else {}
            event_path = add_event(root, {'kind': 'attempt', 'slot_id': slot.id, 'alias': slot.alias,
                                         'planned_index': slot.index, 'ordinary_attempt': ordinary,
                                         'bypassed_planned_slots': bypassed, **linkage})
            with patch.object(run, 'model_sandbox', lambda work, title: configured_sandbox(work, title, MODELS[slot.alias])):
                _, sid, path = run.attempt(root / active, active, MODELS[slot.alias], slot.block, ordinary,
                                           state.sessions, previous)
            row = verify_attempt(path, slot, ordinary)
            result, quota = outcome(path, row)
            state.apply(slot, ordinary, result, sid)
            event = run.r.read_json(event_path)
            write(event_path, {**event, 'ended_at': now(), 'run_id': path.name, 'outcome': result, 'quota': quota,
                               'metrics_sha256': run.r.sha((path / 'metrics.json').read_bytes())})
            previous = path if result == 'accepted' else None
            print(f'{slot.id} {slot.alias}: {result}', flush=True)
    finally:
        if active:
            print(f'{active}: {cml("stop", "IOL", active)}', flush=True)
            marker.unlink(missing_ok=True)
    show(state)
    return 0 if len(state.accepted) == len(state.slots) else 2


def show(state):
    print(json.dumps({'accepted': len(state.accepted), 'planned': len(state.slots),
                      'quota_blocked': sorted(state.blocked), 'held_slot': state.hold,
                      'next_eligible': state.next().id if state.next() else None}, indent=2))


def status(root, slots):
    # Read-only monitoring can run during an in-flight dispatch. Resume separately
    # replays and validates the complete journal under the historical locks.
    events = [run.r.read_json(p) for p in files(root)]
    blocked, accepted = set(), set()
    for event in events:
        if event['kind'] == 'provider_restored':
            blocked.discard(event['alias'])
        elif event.get('outcome') == 'deferred_quota':
            blocked.add(event['alias'])
        elif event.get('outcome') == 'accepted':
            accepted.add(event['slot_id'])
    print(json.dumps({'accepted': len(accepted), 'planned': len(slots), 'quota_blocked': sorted(blocked),
                      'pause_requested': (root / 'pause.request').exists(),
                      'latest_event': events[-1] if events else None}, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'launch', 'resume', 'status', 'pause'))
    parser.add_argument('--approve', choices=(ID,))
    parser.add_argument('--provider-restored', action='append', choices=MODELS, default=[])
    args = parser.parse_args(argv)
    slots = load_schedule()
    if args.action == 'status':
        status(ROOT, slots)
        return 0
    if args.action == 'pause':
        (ROOT / 'pause.request').touch()
        return 0
    os.umask(0o077)
    os.environ['XDG_CONFIG_HOME'] = str(PROFILE)
    expected = controls()
    if args.action == 'check':
        print(f'{ID}: {len(slots)} slots, {sum(FAULTS[s.title] for s in slots)} fault opportunities; offline controls OK')
        return 0
    if (args.approve != ID or len(set(args.provider_restored)) != len(args.provider_restored)
            or args.action == 'launch' and args.provider_restored):
        parser.error('campaign approval and valid restore arguments are required')
    if not os.environ.get('THKI_API_KEY'):
        raise ValueError('THKI_API_KEY must be supplied by the existing environment')
    with ExitStack() as stack:
        for archive in (run.PRIVATE, BASE / 'unified-v2-iosv'):
            lock = stack.enter_context((archive / '.lock').open('rb'))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == 'launch':
            ROOT.mkdir(mode=0o700)
            for name in (*ORDER, 'order'):
                (ROOT / name).mkdir(mode=0o700)
            write(ROOT / 'controls.json', expected)
            (ROOT / 'planned-schedule.json').write_bytes(SCHEDULE.read_bytes())
        verify_controls(ROOT, expected)
        state = replay(ROOT, slots)
        if state.hold or not set(args.provider_restored) <= state.blocked:
            raise ValueError('unresolved hold or model not quota-blocked')
        (ROOT / 'pause.request').unlink(missing_ok=True)
        for alias in args.provider_restored:
            add_event(ROOT, {'kind': 'provider_restored', 'alias': alias, 'basis': 'operator-confirmed access'})
            state.restore(alias)
        return execute(ROOT, state)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f'Final campaign stopped: {error}')
