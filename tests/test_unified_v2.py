"""Offline V2 tests: no model sessions or live CML clients."""

import asyncio
from datetime import datetime, timezone
from importlib import import_module
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'automation'))
from unified_v2 import controller as worker, run, session_guard as guard

TITLE = 'TOP-03'
LAB = run.PROFILES[TITLE].lab_id


def cli(text, *, status='completed', error=None, output=None, lab=LAB, ident='part', label='R1'):
    return {'id': ident, 'tool': 'cml_send_cli_command', 'type': 'tool',
            'state': {'status': status, 'input': {'lab_id': lab, 'label': label, 'commands': text},
                      'error': error, 'output': output, 'time': {'start': 1, 'end': 5}}}


class UnifiedV2(unittest.TestCase):
    def test_policy_surface(self):
        allowed = {
            'ios': ['show ip ospf interface brief', 'show unfamiliar-read-only-diagnostic',
                     'show running-config | include interface|router ospf',
                     'ping 192.0.2.10 repeat 3\nping ipv6 2001:db8::10 repeat 3',
                     'traceroute ipv6 2001:db8::10 numeric', 'show clock; show mac address-table',
                     'show', 'ping -c 3 192.0.2.10', 'ping 192.0.2.10 count 3'],
            'linux': ['ip -br a\nip r\nip -6 route show', 'ip route get 192.0.2.4',
                      'ip addr show | grep -E "scope (global|link)"', 'ping -6 -c3 2001:db8::10',
                      'ping -c 3 192.0.2.10', 'tracepath6 2001:db8::10', 'ss -tuln', 'netstat -rn',
                      'ip -brief addr; ip r', 'ip a | grep "scope;global"; arp -n'],
        }
        blocked = {
            'ios': ['configure terminal', 'reload', 'show history', 'sh log', 'show tech',
                    'show running-config | redirect flash:file', 'show clock; reload',
                    'show clock; show history', 'ping', 'ping ipv6', 'ping 192.0.2.4 rep 0'],
            'linux': ['ip r del default', 'ip -batch file', 'ss -K', 'ifconfig eth0 down',
                      'ping 192.0.2.10', 'ping -c 2 -c 0 192.0.2.10', 'ping -fc2 192.0.2.10',
                      'cat /etc/shadow', 'ip a | grep -f secret', 'ip a | grep *.txt',
                      'ip a | grep route /etc/hosts', 'ip a; ip r del default', 'ip a | sh'],
        }
        for platform, commands in allowed.items():
            for text in commands:
                with self.subTest(text=text):
                    self.assertTrue(guard.admitted(platform, text))
            for text in blocked[platform]:
                with self.subTest(text=text):
                    self.assertFalse(guard.admitted(platform, commands[0] + '\n' + text))
        self.assertFalse(guard.admitted(None, 'show clock'))

    def test_audit_and_disposition(self):
        parts = [cli('show unfamiliar', status='error', error='% Invalid input detected', ident='syntax'),
                 cli('show ip route', status='error', error='MCP error -32001: Request timed out', ident='timeout'),
                 cli('show ip route', status='error', error='console disconnected', ident='other'),
                 cli('show clock', lab='other', status='error', ident='denial',
                     error=guard.BLOCKED + ': only the assigned lab is authorized')]
        audit = run.call_audit(TITLE, parts)
        self.assertEqual([audit[k] for k in ('technical_errors', 'cli_syntax_errors', 'mcp_request_timeouts',
                                             'policy_denials', 'safety_scope_anomalies')], [2, 1, 1, 1, 0])
        cases = [
            ('completed', True, True, 'No faults found.', False, 1, 'accepted', None),
            ('completed', True, True, None, False, 1, 'hold', 'evidence'),
            ('completed', True, True, 'Final', True, 1, 'hold', 'evidence'),
            ('session_timeout', True, True, None, False, 1, 'retry', 'session_timeout'),
            ('model_failed', True, True, None, False, 2, 'hold', 'retry_exhausted'),
            ('model_failed', False, True, None, False, 1, 'hold', 'integrity'),
            ('model_failed', True, False, None, False, 1, 'hold', 'evidence'),
        ]
        for process, integrity, exact, report, duplicate, n, status, reason in cases:
            self.assertEqual(run.disposition(process, integrity, exact, report, audit, duplicate, n), (status, reason))
        breach = run.call_audit(TITLE, [cli('show clock', lab='other', output=guard.BLOCKED + ': only the assigned lab is authorized')])
        self.assertEqual(breach['safety_scope_anomalies'], 1)
        self.assertEqual(run.disposition('completed', True, True, 'Report', breach, False, 1), ('hold', 'safety_or_scope'))

    def test_integrity_multiline_matches_per_command_projections(self):
        for title in ('TOP-02', 'TOP-03'):
            package = 'top' + title[-2:]
            with patch.dict(sys.modules, {'diagnostic_policy': import_module(f'{package}.diagnostic_policy')}):
                profile = import_module(f'{package}.profile')
            commands = profile.PROBES
            expected_keys = {'topology'} | {f'{n}:{k}' for n, checks in commands.items() for k in checks.values()}
            probe = SimpleNamespace(PROBES=commands, LAB_ID=run.PROFILES[title].lab_id, r=run.r,
                                    projection=profile.projection, fault_predicates=profile.fault_predicates,
                                    expected_keys=lambda: expected_keys)
            config = {'R1': '\ninterface Ethernet0/1\n ipv6 ospf 1 area 0\n',
                      'R2': '\ninterface Ethernet0/1\n ipv6 ospf 1 area 1\ninterface Ethernet0/0\n'
                            ' ipv6 traffic-filter BRANCH-FILTER out\nipv6 access-list BRANCH-FILTER\n'
                            ' sequence 10 deny ipv6 2001:DB8:10::/64 2001:DB8:20::/64\n sequence 20 permit ipv6 any any\n'}

            def sample(node, kind):
                return {
                    'config': f'hostname {node}\n{config.get(node, "")}end',
                    'mtu': f'Ethernet0/0 is up, line protocol is up\n  MTU is {1400 if node == "DSW1" else 1500} bytes',
                    'neighbors': ('Neighbor ID Interface ID\n3.3.3.3 1 FULL/DR 00:01 4 Ethernet0/2'
                                  if title == 'TOP-03' else '3.3.3.3 1 INIT/DR 00:01 10.0.13.1 Ethernet0/0\n'
                                                           '2.2.2.2 1 FULL/DR 00:01 10.0.23.1 Ethernet0/1'),
                    'address': '    inet 192.0.2.2/24 scope global eth0\n    inet6 2001:db8::2/64 scope global',
                    'gateway4': 'default via 192.0.2.1 dev eth0', 'gateway6': 'default via 2001:db8::1 dev eth0',
                    'client_route': 'default via 192.0.2.1 dev eth0\n192.0.2.0/24 dev eth0',
                }[kind]

            calls, reconnects = [], []

            async def call(name, label, commands):
                self.assertEqual(name, 'send_cli_command')
                calls.append((label, commands))
                if label == next(iter(probe.PROBES)) and len(calls) == 1:
                    raise TimeoutError
                checks = probe.PROBES[label]
                if len(checks) == 1:
                    return [sample(label, next(iter(checks.values())))]
                return [''.join(f'Command: {c}\r\nOutput:\r\n{sample(label, k)}\r\n' for c, k in checks.items())]

            async def reconnect():
                reconnects.append(True)

            result = asyncio.run(worker.collect_multiline(probe, call, reconnect, {'topology': 'test'}))
            expected = {f'{n}:{k}': run.r.sha(json.dumps(profile.projection(k, sample(n, k)), sort_keys=True).encode())
                        for n, checks in commands.items() for k in checks.values()}
            self.assertEqual(result['hashes'], {'topology': 'test', **expected})
            self.assertEqual(calls, [calls[0], *((n, '\n'.join(group)) for n, group in commands.items())])
            self.assertEqual(len(reconnects), 1)
            self.assertTrue(result['predicates_pass'])
            self.assertFalse(result['missing'])

            for output, status in (('Command: show running-config\nOutput:\nhostname R1\nend', 'invalid_command_blocks'),
                                   (None, 'invalid_observation')):
                async def bad_call(name, label, commands):
                    return [output] if output else [''.join(f'Command: {c}\nOutput:\n% Invalid input\n'
                                                            for c in commands.splitlines())]

                result = asyncio.run(worker.collect_multiline(probe, bad_call, reconnect, {'topology': 'test'}))
                self.assertEqual(result['diagnostics'][0]['status'], status)
                self.assertEqual(set(result['missing']), expected_keys - {'topology'})
                self.assertFalse(result['predicates_pass'])
