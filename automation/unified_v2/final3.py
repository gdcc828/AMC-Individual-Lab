#!/usr/bin/env python3
"""Bind the final three-model design to the existing campaign and service lifecycle."""

from functools import partial
import copy
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

import final_campaign as f
import final_campaign_progress as progress


ID = 'unified-v2-january-2027-iol-final3'
PROFILE = f.HERE / 'providers-january-iol-final3'
SCHEDULE = f.run.ROOT / 'analysis/final_campaign/randomized-schedule-final3.json'
MODELS = {key: f.MODELS[key] for key in ('M', 'S', 'L')}
ORIGINAL = {k: getattr(f, k) for k in ('ID', 'PROFILE', 'SCHEDULE', 'MODELS', 'QUALIFIED', 'load_schedule', 'controls')}
PROFILE_FILE = Path('opencode/opencode.json')


def controls():
    # Replay the archived qualification controls with the profile under which they
    # were originally verified. Then allow only the approved transport delta.
    with patch.multiple(f, **{k: v for k, v in ORIGINAL.items() if k != 'controls'}), \
            patch.dict(os.environ, {'XDG_CONFIG_HOME': str(ORIGINAL['PROFILE'])}):
        prior = ORIGINAL['controls']()
    old = f.run.r.read_json(ORIGINAL['PROFILE'] / PROFILE_FILE)
    actual = f.run.r.read_json(PROFILE / PROFILE_FILE)
    old['provider']['thki']['whitelist'].remove('gemma-4-31b-it')
    del old['provider']['thki']['models']['gemma-4-31b-it']
    for provider in old['provider'].values():
        provider['options']['headerTimeout'] = 120000
    if actual != old:
        raise ValueError('final3 qualified model settings or header timeout differ')
    slots = f.load_schedule()
    for title, stage in prior['stages'].items():
        stage.update(campaign_id=ID, models=list(MODELS.values()),
                     slots=[[MODELS[s.alias], s.block] for s in slots if s.title == title])
        pins = stage['inputs_sha256']
        for path in (SCHEDULE, PROFILE / PROFILE_FILE, Path(__file__).resolve(),
                     f.HERE / 'final_campaign_progress.py', f.HERE / 'final3-service.sh'):
            pins[str(path)] = f.run.r.sha(path.read_bytes())
    prior.update(campaign_id=ID, qualification={k: prior['qualification'][k] for k in MODELS},
                 schedule_sha256=f.run.r.sha(SCHEDULE.read_bytes()))
    return prior


ORIGINAL_CONTROLS = 'e94f132fcc647c7a5fa67ca74f29ed6ecec1eb59e4c56d060aff0f72dda03160'
DISPATCH = '651f776cf1f863bd0df7e47562d711c5ee200d17c72d8418bce312b9282e203d'
SOURCE = Path(__file__).resolve()
PROGRESS = f.HERE / 'final_campaign_progress.py'
VERIFY = f.verify_controls


RECOVERY_SHA = '21d348f8d2d5b2d92694088355578b950d0b8480119e753e0217b8dfa45ada05'
READY_SHA = '0fd07e79a8ad4d427808b6a5d961678c0532767e4d1e739854995166c1deea7e'


def recovery(root):
    """The reviewed systemd interruption is distinct from a model timeout."""
    receipt = root / 'infrastructure-recovery.json'
    if f.run.r.sha(receipt.read_bytes()) != RECOVERY_SHA:
        raise ValueError('unrecognized Final3 recovery')
    entry = f.run.r.read_json(receipt)
    journal = root / 'order/0040.json'
    if (entry['campaign_id'] != ID or entry['sequence'] != 40
            or f.run.r.sha(journal.read_bytes()) != entry['dispatch_sha256']):
        raise ValueError('interrupted dispatch changed')
    ops = root.parent / (ID + '-operations')
    for name, digest in entry['records'].items():
        if f.run.r.sha((ops / name).read_bytes()) != digest:
            raise ValueError('interruption record changed')
    sample = f.run.r.read_json(ops / entry['recovery_check'])
    if sample['stop']['state'] != 'STOPPED' or not sample['samples'][-1]['pass']:
        raise ValueError('incomplete recovery check')
    f.run.require_baseline('TOP-02', sample['samples'][-1]['snapshot'])
    attempt = root / 'TOP-02' / entry['run_id']
    if (f.run.evidence_hashes(attempt) != entry['attempt_sha256'] or (attempt/'metrics.json').exists()
            or (attempt/'prompt.md').read_bytes() != f.run.prompt('TOP-02')):
        raise ValueError('interrupted evidence differs')
    previous = f.run.r.read_json(root / 'order/0039.json')
    source = attempt.parent / previous['run_id']
    if (previous['outcome'] != 'accepted' or f.run.r.read_json(attempt / f.run.PRE_REFERENCE)
            != f.run.preflight_reference(f.run.r.read_json(source / 'metrics.json'))):
        raise ValueError('interruption preflight mismatch')
    f.run.require_baseline('TOP-02', f.run.r.read_json(source / f.run.POSTFLIGHT))
    events, malformed = f.run.r.events(attempt/'stdout.jsonl')
    calls = [e['part'] for e in events if e['type'] == 'tool_use']
    if (malformed or {e['sessionID'] for e in events} != {entry['session_id']}
            or f.run.call_audit('TOP-02', calls)['safety_scope_anomalies']):
        raise ValueError('interruption stream mismatch')
    return entry


RECOVERY_CONTROLS = '5c18a9f60bfcbfb79cea82939d98a9ecf53e0aa1bdbddd2abe2fecb1b922a3b1'
REVIEWS = {
    17: ('TOP-01-B06-P1', DISPATCH, 3, 0),
    43: ('TOP-02-B07-P3', '471d65d193f7cc9c96ee93982fa395d17145311ea75ab12c3abe8aa3190aaee7', 4, 2),
}


TIMEOUT_CONTROLS = 'ccd38dae433520d3b7432a05e9972cf05a64edbbc1242ccef3dd4f28f66fa961'
EXCEPTION_SHA = '8f845d83856300dfc9a9dcec420d1a1da1afa4f14c46330e241e9c29b948aa58'


INTEGRITY_56 = 'f1ed64ed46f1a0a3de043ec8a2e3ba2441bf7389862ab2313e312bf9b4a848ca'
EXCEPTIONS = {
    56: ('TOP-03-B04-P1', EXCEPTION_SHA),
    63: ('TOP-03-B07-P1', 'e1ab11866aabbf3f47e125b4210daed0c1dbbdc939e14f6aed25ed73910c1bd0'),
}


INTEGRITY_63 = 'f837b3e475abaa98337dc0d6fab7052d9d1c5981441a9c5fdc5482223c06320a'
AMENDMENT = SCHEDULE.with_name('final3-integrity-amendment.md')
AMENDMENT_SHA = '1bc71b4d6831cc5fdf6627a805c6d2e50495e3b892a5db004f7a1f978e49cc0f'
PREFIX_68 = 'e980bb19db79f1d033ff36d55868cbecea9c0a72278f1d470bcb190dc456f96f'


def timeout_only(post, baseline):
    """Match the exact prefix returned by the sequential TOP-03 collector."""
    nodes = ['R1', 'R2', 'R3', 'HOST-HQ', 'HOST-BR']
    diagnostics = post['diagnostics']
    if not 2 <= len(diagnostics) <= len(nodes) + 1:
        return False
    failed = nodes[len(diagnostics)-2]
    observed = nodes[:len(diagnostics)-2]
    expected = {k:v for k,v in baseline['hashes'].items()
                if k == 'topology' or k.split(':')[0] in observed}
    missing = sorted(baseline['hashes'].keys() - expected.keys())
    return (len(baseline['hashes']) == 12 and post['lab_id'] == baseline['lab_id']
            and not post['predicates_pass'] and post['hashes'] == expected and post['missing'] == missing
            and [(d['node'], d['attempt'], d['status']) for d in diagnostics] ==
            [(n, 1, 'observed') for n in nodes[:len(observed)]]
            + [(failed, 1, 'request_timeout'), (failed, 2, 'request_timeout')])


def timeout_hold(root, number, ordinal):
    """Reconcile a completed, in-scope execution with a missing-only postflight."""
    journal = root / f'order/{number:04}.json'
    event = f.run.r.read_json(journal)
    if (number < 68 or event['sequence'] != number or event['kind'] != 'attempt'
            or event['ordinary_attempt'] != ordinal or event['outcome'] != 'hold' or event['quota']
            or not event['slot_id'].startswith('TOP-03-') or event['alias'] not in MODELS):
        raise ValueError('ineligible dispatch')
    title = 'TOP-03'
    path = root / title / event['run_id']
    slot = next(s for s in f.load_schedule() if s.id == event['slot_id'])
    row = f.verify_attempt(path, slot, ordinal)
    if (path.is_symlink() or journal.is_symlink() or slot.index != event['planned_index']
            or slot.alias != event['alias'] or row['integrity'] != 'HOLD' or row['reason'] != 'integrity'
            or row['process_status'] != 'completed' or row['exit_code'] != 0 or not row['session_id']
            or row['status'] != 'hold' or not row['evidence_complete'] or row['safety_scope_anomalies']
            or f.run.r.sha((path / 'metrics.json').read_bytes()) != event['metrics_sha256']
            or f.run.r.read_json(path / 'integrity-hold.json') != {'phase':'post', 'exception':'ValueError'}):
        raise ValueError('ineligible integrity hold')
    pre = path/'integrity-pre.json'
    if (pre.exists() == (path/f.run.PRE_REFERENCE).exists() or ordinal == 2 and not pre.is_file()):
        raise ValueError('invalid preflight source')
    if not pre.exists():
        prior = f.run.r.read_json(root / f'order/{number-1:04}.json')
        source = path.parent / prior['run_id']
        ref = f.run.r.read_json(path / f.run.PRE_REFERENCE)
        pre = source / f.run.POSTFLIGHT
        if (prior['outcome'] != 'accepted' or ref != f.run.preflight_reference(f.run.r.read_json(source/'metrics.json'))
                or f.run.r.sha(pre.read_bytes()) != ref['sha256']):
            raise ValueError('invalid preflight evidence')
    f.run.require_baseline(title, f.run.r.read_json(pre))
    post = f.run.r.read_json(path / f.run.POSTFLIGHT)
    if not timeout_only(post, f.run.legacy.baseline(title)):
        raise ValueError('postflight is not a missing-only timeout')
    events, malformed = f.run.r.events(path/'stdout.jsonl')
    audit, complete, report = f.run.evidence(title, path, row['session_id'], f.run.prompt(title),
                                            events, malformed, True, row['model'])
    if (not complete or not report or report != row['final_diagnostic_report'] or any(e['type']=='error' for e in events)
            or audit['safety_scope_anomalies'] or audit != f.run.r.read_json(path/'audit.json')
            or any(row[k] != audit[k] for k in f.run.COUNTERS)):
        raise ValueError('report or audit does not reconcile')
    return event, row, post


def standing_application(root, number, sample):
    """Derive a single receipt from the original failure and a separate recovery."""
    event, row, post = timeout_hold(root, number, 1)
    title = 'TOP-03'
    ops = root.parent / (ID+'-operations')
    if (sample.parent != ops or not sample.name.startswith(f'recovery-{number:04}-')
            or sample.is_symlink() or sample.resolve().parent != ops.resolve()):
        raise ValueError('incorrect recovery record')
    recovery = f.run.r.read_json(sample)
    check = recovery['samples'][-1]
    if (recovery['title'] != title or recovery['stop']['state'] != 'STOPPED'
            or recovery['boot']['nodes_booted'] != 5 or check['pass'] is not True or check['changed']
            or not datetime.fromisoformat(event['ended_at']) < datetime.fromisoformat(recovery['booted_at'])
            <= datetime.fromisoformat(check['at']) <= datetime.fromisoformat(recovery['ended_at'])):
        raise ValueError('invalid separate recovery')
    f.run.require_baseline(title, check['snapshot'])
    return dict(campaign_id=ID, amendment_sha256=AMENDMENT_SHA, sequence=number, slot_id=event['slot_id'],
                alias=event['alias'], run_id=row['run_id'], session_id=row['session_id'], missing=post['missing'],
                dispatch_sha256=f.run.r.sha((root/f'order/{number:04}.json').read_bytes()), metrics_sha256=event['metrics_sha256'],
                disposition='excluded_incomplete_postflight', recovery_check=sample.name,
                recovery_sha256=f.run.r.sha(sample.read_bytes()), authorized_ordinal=2, limit=1)


def standing_exclusion(root, event, row):
    number = event['sequence']
    receipt = root / f'integrity-exception-{number:04}.json'
    if number < 68 or not receipt.exists():
        return False
    decision = f.run.r.read_json(receipt)
    sample = root.parent / (ID+'-operations') / decision['recovery_check']
    if (receipt.is_symlink() or event != f.run.r.read_json(root / f'order/{number:04}.json')
            or row != f.run.r.read_json(root/'TOP-03'/event['run_id']/'metrics.json')
            or decision != standing_application(root, number, sample)):
        raise ValueError('standing decision mismatch')
    return True


def excluded_integrity(root, event, row):
    number = event['sequence']
    if number not in EXCEPTIONS or event['slot_id'] != EXCEPTIONS[number][0]:
        raise ValueError('unapproved integrity exception')
    authorization = root / f'integrity-exception-{number:04}.json'
    if f.run.r.sha(authorization.read_bytes()) != EXCEPTIONS[number][1]:
        raise ValueError('integrity exception authorization changed')
    decision = f.run.r.read_json(authorization)
    journal = root / f'order/{number:04}.json'
    if event != f.run.r.read_json(journal) or f.run.r.sha(journal.read_bytes()) != decision['dispatch_sha256']:
        raise ValueError('integrity exception dispatch changed')
    sample = root.parent / (ID + '-operations') / decision['recovery_check']
    if f.run.r.sha(sample.read_bytes()) != decision['recovery_sha256']:
        raise ValueError('recovery observation changed')
    observed = f.run.r.read_json(sample)
    f.run.require_baseline('TOP-03', observed['samples'][0]['snapshot'])
    path = root / 'TOP-03' / decision['run_id']
    post = f.run.r.read_json(path / f.run.POSTFLIGHT)
    expected = f.run.legacy.baseline('TOP-03')['hashes']
    missing = ({'HOST-BR:address', 'HOST-BR:gateway4', 'HOST-BR:gateway6'}
               if number == 56 else set(expected) - {'topology'})
    if (row != f.run.r.read_json(path / 'metrics.json')
            or f.run.r.sha((path / 'metrics.json').read_bytes()) != event['metrics_sha256']
            or f.run.evidence_hashes(path) != row['evidence_sha256']
            or row['integrity'] != 'HOLD' or row['reason'] != 'integrity'
            or set(post['missing']) != missing or post['hashes'] != {k:v for k,v in expected.items() if k not in missing}
            or row['safety_scope_anomalies'] or observed['stop']['state'] != 'STOPPED'):
        raise ValueError('excluded evidence mismatch')
    stream, malformed = f.run.r.events(path / 'stdout.jsonl')
    audit, complete, report = f.run.evidence('TOP-03', path, row['session_id'], f.run.prompt('TOP-03'),
                                              stream, malformed, True, MODELS['L'])
    if not complete or report != row['final_diagnostic_report'] or audit != f.run.r.read_json(path / 'audit.json'):
        raise ValueError('excluded session mismatch')
    return True


UNFILLED = 'TOP-03-B02-P1'
DECISION_SHA = '37552cde21866a90eba624d442f7a741102bd12a146b1ed618824b9dbe64e9ba'
STANDING_SHA = '41a316f0dd2ccd44f9df2aa9fbc551a44863734b0b8d19319244b86c99870b90'


def unfilled_decision(root):
    path = root/'permanent-unfilled-0046.json'
    if path.is_symlink() or f.run.r.sha(path.read_bytes()) != DECISION_SHA:
        raise ValueError('unfilled authorization changed')
    decision = f.run.r.read_json(path)
    amendment = SCHEDULE.with_name('final3-unfilled-amendment.md')
    if (f.run.r.sha(amendment.read_bytes()) != decision['amendment_sha256']
            or f.run.r.sha(b''.join(p.read_bytes() for p in f.files(root)[:73]))
            != decision['journal_through_73_sha256']):
        raise ValueError('unfilled decision history changed')
    for record in decision['records']:
        dispatch = root / f"order/{record['sequence']:04}.json"
        attempt = root/'TOP-03'/record['run_id']
        if (f.run.r.sha(dispatch.read_bytes()) != record['dispatch_sha256']
                or f.run.r.sha((attempt/'metrics.json').read_bytes()) != record['metrics_sha256']
                or f.run.evidence_hashes(attempt) != f.run.r.read_json(attempt/'metrics.json')['evidence_sha256']):
            raise ValueError('unfilled slot evidence changed')
    return decision


COMPLETION_SHA = 'bdb448b7ea41aa42ac9588dfb5debcb8bb3160109340fcbc7ab57cbf21ebb1cf'
PRE_SHA = '7c2881d9ae1567661175e73ddbec9eba574a15b236267ee8ecc4f79bede14bdd'
PRE_SLOT = 'TOP-03-B03-P1'


def pre_execution_recovery(root):
    """Apply the pre-execution evidence rules only to the reviewed Final3 probe."""
    receipt = root/'pre-execution-recovery-0074.json'
    if receipt.is_symlink() or receipt.stat().st_mode & 0o222 or f.run.r.sha(receipt.read_bytes()) != PRE_SHA:
        raise ValueError('pre-execution authorization changed')
    decision = f.run.r.read_json(receipt)
    journal = root/'order/0074.json'
    event = f.run.r.read_json(journal)
    if (f.run.r.sha(journal.read_bytes()) != decision['dispatch_sha256']
            or event['slot_id'] != PRE_SLOT or event['ordinary_attempt'] != 1
            or event['outcome'] != 'hold' or event['quota'] or decision['ordinary_attempt_consumed']
            or decision['disposition'] != 'ABORTED_PRE_EXECUTION'):
        raise ValueError('pre-execution dispatch changed')
    path = root/'TOP-03'/event['run_id']
    if (path.is_symlink() or any(p.is_symlink() or not p.is_file() for p in path.iterdir())
            or {p.name for p in path.iterdir()} != {'prompt.md','request.json','metrics.json','audit.json',
                                                     'integrity-pre.json','integrity-hold.json'}):
        raise ValueError('unexpected pre-execution artifacts')
    row = f.run.r.read_json(path/'metrics.json')
    if (f.run.r.sha((path/'metrics.json').read_bytes()) != event['metrics_sha256']
            or f.run.r.read_json(path/'request.json') != decision['request']
            or f.run.evidence_hashes(path) != decision['evidence_sha256']
            or row['process_status'] != 'not_started' or row['reason'] != 'integrity_pre'
            or row['status'] != 'hold' or row['integrity'] != 'HOLD' or row['evidence_complete']
            or any(row[k] is not None for k in ('session_id','diagnosis_seconds','exit_code','final_diagnostic_report'))
            or any(row[k] for k in f.run.COUNTERS) or f.run.r.read_json(path/'audit.json')['calls']
            or f.run.r.read_json(path/'integrity-hold.json') != {'phase':'pre','exception':'ValueError'}):
        raise ValueError('attempt not conclusively pre-execution')
    pre = f.run.r.read_json(path/'integrity-pre.json')
    base = f.run.legacy.baseline('TOP-03')
    if (pre['lab_id'] != base['lab_id'] or pre['predicates_pass'] or len(pre['missing']) != 9
            or sorted(base['hashes'].keys() - pre['hashes'].keys()) != pre['missing']
            or any(base['hashes'].get(k) != h for k,h in pre['hashes'].items())
            or [(d['node'],d['status']) for d in pre['diagnostics']] != [('R1','observed'),('R2','request_rejected')]):
        raise ValueError('preflight is not the reviewed missing-only observation')
    sample = root.parent/(ID+'-operations')/decision['recovery_check']
    if sample.is_symlink() or f.run.r.sha(sample.read_bytes()) != decision['recovery_sha256']:
        raise ValueError('pre-execution recovery record changed')
    rec = f.run.r.read_json(sample)
    check, = rec['samples']
    if (rec['title'] != 'TOP-03' or rec['check']['state'] != rec['stop']['state'] or rec['stop']['state'] != 'STOPPED'
            or rec['boot']['nodes_booted'] != 5 or check['pass'] is not True or check['changed']
            or not event['ended_at'] < rec['booted_at'] <= check['at'] <= rec['ended_at'] <= decision['recorded_at']):
        raise ValueError('incomplete pre-execution recovery')
    f.run.require_baseline('TOP-03',check['snapshot'])
    return event, row


PRE_CONTROLS = '4956a02f7ed72a66383f740b47dcbccc37aa2375bef6650b5255667207619da9'
EXHAUSTION = SCHEDULE.with_name('final3-exhaustion-amendment.md')
EXHAUSTION_SHA = 'd3f05512c43c2285ddf14d8c9ba02bbed8b7dcf9c812295e98b431082e74b223'
PREFIX_76 = '94a30802170e7f5e0a2fb0ac626a4a96c23993f3c955b4d4767c9b1832279e96'
DECISION_49 = '4fc9eab742a771046ce5cd57bcfb80d9bb4b2a4e55792ce1001e990be54a8d52'
EXHAUSTIBLE = {49:PRE_SLOT, 54:'TOP-03-B04-P3', 55:'TOP-03-B05-P1', 58:'TOP-03-B06-P1', 62:'TOP-03-B07-P2'}


def exhausted_application(root, number, recorded_at):
    """Derive a decision only from both ordinary holds and the first recovery."""
    event, row, post = timeout_hold(root, number, 2)
    index = event['planned_index']
    if (number < 76 or event['alias'] != 'S' or event['slot_id'] != EXHAUSTIBLE.get(index)
            or (index == 49) != (number == 76) or f.run.MAX_ATTEMPTS != 2
            or f.run.r.sha(EXHAUSTION.read_bytes()) != EXHAUSTION_SHA):
        raise ValueError('outside exhausted-slot authorization')
    prefix = f.files(root)[:number]
    history = [f.run.r.read_json(p) for p in prefix]
    attempts = [e for e in history if e.get('slot_id') == event['slot_id']
                and e['sequence'] != 74 and e.get('outcome') != 'deferred_quota']
    if (len(attempts) != 2 or attempts[-1] != event or attempts[0]['ordinary_attempt'] != 1
            or event.get('replacement_for') != attempts[0]['run_id'] or event['run_id'] == attempts[0]['run_id']):
        raise ValueError('missing or unlinked ordinary attempt')
    first = attempts[0]
    original = root/f"integrity-exception-{first['sequence']:04}.json"
    if not original.is_file() or original.is_symlink():
        raise ValueError('missing first-attempt decision')
    prior = f.run.r.read_json(original)
    sample = root.parent/(ID+'-operations')/prior['recovery_check']
    if (prior != standing_application(root, first['sequence'], sample)
            or row['session_id'] == prior['session_id'] or first['alias'] != 'S'
            or not f.run.r.read_json(sample)['ended_at'] < event['at'] <= event['ended_at'] <= recorded_at
            or datetime.fromisoformat(recorded_at) < datetime.fromisoformat('2026-12-20T14:28:12+00:00')):
        raise ValueError('independent recovery or fresh session not verified')
    return dict(campaign_id=ID, amendment_sha256=EXHAUSTION_SHA, recorded_at=recorded_at,
                authority='individual' if index==49 else 'standing', planned_index=index,
                slot_id=event['slot_id'], alias='S', disposition='permanently_unfilled', remaining_attempts=0,
                first_sequence=first['sequence'], first_run_id=first['run_id'],
                first_decision_sha256=f.run.r.sha(original.read_bytes()), recovery_sha256=prior['recovery_sha256'],
                sequence=number, run_id=row['run_id'], session_id=row['session_id'], missing=post['missing'],
                dispatch_sha256=f.run.r.sha(prefix[-1].read_bytes()), metrics_sha256=event['metrics_sha256'],
                journal_sha256=f.run.r.sha(b''.join(p.read_bytes() for p in prefix)))


def exhausted_decision(root, index):
    path = root/f'permanent-unfilled-{index:04}.json'
    if not path.exists():
        return None
    decision = f.run.r.read_json(path)
    if (path.is_symlink() or path.stat().st_mode & 0o222 or decision['planned_index'] != index
            or index == 49 and f.run.r.sha(path.read_bytes()) != DECISION_49
            or decision != exhausted_application(root, decision['sequence'], decision['recorded_at'])):
        raise ValueError('exhausted-slot decision changed')
    return decision


def permanent_slots(root):
    result = {unfilled_decision(root)['slot_id']}
    for index in EXHAUSTIBLE:
        decision = exhausted_decision(root, index)
        if decision:
            result.add(decision['slot_id'])
    if PRE_SLOT not in result or len(result) != len(list(root.glob('permanent-unfilled-*.json'))):
        raise ValueError('missing or unexpected permanent decision')
    return sorted(result)


def verify_controls(root, expected):
    # Bind the operational changes without rewriting any launch-time pins.
    original = root / 'controls.json'
    if f.run.r.sha(original.read_bytes()) != ORIGINAL_CONTROLS:
        raise ValueError('unexpected Final3 launch controls')
    prior = root / 'operational-controls.json'
    if f.run.r.sha(prior.read_bytes()) != '1d91db0a682fea5503f5ffc81f9e04b2fb05d8c7e4d025dc837c74e3af0afa31':
        raise ValueError('original transition changed')
    if f.run.r.sha((root / 'readiness-controls.json').read_bytes()) != READY_SHA:
        raise ValueError('readiness transition changed')
    if f.run.r.sha((root / 'recovery-controls.json').read_bytes()) != RECOVERY_CONTROLS:
        raise ValueError('recovery transition changed')
    if f.run.r.sha((root / 'timeout-controls.json').read_bytes()) != TIMEOUT_CONTROLS:
        raise ValueError('timeout transition changed')
    if f.run.r.sha((root / 'integrity-controls-0056.json').read_bytes()) != INTEGRITY_56:
        raise ValueError('dispatch 56 transition changed')
    if (f.run.r.sha((root/'integrity-controls-0063.json').read_bytes()) != INTEGRITY_63
            or f.run.r.sha(AMENDMENT.read_bytes()) != AMENDMENT_SHA
            or f.run.r.sha(b''.join(p.read_bytes() for p in f.files(root)[:68])) != PREFIX_68):
        raise ValueError('pre-amendment archive or authorization changed')
    if f.run.r.sha((root/'standing-controls.json').read_bytes()) != STANDING_SHA:
        raise ValueError('standing controls changed')
    unfilled_decision(root)
    if f.run.r.sha((root/'completion-controls.json').read_bytes()) != COMPLETION_SHA:
        raise ValueError('completion controls changed')
    pre_execution_recovery(root)
    if (f.run.r.sha((root/'pre-execution-controls.json').read_bytes()) != PRE_CONTROLS
            or f.run.r.sha(b''.join(p.read_bytes() for p in f.files(root)[:76])) != PREFIX_76
            or f.run.r.sha(EXHAUSTION.read_bytes()) != EXHAUSTION_SHA):
        raise ValueError('exhaustion amendment history changed')
    permanent_slots(root)
    transition = f.run.r.read_json(root/'exhaustion-controls.json')
    if transition != dict(campaign_id=ID, controls_sha256=ORIGINAL_CONTROLS,
                          prior_sha256=PRE_CONTROLS, amendment_sha256=EXHAUSTION_SHA,
                          decision_sha256=DECISION_49,
                          dispatch_sha256=DISPATCH, sources={str(p): f.run.r.sha(p.read_bytes())
                                                            for p in (SOURCE, PROGRESS)}):
        raise ValueError('unexpected Final3 operational transition')
    projected = copy.deepcopy(expected)
    pinned = f.run.r.read_json(original)
    for title, stage in projected['stages'].items():
        for path, digest in transition['sources'].items():
            if stage['inputs_sha256'][path] != digest:
                raise ValueError('operational source mismatch')
            stage['inputs_sha256'][path] = pinned['stages'][title]['inputs_sha256'][path]
    VERIFY(root, projected)


def reconciled(root, event, row):
    # Only reviewed failures can be charged as timeouts. Never synthesize
    # a result or count a nonterminal tool as completed in the original audit.
    number = event['sequence']
    if number >= 76 and event['ordinary_attempt'] == 2 and event['planned_index'] in EXHAUSTIBLE:
        decision = exhausted_decision(root, event['planned_index'])
        return bool(decision and decision['sequence']==number and decision['run_id']==row['run_id']
                    and decision['session_id']==row['session_id'] and row['integrity']=='HOLD')
    if number == 74:
        return (event, row) == pre_execution_recovery(root)
    if number == 73:
        decision = unfilled_decision(root)
        return (event == f.run.r.read_json(root/'order/0073.json')
                and row['run_id'] == decision['records'][-1]['run_id'] and row['integrity'] == 'HOLD')
    if number >= 68:
        return standing_exclusion(root, event, row)
    if number in EXCEPTIONS:
        return excluded_integrity(root, event, row)
    if number not in REVIEWS or event['outcome'] != 'hold':
        return False
    slot, pin, count, running = REVIEWS[number]
    title = slot[:6]
    journal = root / f'order/{number:04}.json'
    if f.run.r.sha(journal.read_bytes()) != pin or event != f.run.r.read_json(journal):
        raise ValueError('reviewed dispatch changed')
    path = root / title / event['run_id']
    if (f.run.r.sha((path / 'metrics.json').read_bytes()) != event['metrics_sha256']
            or row != f.run.r.read_json(path / 'metrics.json')
            or f.run.evidence_hashes(path) != row['evidence_sha256']):
        raise ValueError('reviewed timeout evidence changed')
    session = f.run.r.read_json(path / 'session.json')
    events, malformed = f.run.r.events(path / 'stdout.jsonl')
    calls = [e['part'] for e in events if e['type'] == 'tool_use']
    tools = [p for m in session['messages'] for p in m['parts'] if p['type'] == 'tool']
    audit = f.run.call_audit(title, calls)
    if len(tools) != count + running + 1 or tools[-1]['tool'] != 'cml_get_interfaces_for_node':
        raise ValueError('unreviewed tool set')
    for tool in tools[count:-1]:
        state = tool['state']
        args = state['input']
        if (tool['tool'] != 'cml_get_interfaces_for_node' or state['status'] != 'running'
                or set(state) != {'status', 'input', 'time'} or set(state['time']) != {'start'}
                or f.run.static_denial(title, 'get_interfaces_for_node', args)
                or args['node_id'] not in calls[1]['state']['output']):
            raise ValueError('unreviewed unfinished request')
    if (malformed or {e['sessionID'] for e in events} != {row['session_id']}
            or session['info']['id'] != row['session_id'] or session['info']['title'] != path.name
            or f.run.r.extract_prompt(path / 'session.json').encode() != f.run.prompt(title)
            or len(calls) != count or tools[:count] != calls or any(c['state']['status'] != 'completed' for c in calls)
            or tools[-1]['state'] != {'status': 'pending', 'input': {}, 'raw': ''}
            or audit != f.run.r.read_json(path / 'audit.json') or row['reason'] != 'evidence'
            or row['process_status'] != 'session_timeout' or row['final_diagnostic_report']
            or f.run.disposition(row['process_status'], row['integrity'] == 'PASS', True, None,
                                 audit, False, row['attempt']) != ('retry', 'session_timeout')):
        raise ValueError('timeout reconciliation failed')
    return True


class FinalState(f.State):
    def __init__(self, slots):
        super().__init__(slots)
        self.unfilled = set()

    def next(self):
        if self.hold:
            return None
        return next((s for s in self.slots.values() if s.id not in self.accepted
                     and s.id not in self.unfilled and s.alias not in self.blocked), None)

    def complete(self):
        return ({UNFILLED, PRE_SLOT} <= self.unfilled <= {UNFILLED, *EXHAUSTIBLE.values()}
                and not self.hold and not self.blocked
                and len(self.slots) == 63 and self.accepted == set(self.slots) - self.unfilled)

    def apply(self, slot, ordinary, outcome, sid):
        if (slot.id == PRE_SLOT and ordinary == 1 and outcome == 'hold' and sid is None
                and slot.id not in self.interruptions):
            event, _ = pre_execution_recovery(f.ROOT)
            super().apply(slot, ordinary, outcome, sid)
            self.interruptions[slot.id] = event['run_id']
            self.hold = None
            return
        if ordinary == 2 and outcome == 'hold' and (slot.id == UNFILLED or slot.index in EXHAUSTIBLE):
            if slot.id == UNFILLED:
                decision = unfilled_decision(f.ROOT)
                original = f.ROOT / slot.title / decision['records'][-1]['run_id']
                row = f.run.r.read_json(original/'metrics.json')
                authorized = sid == row['session_id'] and row['status'] == 'hold' and row['integrity'] == 'HOLD'
            else:
                decision = exhausted_decision(f.ROOT,slot.index)
                authorized = (decision and sid == decision['session_id'] and slot.id == decision['slot_id']
                              and self.interruptions.get(slot.id) == decision['first_run_id'])
            if authorized:
                # Replay the original hold before resolving only its scheduling effect.
                super().apply(slot, ordinary, outcome, sid)
                self.failures[slot.id] = ordinary
                self.unfilled.add(slot.id)
                self.hold = None
                return
        review = next((n for n, item in REVIEWS.items() if item[0] == slot.id), None)
        exception = next((n for n, item in EXCEPTIONS.items() if item[0] == slot.id), None)
        if exception and ordinary == 1 and outcome == 'hold':
            event = f.run.r.read_json(f.ROOT / f'order/{exception:04}.json')
            row = f.run.r.read_json(f.ROOT / slot.title / event['run_id'] / 'metrics.json')
            if sid == row['session_id'] and excluded_integrity(f.ROOT, event, row):
                # Spend ordinal 1, reserve its session, and link only the next
                # execution. The original metrics and incomplete postflight stand.
                super().apply(slot, 1, 'retry', sid)
                self.interruptions[slot.id] = event['run_id']
                return
        if outcome == 'hold' and ordinary == 1 and slot.title == 'TOP-03':
            for receipt in sorted(f.ROOT.glob('integrity-exception-*.json')):
                decision = f.run.r.read_json(receipt)
                number = decision['sequence']
                if number < 68 or decision['slot_id'] != slot.id or decision['session_id'] != sid:
                    continue
                event = f.run.r.read_json(f.ROOT / f'order/{number:04}.json')
                row = f.run.r.read_json(f.ROOT / slot.title / event['run_id'] / 'metrics.json')
                if standing_exclusion(f.ROOT, event, row):
                    super().apply(slot, 1, 'retry', sid)
                    self.interruptions[slot.id] = event['run_id']
                    return
        if outcome == 'hold' and review and ordinary == 1:
            event = f.run.r.read_json(f.ROOT / f'order/{review:04}.json')
            row = f.run.r.read_json(f.ROOT / slot.title / event['run_id'] / 'metrics.json')
            if row['session_id'] == sid and reconciled(f.ROOT, event, row):
                outcome = 'retry'
        super().apply(slot, ordinary, outcome, sid)


CML = f.cml
TOP02_READY = 210


def ready_cml(action, platform, title):
    boot = CML(action, platform, title)
    if (action, platform, title) == ('start', 'IOL', 'TOP-02'):
        # The first snapshot at boot showed unconverged neighbors. A repeat
        # beginning 208 s after boot matched all ten pinned fingerprints.
        if boot.get('state') != 'STARTED' or boot.get('nodes_booted') != 5:
            raise ValueError('TOP-02 boot incomplete')
        started = f.now()
        time.sleep(TOP02_READY)
        return dict(boot, booted_at=started, ready_at=f.now(), readiness_seconds=TOP02_READY)
    return boot


ATTEMPT = f.run.attempt


def fresh_replacement(campaign, title, model, rep, number, known_ids, previous=None):
    if title == 'TOP-03' and number == 2 and ((model, rep) == (MODELS['L'], 7) or any(
            d['sequence'] >= 68 and MODELS[d['alias']] == model and d['slot_id'].startswith(f'TOP-03-B{rep:02}-')
            for d in (f.run.r.read_json(p) for p in f.ROOT.glob('integrity-exception-*.json')))):
        previous = None
    return ATTEMPT(campaign, title, model, rep, number, known_ids, previous)


EXECUTE = f.execute
SUMMARY = progress.summary
VERIFY_PROGRESS = progress.verify


def execute(root, state):
    code = EXECUTE(root, state)
    return 0 if code == 2 and state.complete() else code


def revised_result(info, root):
    unfilled = permanent_slots(root)
    limit = info['planned'] - len(unfilled)
    info.update(unfilled=unfilled, maximum_accepted=limit, remaining_eligible=limit-info['accepted'],
                all_planned_accepted=False, complete=info['accepted']==limit and not info['held_slot']
                and not info.get('quota_blocked') and not info.get('current_slot'))
    return info


def summary(root=None, operations=None):
    info = revised_result(SUMMARY(root, operations, reconciled=reconciled), root or f.ROOT)
    cell = info['by_topology_and_model']['TOP-03'][MODELS['S']]
    cell['unfilled'] = len(info['unfilled'])
    cell['pre_execution_interruptions'] = 1
    if 'S' in info['quota_blocked']:
        cell['quota_deferred_slots'] -= cell['unfilled']
    return info


def verify_progress():
    return revised_result(VERIFY_PROGRESS(), f.ROOT)


def main(argv):
    root = f.BASE / ID
    with patch.multiple(f, ID=ID, PROFILE=PROFILE, SCHEDULE=SCHEDULE, ROOT=root, MODELS=MODELS,
                        load_schedule=partial(ORIGINAL['load_schedule'], SCHEDULE), controls=controls,
                        State=FinalState, verify_controls=verify_controls, cml=ready_cml, recovery=recovery,
                        execute=execute), \
            patch.object(f.run, 'attempt', fresh_replacement), \
            patch.multiple(progress, summary=summary, verify=verify_progress,
                           OPERATIONS=f.BASE / (ID + '-operations'), UNIT=ID + '.service'):
        if argv == ['status']:
            print(progress.json.dumps(progress.summary(root, progress.OPERATIONS), indent=2))
            return 0
        if argv == ['verify']:
            print(progress.json.dumps(progress.verify(), indent=2))
            return 0
        if argv == ['service-stop']:
            return progress.service_stop()
        if argv[:1] == ['supervise']:
            def child(cmd):
                return subprocess.call([*cmd[:2], str(Path(__file__).resolve()), *cmd[3:]])
            # Reuse the existing receipt and closeout logic with this binding as the child.
            with patch.object(progress, 'subprocess', SimpleNamespace(call=child, run=subprocess.run,
                                                                     SubprocessError=subprocess.SubprocessError)):
                return progress.supervise(argv[1:])
        return f.main(argv)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f'Final3 stopped: {error}')
