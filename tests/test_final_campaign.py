import collections
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/unified_v2'))
import final_campaign as f
import final_campaign_progress as progress


def quota_event(code='user_quota_exceeded', status=429):
    return {'type': 'error', 'error': {'name': 'APIError', 'data': {'statusCode': status,
            'responseBody': json.dumps({'error': {'code': code}}), 'responseHeaders': {'Retry-After': '60'}}}}


class FinalCampaign(unittest.TestCase):
    def test_only_confirmed_quota(self):
        self.assertEqual(f.quota_evidence([quota_event()]), {'http_status': 429, 'code': 'user_quota_exceeded',
                                                              'headers': {'retry-after': '60'}})
        for events, malformed in [([quota_event('rate_limit_exceeded')], False),
                                  ([quota_event(status=400)], False), ([quota_event()], True),
                                  ([{'type': 'tool_use', 'error': quota_event()['error']}], False),
                                  ([quota_event(), quota_event(status=500)], False)]:
            self.assertIsNone(f.quota_evidence(events, malformed))

    def test_quota_on_ordinary_second_attempt_and_safety_guard(self):
        row = dict(process_status='model_failed', integrity='PASS', evidence_complete=True,
                   safety_scope_anomalies=0, status='hold', reason='retry_exhausted')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / 'stdout.jsonl').write_text(json.dumps(quota_event()) + '\n')
            self.assertEqual(f.outcome(path, row)[0], 'deferred_quota')
            for change in (dict(integrity='HOLD'), dict(evidence_complete=False), dict(safety_scope_anomalies=1),
                           dict(reason='evidence')):
                self.assertEqual(f.outcome(path, {**row, **change})[0], 'hold')
