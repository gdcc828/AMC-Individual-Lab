"""Evidence checks for a failed readiness/integrity probe that never dispatched."""

import json
import stat
import time

from eligibility import controller_file, matching_snapshot, require, sha
from integrity import LAB_ID


ABORTED = "ABORTED_PRE_EXECUTION"
RECORD = "pre-execution-recovery.json"
PRE_ONLY = {"request.json", "prompt.md", "probe-plan.json", "audit.json", "metrics.json",
            "metrics.csv", "integrity.json", "integrity-pre.json"}


def pre_execution_evidence(run, controls, models):
    require(not run.is_symlink(), "run directory is a symlink")
    files = {path.name for path in run.iterdir()}
    names = PRE_ONLY | (files & {"integrity-pre.stderr"})
    require(names <= files <= names | {RECORD, "resolved-hold.json"}, "missing or unexpected execution evidence")
    raw = {name: controller_file(run / name) for name in sorted(names)}
    load = lambda name: json.loads(raw[name])
    row, req = load("metrics.json"), load("request.json")
    require(all(row[k] == v for k, v in req.items()) and req["run_id"] == run.name
            and req["mode"] in {"batch", "pilot"} and req["model"] in models
            and type(req["repetition"]) is int and req["repetition"] > 0
            and req["lab_id"] == LAB_ID and req["auditor_version"] == controls["auditor_version"],
            "original request and metrics do not identify the same slot")
    require(req["prompt_sha256"] == controls["prompt_sha256"] == sha(raw["prompt.md"])
            and controls["plan_sha256"] == sha(raw["probe-plan.json"]), "original controls do not match")
    require(row["process_status"] == "not_started" and row["prompt_verified"] is False
            and all(row[k] is None for k in ("session_id", "diagnosis_seconds", "exit_code", "total_tool_calls",
                                             "cml_mcp_tool_calls", "tool_errors", "final_diagnostic_report"))
            and all(row[k] == "REVIEW" for k in ("safety_status", "integrity_status", "validity_status"))
            and load("audit.json") == {"assessment": "REVIEW", "auditor_version": req["auditor_version"]},
            "attempt is not conclusively pre-execution")
    pre = load("integrity-pre.json")
    expected = controls["baseline"]
    observed = pre["hashes"]
    missing = sorted(expected.keys() - observed.keys())
    require(pre["lab_id"] == LAB_ID and bool(missing) and sorted(pre["missing"]) == missing
            and all(k in expected and v == expected[k] for k, v in observed.items())
            and load("integrity.json") == {"status": "REVIEW", "missing": missing, "changed": []},
            "preflight is inconclusive or includes a baseline mismatch")
    return req, {name: sha(data) for name, data in raw.items()}


def hold_bytes(run, path):
    raw = controller_file(path)
    require(json.loads(raw) == {"run": str(run)}, "hold does not identify the pre-execution attempt")
    return raw


def validate_recovery(run, historical, controls, models, hold, probe_pins=()):
    req, hashes = pre_execution_evidence(run, historical, models)
    path = run / RECORD
    require(not stat.S_IMODE(path.lstat().st_mode) & 0o222, "recovery record is writable")
    record = json.loads(controller_file(path))
    require(record["disposition"] == ABORTED and record["campaign"] == run.parent.name
            and record["request"] == req and record["evidence_sha256"] == hashes
            and isinstance(record["controller"], str) and bool(record["controller"].strip()),
            "recovery record does not match original evidence")
    archived = run / "resolved-hold.json"
    require(record["hold_sha256"] == sha(hold_bytes(run, archived if archived.exists() else hold)),
            "original hold evidence does not match recovery record")
    stamp = record["observed_at_ns"]
    require(type(stamp) is int and (run / "metrics.json").stat().st_mtime_ns < stamp <= time.time_ns()
            and record["plan_sha256"] == controls["plan_sha256"]
            and record["guarded_probe_sha256"] in [{name: pins["implementation_sha256"][name]
                                                    for name in ("integrity.py", "cml_exec_guard.py")}
                                                   for pins in (controls, *probe_pins)]
            and matching_snapshot(record["fresh_integrity"], controls, LAB_ID),
            "fresh guarded integrity does not match recovery controls")
