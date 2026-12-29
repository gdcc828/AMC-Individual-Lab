"""V2 worker entry point for the existing live inventory and snapshot lifecycle."""

import asyncio
from functools import partial
from importlib import import_module
import json
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from unified import controller as legacy


def command_blocks(commands, text):
    """Decode the stock MCP CLI output, in request order."""
    text = text.replace('\r\n', '\n')
    parts = re.split(r'^Command: ([^\n]+)\nOutput:\n', text, flags=re.M)
    if len(parts) == 1 and len(commands) == 1 and not text.startswith('Command:'):
        return [text]
    if parts[0].strip() or parts[1::2] != commands:
        raise ValueError('missing or unexpected native CLI command blocks')
    return parts[2::2]


async def collect_multiline(probe, call, reconnect, hashes):
    values, diagnostics = {}, []
    for node, checks in probe.PROBES.items():
        commands = list(checks)
        for attempt in (1, 2):
            started = time.monotonic()
            try:
                text = '\n'.join(await call('send_cli_command', label=node, commands='\n'.join(commands)))
            except TimeoutError:
                status = 'request_timeout'
            except ValueError:
                status = 'request_rejected'
            else:
                try:
                    blocks = command_blocks(commands, text)
                except ValueError:
                    status = 'invalid_command_blocks'
                else:
                    status = 'observed'
                    for kind, output in zip(checks.values(), blocks):
                        key = f'{node}:{kind}'
                        try:
                            value = probe.projection(kind, output)
                        except ValueError:
                            status = 'invalid_observation'
                        else:
                            values[key] = value
                            hashes[key] = probe.r.sha(json.dumps(value, sort_keys=True).encode())
            diagnostics.append({'node': node, 'attempt': attempt, 'status': status,
                                'seconds': round(time.monotonic() - started, 3)})
            if status == 'observed':
                break
            if status == 'request_timeout' and attempt == 1:
                try:
                    await reconnect()
                except Exception as error:
                    diagnostics.append({'node': node, 'status': 'reconnect_failed', 'exception': type(error).__name__})
                else:
                    continue
            return {'lab_id': probe.LAB_ID, 'hashes': hashes, 'missing': sorted(probe.expected_keys() - hashes.keys()),
                    'predicates_pass': False, 'diagnostics': diagnostics}
    return {'lab_id': probe.LAB_ID, 'hashes': hashes, 'missing': [],
            'predicates_pass': probe.fault_predicates(values), 'diagnostics': diagnostics}


async def snapshot(title):
    if title == 'TOP-01':
        from unified.top01_iol import worker
        return await worker.snapshot(title)
    # Keep the same profile import, inventory, MCP session and retry timeouts as
    # the frozen worker. Only replace its CLI collection callback in this process.
    folder = 'top' + title[-2:]
    sys.path.insert(0, str(HERE.parent / folder))
    profile = import_module(folder + '.profile')
    profile.TITLE = title
    sys.modules['profile'] = profile
    probe = import_module('top02.probe')
    probe.collect_cli = partial(collect_multiline, probe)
    return await probe.capture()


async def scope_checked(_title):
    # legacy.main has already checked lab identity/state, inventory and captures.
    return {'status': 'PASS'}


def main(action, title, journal=None):
    if action not in {'snapshot', 'validate', 'check'} or (action == 'check' and journal is not None):
        raise ValueError('invalid controller action')
    legacy.HERE = HERE
    legacy.snapshot = scope_checked if action == 'check' else snapshot
    return asyncio.run(legacy.main(action, title, journal))


if __name__ == '__main__':
    try:
        action, title, *args = sys.argv[1:]
        print(json.dumps(main(action, title, Path(args[0]) if args else None)))
    except Exception as error:
        print(f'ValueError: {error}' if type(error) is ValueError else type(error).__name__, file=sys.stderr)
        sys.exit(1)
