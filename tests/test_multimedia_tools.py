"""Synthetic fixtures only. No live service or archive required."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

tools = Path(__file__).resolve().parents[1] / "workstream-b/tools"
sys.path[:0] = [str(tools / "formal-rc1"), str(tools / "evaluation-v2")]
from accounting import ledger
with patch.dict(os.environ, AMC_PROVIDER_HOST="provider.example.invalid"):
    import prepare
    import transport


class Multimedia(unittest.TestCase):
    def test_proxy(self):
        with patch.dict(os.environ, AMC_PROVIDER_HOST="provider.example.invalid"):
            for alias in "SLO":
                self.assertTrue(prepare.compare_proxy(alias))

    def test_outcomes(self):
        self.assertEqual(transport.status(429, b"{}", None)[0]["disposition"], "quota_hold")
        body = {"choices": [{"message": {"role": "assistant", "content": "ok"},
                             "finish_reason": "stop"}]}
        result, text = transport.status(200, json.dumps(body).encode(), None)
        self.assertEqual((result["disposition"], text), ("accepted", "ok"))

    def test_native_gap(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "qc.json").write_text(json.dumps({"checks": {"baseline": True}, "issues": []}))
            rx = dict(packets=4, bytes=900, lost_packets=1, seconds=1, lost_percent=25)
            tx = dict(packets=4, bytes=1200, lost_packets=0)
            for role, counts in [("tx", tx), ("rx", rx)]:
                end = dict(sum_received=rx, sum_sent=tx, streams=[{"udp": {"out_of_order": 0}}])
                events = [dict(event="start"), dict(event="interval", data={"sum": counts}),
                          dict(event="end", data=end)]
                (base / (role + ".jsonl")).write_text("\n".join(map(json.dumps, events)))
            result = ledger(base)
            self.assertTrue(result["aggregate_consistent"])
            self.assertEqual((result["R"], result["L"], result["T"]), (3, 1, 0))
