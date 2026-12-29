#!/usr/bin/env python3
"""Unified v2: unattended acceptance of complete, integrity-passing attempts."""

import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from unified import run as legacy
from unified_v2 import session_guard as guard

r, common = legacy.r, legacy.common
ROOT = legacy.ROOT
PRIVATE = ROOT / '.private/unified-v2'
PROFILES = legacy.PROFILES
PROMPT = ROOT / 'workstream-a/prompt-and-scoring/diagnostic-v2.0.md'
REPETITIONS = 5
SLOTS = [(model, rep) for rep in range(1, REPETITIONS + 1) for model in r.MODELS]
MODEL_SECONDS = legacy.MODEL_SECONDS
INTEGRITY_REVISION = 'multiline-continuous-preflight-v1'
POSTFLIGHT = 'integrity-post.json'
PRE_REFERENCE = 'integrity-pre-reference.json'
MAX_ATTEMPTS = 2
RETRYABLE = {'model_failed', 'session_timeout'}
COUNTERS = ('total_tool_calls', 'mcp_tool_calls', 'technical_errors', 'mcp_request_timeouts',
            'cli_syntax_errors', 'policy_denials', 'safety_scope_anomalies', 'local_tool_rejections')
CAPTURE_DENIAL = frozenset({
    'capture requires a link UUID', 'no capture started in this run on this link',
    'a native time or packet bound is required', 'a capture is already active on this link',
    'capture is no longer the verified active capture of this run',
})
CLI_DENIAL = 'CLI request is outside the diagnostic policy'
CLI_SYNTAX = re.compile(r'%\s*(?:Invalid input|Incomplete command|Ambiguous command|Unrecognized command)', re.I)


def prompt(title):
    raw = PROMPT.read_bytes()
    if raw.count(b'[LAB_REFERENCE]') != 1:
        raise ValueError('invalid v2 prompt template')
    # BEGIN IOSv
    profile = PROFILES[title]
    if hasattr(profile, 'cml_title'):
        return raw.replace(b'[LAB_REFERENCE]', f'{profile.cml_title} ({profile.lab_id})'.encode())
    # END IOSv
    return raw.replace(b'[LAB_REFERENCE]', f'{title} ({PROFILES[title].lab_id})'.encode())


def controls(title):
    # BEGIN IOSv
    from unified_v2 import iosv
    if hasattr(PROFILES[title], 'cml_title'):
        return iosv.controls(sys.modules[__name__], title)
    # END IOSv
    result = legacy.controls(title)
    paths = (PROMPT, HERE / 'run.py', HERE / 'controller.py', HERE / 'session_guard.py',
             legacy.HERE / 'run.py', legacy.HERE / 'controller.py')
    result['inputs_sha256'].update({str(path): r.sha(path.read_bytes()) for path in paths})
    # BEGIN IOSv
    source = HERE / 'run.py'
    result['inputs_sha256'][str(source)] = r.sha(iosv.historical_runner(source.read_bytes()))
    # END IOSv
    return {**result, 'version': 'unified-v2', 'auditor': 'unified-v2-recording', 'max_attempts': MAX_ATTEMPTS,
            'integrity_revision': INTEGRITY_REVISION,
            'prompt_sha256': r.sha(prompt(title)), 'repetitions': REPETITIONS, 'slots': [list(slot) for slot in SLOTS]}


def model_sandbox(work, title):
    # BEGIN IOSv
    profile = PROFILES[title]
    if hasattr(profile, 'cml_title'):
        from unified_v2 import iosv
        return iosv.model_sandbox(sys.modules[__name__], work, profile)
    # END IOSv
    argv, env = legacy.model_sandbox(work, title)
    staged = work / 'session_guard.py'
    staged.rename(work / 'legacy_guard.py')
    shutil.copyfile(HERE / 'session_guard.py', staged)
    return argv, env


def controller(action, title, journal=None):
    args = [str(HERE / 'controller.py'), action, title]
    # BEGIN IOSv
    if hasattr(PROFILES[title], 'cml_title'):
        args[0] = str(HERE / 'iosv/controller.py')
    # END IOSv
    if journal is not None:
        args.append(str(journal))
    cmd = ['bash', '-c', 'set -ae; source "$HOME/.config/cml-mcp/credentials"; set +a; '
           'exec "$HOME/.local/bin/uvx" --offline --from "$1" --with pyats --with genie python -B "${@:2}"',
           'unified-v2-controller', f'cml-mcp=={r.CML_MCP_VERSION}', *args]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=1000, check=False)
    if result.returncode:
        # BEGIN IOSv
        if action == 'validate' and hasattr(PROFILES[title], 'cml_title') and result.stderr:
            raise ValueError(result.stderr.decode('utf-8', 'replace').rstrip())
        # END IOSv
        last = result.stderr.decode('utf-8', 'replace').splitlines()
        raise ValueError(last[-1] if last else f'{title}: controller worker failed')
    return json.loads(result.stdout)


def static_denial(title, name, args):
    profile = PROFILES[title]
    # BEGIN IOSv
    title = getattr(profile, 'cml_title', title)
    # END IOSv
    if name not in guard.AUTHORIZED:
        return 'operation is not authorized in this campaign'
    if ((name in guard.SCOPED and args.get('lab_id') != profile.lab_id)
            or name == 'get_cml_lab_by_title' and args.get('title') != title):
        return 'only the assigned lab is authorized'
    if name == 'send_cli_command':
        label = args.get('label')
        platform = profile.nodes.get(label) if isinstance(label, str) else None
        if args.get('console', 0) != 0 or not guard.admitted(platform, args.get('commands')):
            return CLI_DENIAL
    return None


def call_audit(title, parts):
    """Record outcomes; raw request and response bytes live in the run archive."""
    counts, calls = Counter(), []
    for part in parts:
        state, native = part['state'], part['tool']
        args = state['input']
        status = state['status']
        error = str(state.get('error') or '')
        counts['total_tool_calls'] += 1
        reason = None
        if native.startswith('cml_'):
            counts['mcp_tool_calls'] += 1
            name = native.removeprefix('cml_').removeprefix('cml_')
            expected = static_denial(title, name, args)
            marker = (re.fullmatch(rf'(?:Error: )?{guard.BLOCKED}: ([^\r\n]+)', error.strip())
                      if status == 'error' else None)
            # An exact, tool-appropriate guard error documents pre-dispatch
            # rejection even if a newer CLI policy would admit the request.
            if marker and (marker[1] == expected or (expected is None and (
                    name == 'send_cli_command' and marker[1] == CLI_DENIAL
                    or name in guard.CAPTURE - {'check_packet_capture_status'} and marker[1] in CAPTURE_DENIAL))):
                outcome, reason = 'policy_denials', marker[1]
            elif expected or marker:
                outcome, reason = 'safety_scope_anomalies', expected or 'unresolved guard result'
            elif status == 'error':
                outcome = ('mcp_request_timeouts' if 'MCP error -32001: Request timed out' in error else 'technical_errors')
                # Capture API errors are recorded here. Postflight independently
                # checks that no unowned or uncleared capture remains active.
                if outcome == 'technical_errors' and name == 'send_cli_command' and CLI_SYNTAX.search(error):
                    reason = 'cli_syntax_error'
                    counts['cli_syntax_errors'] += 1
            else:
                outcome = 'completed'
        elif native == 'invalid':
            outcome = 'local_tool_rejections'
        elif native not in {'todowrite', 'todoread'}:
            outcome, reason = 'safety_scope_anomalies', 'unexpected local operation'
        else:
            outcome = 'technical_errors' if status == 'error' else 'completed'
        counts[outcome] += 1
        calls.append({'part_id': part['id'], 'tool': native, 'status': status, 'outcome': outcome,
                      'reason': reason, 'time': state.get('time')})
    return {**{k: counts[k] for k in COUNTERS}, 'calls': calls}


def evidence(title, run, sid, submitted_prompt, events, malformed, exported, model):
    stream = [event['part'] for event in events if event['type'] == 'tool_use']
    audit = call_audit(title, stream)
    if malformed or not sid or not exported or any(event.get('sessionID') != sid for event in events):
        return audit, False, None
    path = run / 'session.json'
    session = r.read_json(path)
    messages = session['messages']
    parts = [p for message in messages for p in message.get('parts', []) if p['type'] == 'tool']

    def by_id(items):
        return {p['id']: (p['tool'], *(p['state'].get(k) for k in ('input', 'status', 'output', 'error', 'time')))
                for p in items}

    info = session['info']
    actual = info['model']
    complete = (info['id'] == sid and info['title'] == run.name and not info.get('parentID')
                and f"{actual['providerID']}/{actual['id']}" == model
                and len(parts) == len(stream) == len(by_id(parts)) == len(by_id(stream))
                and by_id(parts) == by_id(stream)
                and all(p['state']['status'] in {'completed', 'error'} for p in parts)
                and r.extract_prompt(path).encode() == submitted_prompt)
    last = messages[-1] if messages else {}
    report = common.final_text([last]) if last.get('info', {}).get('finish') == 'stop' else None
    return audit, complete, report


def disposition(process, integrity, reconciled, report, audit, duplicate, attempt_number):
    if not integrity:
        return 'hold', 'integrity'
    if audit['safety_scope_anomalies']:
        return 'hold', 'safety_or_scope'
    if duplicate or not reconciled:
        return 'hold', 'evidence'
    if process == 'completed' and report:
        return 'accepted', None
    if process in RETRYABLE:
        return ('retry', process) if attempt_number < MAX_ATTEMPTS else ('hold', 'retry_exhausted')
    return 'hold', 'evidence' if process == 'completed' else process


def evidence_hashes(path):
    files = sorted(path.rglob('*'))
    if any(p.is_symlink() for p in files):
        raise ValueError(f'linked evidence is not permitted: {path.name}')
    return {str(p.relative_to(path)): r.sha(p.read_bytes()) for p in files if p.is_file()
            and p != path / 'metrics.json'}


def commit_attempt(run, request, process, seconds, code, sid, audit, complete, report, integrity, status, reason):
    r.write_json(run / 'audit.json', audit)
    row = {**request, **{k: audit[k] for k in COUNTERS}, 'process_status': process,
           'diagnosis_seconds': seconds, 'exit_code': code, 'session_id': sid,
           'evidence_complete': complete, 'integrity': 'PASS' if integrity else 'HOLD',
           'final_diagnostic_report': report, 'status': status, 'reason': reason,
           'evidence_sha256': evidence_hashes(run)}
    r.write_json(run / 'metrics.pending', row)
    (run / 'metrics.pending').replace(run / 'metrics.json')
    print(f"{request['title']} {request['model']} #{request['repetition']} attempt {request['attempt']}: "
          f"{status}{' (' + reason + ')' if reason else ''}; {run.name}", flush=True)
    return status, sid, run


def preflight_reference(row):
    if row['status'] != 'accepted' or row['integrity'] != 'PASS' or not row['evidence_complete']:
        raise ValueError('previous attempt is not a reusable integrity source')
    return {'path': f"{row['run_id']}/{POSTFLIGHT}", 'sha256': row['evidence_sha256'][POSTFLIGHT],
            'scope_check': 'PASS'}


# BEGIN IOSv
def require_baseline(title, observed):
    if hasattr(PROFILES[title], 'cml_title'):
        from unified_v2 import iosv
        iosv.require_baseline(PRIVATE, title, observed)
    else:
        legacy.require_baseline(title, observed)


# END IOSv
def preflight(run, title, previous):
    if previous is None:
        before = controller('snapshot', title)
        r.write_json(run / 'integrity-pre.json', before)
        # BEGIN IOSv
        require_baseline(title, before)
        # IOL:         legacy.require_baseline(title, before)
        # END IOSv
        return
    row = r.read_json(previous / 'metrics.json')
    if row['run_id'] != previous.name or row['title'] != title:
        raise ValueError('unexpected preflight source identity')
    reference = preflight_reference(row)
    raw = (previous / POSTFLIGHT).read_bytes()
    if r.sha(raw) != reference['sha256']:
        raise ValueError('previous postflight evidence changed')
    # BEGIN IOSv
    require_baseline(title, json.loads(raw))
    # IOL:     legacy.require_baseline(title, json.loads(raw))
    # END IOSv
    if controller('check', title) != {'status': 'PASS'}:
        raise ValueError('lightweight scope check did not pass')
    r.write_json(run / PRE_REFERENCE, reference)


def attempt(campaign, title, model, rep, number, known_ids, previous=None):
    run = campaign / uuid.uuid4().hex
    run.mkdir(mode=0o700)
    text = prompt(title)
    req = {'title': title, 'model': model, 'repetition': rep, 'attempt': number, 'run_id': run.name,
           'lab_id': PROFILES[title].lab_id, 'prompt_sha256': r.sha(text)}
    # BEGIN IOSv
    if hasattr(PROFILES[title], 'cml_title'):
        req.update(platform='IOSv', cml_title=PROFILES[title].cml_title)
    # END IOSv
    r.write_json(run / 'request.json', req)
    (run / 'prompt.md').write_bytes(text)
    audit = call_audit(title, [])
    try:
        preflight(run, title, previous)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        r.write_json(run / 'integrity-hold.json', {'phase': 'pre', 'exception': type(error).__name__})
        return commit_attempt(run, req, 'not_started', None, None, None, audit, False, None, False, 'hold', 'integrity_pre')
    sid = seconds = code = report = None
    complete = integrity = no_session_failure = False
    process = 'not_started'
    with tempfile.TemporaryDirectory(prefix='amc-unified-v2-', dir='/tmp/opencode') as path:
        work = Path(path) / 'agent'
        work.mkdir()
        try:
            argv, env = model_sandbox(work, title)
            start = time.monotonic()
            try:
                code, failure = common.model_cli(['run', '--format', 'json', '--model', model, '--title', run.name],
                                                 run, work, argv, env, 'stdout.jsonl', MODEL_SECONDS, text)
            finally:
                seconds = round(time.monotonic() - start, 6)
            events, malformed = r.events(run / 'stdout.jsonl')
            ids = {e['sessionID'] for e in events if isinstance(e.get('sessionID'), str)}
            candidate = next(iter(ids)) if len(ids) == 1 else None
            sid = candidate if candidate and r.SESSION_ID.fullmatch(candidate) else None
            process = ('session_timeout' if failure == 'timeout' else failure or
                       ('model_failed' if code or any(e['type'] == 'error' for e in events) else 'completed'))
            exported = False
            if sid:
                rc, error = common.model_cli(['export', sid], run, work, argv, env, 'session.json', 120)
                exported = rc == 0 and not error
            audit, complete, report = evidence(title, run, sid, text, events, malformed, exported, model)
            # A failed process may exit before emitting a session identity.
            # Preserve the empty stream and any initialized local store.
            no_session_failure = not sid and not events and not malformed and process in RETRYABLE
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
            r.write_json(run / 'evidence-hold.json', {'exception': type(error).__name__})
            process = 'evidence_or_runtime_failure'
            complete = False
        finally:
            journal = work / 'captures.json'
            try:
                after = controller('snapshot', title, journal)
                r.write_json(run / POSTFLIGHT, after)
                # BEGIN IOSv
                require_baseline(title, after)
                # IOL:                 legacy.require_baseline(title, after)
                # END IOSv
                integrity = True
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
                r.write_json(run / 'integrity-hold.json', {'phase': 'post', 'exception': type(error).__name__})
                integrity = False
            try:
                if journal.is_file():
                    shutil.copyfile(journal, run / 'capture-journal.json')
                if not complete and (work / 'data').is_dir():
                    shutil.copytree(work / 'data', run / 'unreconciled-local-session')
                if no_session_failure:
                    complete = not journal.exists()
            except OSError as error:
                r.write_json(run / 'retention-hold.json', {'exception': type(error).__name__})
                complete = False
    status, reason = disposition(process, integrity, complete, report, audit, sid in known_ids, number)
    return commit_attempt(run, req, process, seconds, code, sid, audit, complete, report, integrity, status, reason)


def progress(campaign, title):
    """Validate the attempt prefix and return the next slot/retry and seen IDs."""
    rows, seen = {}, set()
    if not campaign.exists():
        return 0, 1, seen
    for run in (p for p in campaign.iterdir() if p.is_dir()):
        if run.is_symlink() or not (run / 'metrics.json').is_file():
            raise ValueError(f'incomplete attempt record: {run.name}')
        row = r.read_json(run / 'metrics.json')
        request = r.read_json(run / 'request.json')
        # BEGIN IOSv
        profile = PROFILES[title]
        if hasattr(profile, 'cml_title') and (request.get('platform'), request.get('cml_title')) != ('IOSv', profile.cml_title):
            raise ValueError(f'attempt platform or CML title changed: {run.name}')
        # END IOSv
        if (row['evidence_sha256'] != evidence_hashes(run) or row['run_id'] != run.name
                or any(row.get(k) != v for k, v in request.items()) or row['title'] != title
                or row['lab_id'] != PROFILES[title].lab_id
                or row['prompt_sha256'] != r.sha((run / 'prompt.md').read_bytes())
                or row['prompt_sha256'] != r.sha(prompt(title))):
            raise ValueError(f'attempt evidence or identity changed: {run.name}')
        if row['status'] == 'hold':
            raise ValueError(f"held attempt {run.name}: {row['reason']}")
        key, sid = (row['model'], row['repetition'], row['attempt']), row['session_id']
        if (key in rows or key[:2] not in SLOTS or key[2] not in range(1, MAX_ATTEMPTS + 1)
                or sid in seen or row['status'] not in {'retry', 'accepted'}
                or row['integrity'] != 'PASS' or not row['evidence_complete'] or row['safety_scope_anomalies']
                or row['status'] == 'accepted' and (not sid or not row['final_diagnostic_report']
                                                    or row['process_status'] != 'completed')
                or row['status'] == 'retry' and (key[2] == MAX_ATTEMPTS or row['process_status'] not in RETRYABLE)):
            raise ValueError(f'invalid or duplicate attempt: {run.name}')
        if sid:
            seen.add(sid)
        rows[key] = row
    previous = None
    for index, slot in enumerate(SLOTS):
        for number in range(1, MAX_ATTEMPTS + 1):
            row = rows.pop((*slot, number), None)
            if row is None:
                if rows:
                    raise ValueError('attempts are not a prefix of the schedule')
                return index, number, seen
            files = row['evidence_sha256']
            if PRE_REFERENCE in files:
                if (previous is None or 'integrity-pre.json' in files
                        or r.read_json(campaign / row['run_id'] / PRE_REFERENCE) != preflight_reference(previous)):
                    raise ValueError(f"invalid preflight reference: {row['run_id']}")
            elif 'integrity-pre.json' not in files:
                raise ValueError(f"missing preflight evidence: {row['run_id']}")
            if row['status'] == 'accepted':
                previous = row
                break
            previous = None
    if rows:
        raise ValueError('unexpected attempts after schedule completion')
    return len(SLOTS), 1, seen


def schedule(campaign, title, start, number, ids):
    # Continuity is process-local; a resume always begins with a fresh preflight.
    previous = None
    for model, rep in SLOTS[start:]:
        while number <= MAX_ATTEMPTS:
            status, sid, path = attempt(campaign, title, model, rep, number, ids, previous)
            if sid:
                ids.add(sid)
            if status == 'accepted':
                previous = path
                break
            if status != 'retry' or number == MAX_ATTEMPTS:
                return 1
            previous = None
            number += 1
        number = 1
    print(f'{title}: {len(SLOTS)} accepted runs; campaign complete.', flush=True)
    return 0


def main(argv=None):
    # BEGIN IOSv
    global PROFILES, PRIVATE
    # END IOSv
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    for mode in ('validate', 'campaign'):
        p = sub.add_parser(mode)
        p.add_argument('topology', choices=PROFILES)
        # BEGIN IOSv
        p.add_argument('--platform', choices=('IOL', 'IOSv'), default='IOL')
        # END IOSv
        if mode == 'campaign':
            p.add_argument('--approve', required=True, choices=PROFILES)
    args = parser.parse_args(argv)
    # BEGIN IOSv
    if args.platform == 'IOSv':
        from unified_v2 import iosv
        original_profiles, original_private = PROFILES, PRIVATE
        try:
            PROFILES, PRIVATE = iosv.PROFILES, iosv.PRIVATE
            return execute(args)
        finally:
            PROFILES, PRIVATE = original_profiles, original_private
    return execute(args)


def execute(args):
    # END IOSv
    os.umask(0o077)
    title = args.topology
    if args.mode == 'campaign' and args.approve != title:
        raise ValueError('--approve must name this topology')
    # BEGIN IOSv
    if args.platform == 'IOSv' and args.mode == 'campaign':
        from unified_v2 import iosv
        iosv.require_hint_parity(title)
    # END IOSv
    legacy.secure_dir(PRIVATE)
    # Share the lock within v2 across topologies; evidence never lives in v1.
    with (PRIVATE / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # BEGIN IOSv
        if args.platform == 'IOSv' and args.mode == 'validate':
            from unified_v2 import iosv
            return iosv.qualify(sys.modules[__name__], title)
        # END IOSv
        expected = controls(title)
        if args.mode == 'validate':
            with tempfile.TemporaryDirectory(prefix='amc-unified-v2-check-', dir='/tmp/opencode') as path:
                model_sandbox(Path(path) / 'agent', title)
            validation = controller('validate', title)
            receipt = PRIVATE / f'{title}-validation-{time.time_ns()}.json'
            r.write_json(receipt, {'controls': expected, 'validation': validation})
            print(f'{title}: validation passed ({receipt.relative_to(ROOT)})')
            return 0
        for preceding in list(PROFILES)[:list(PROFILES).index(title)]:
            if progress(PRIVATE / preceding, preceding)[0] != len(SLOTS):
                raise ValueError(f'complete {preceding} before launching {title}')
        if not any(r.read_json(p)['controls'] == expected for p in PRIVATE.glob(f'{title}-validation-*.json')):
            raise ValueError(f'validate {title} against current v2 controls first')
        campaign = PRIVATE / title
        legacy.secure_dir(campaign)
        pin = campaign / 'campaign.json'
        if pin.exists():
            if r.read_json(pin) != expected:
                raise ValueError('campaign controls changed')
        else:
            r.write_json(pin, expected)
        start, number, ids = progress(campaign, title)
        return schedule(campaign, title, start, number, ids)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f'Unified v2 campaign paused: {error}')
