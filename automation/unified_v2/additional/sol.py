#!/usr/bin/env python3
"""Final3 dependency: IOL lifecycle and atomic journal writes."""

import asyncio
from contextlib import ExitStack
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run
STAGES = {'IOL': (run.PROFILES, run.PRIVATE)}
STOPPED = {'STOPPED', 'DEFINED_ON_CORE'}


def now():
    return datetime.now(timezone.utc).isoformat()


async def cml_action(action, platform, title):
    from cml_mcp.tools.dependencies import cleanup_global_client, get_cml_client_dep

    client = get_cml_client_dep()
    profiles = STAGES[platform][0]
    profile = profiles[title]
    lab_id = profile.lab_id
    lab = f'/labs/{lab_id}'

    async def identity(path, profile, name):
        row = await client.get(path)
        if (row['id'], row['lab_title']) != (profile.lab_id, getattr(profile, 'cml_title', name)):
            raise ValueError('fixture identity mismatch')
        return row

    try:
        row = await identity(lab, profile, title)
        if action == 'check-start':
            ids = await client.get('/labs', params={'show_all': True})
            states = await asyncio.gather(*(client.get(f'/labs/{i}') for i in ids))
            if row['state'] not in STOPPED or lab_id not in ids or any(s['state'] not in STOPPED for s in states):
                raise ValueError('CML Free requires all labs stopped before boot')
            nodes = await client.get(lab + '/nodes', params={'data': True, 'exclude_configurations': True})
            if len(nodes) > 5 or len(nodes) != len(profile.nodes) or {n['label'] for n in nodes} != set(profile.nodes):
                raise ValueError('fixture node set or five-node limit mismatch')
            return {'state': row['state'], 'nodes': len(nodes)}
        if action == 'start':
            if row['state'] not in STOPPED:
                raise ValueError('fixture must be stopped before start')
            await client.put(lab + '/start')
        elif action == 'stop':
            if row['state'] not in STOPPED:
                await client.put(lab + '/stop')
        else:
            raise ValueError('invalid lifecycle action')
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            row = await identity(lab, profile, title)
            if action == 'stop' and row['state'] in STOPPED:
                return {'state': row['state']}
            if action == 'start' and row['state'] == 'STARTED':
                nodes = await client.get(lab + '/nodes', params={'data': True, 'exclude_configurations': True})
                if len(nodes) == len(profile.nodes) and all(n['state'] == 'BOOTED' for n in nodes):
                    return {'state': row['state'], 'nodes_booted': len(nodes)}
            await asyncio.sleep(5)
        raise ValueError(f'CML {action} did not converge')
    finally:
        await cleanup_global_client()


def cml(action, platform, title):
    cmd = ['bash', '-c', 'set -ae; source "$HOME/.config/cml-mcp/credentials"; set +a; '
           'exec "$HOME/.local/bin/uvx" --offline --from "$1" --with pyats --with genie python -B "${@:2}"',
           'sol-lifecycle', f'cml-mcp=={run.r.CML_MCP_VERSION}', str(Path(__file__).resolve()),
           '--lifecycle', action, platform, title]
    result = subprocess.run(cmd, cwd=run.ROOT, capture_output=True, timeout=660, check=False)
    if result.returncode:
        raise ValueError(f'CML {action} failed for {platform}/{title}')
    return json.loads(result.stdout)


def write(path, data):
    pending = path.with_suffix('.pending')
    run.r.write_json(pending, data)
    pending.replace(path)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--lifecycle']:
        try:
            print(json.dumps(asyncio.run(cml_action(*sys.argv[2:]))))
        except Exception as error:
            sys.exit(type(error).__name__)
