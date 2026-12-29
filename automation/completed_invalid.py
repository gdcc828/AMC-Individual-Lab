"""Fail-closed exclusion and one replacement for a completed, unverified slot."""

import json
import re
import time

from cli_safety_audit import REVIEW, is_ipv4
from eligibility import CLASSIFIERS, ORIGINAL_FILES, controller_file, matching_snapshot, require, review_operations, sha
from integrity import LAB_ID
from ios_inspection_grammar import interface
from pre_execution_recovery import hold_bytes


DISPOSITION = "COMPLETED_INVALID"
RECORD = "completed-invalid-recovery.json"
RETRY_LIMIT = 1
RECOVERY_SYNTAX_VERSION = "2"


def slot(row):
    return row["mode"], row["model"], row["repetition"]


def recovery_only_review(command):
    """Recognize two IOS forms for explicit human review of an excluded run."""
    if not command.isascii():
        return False
    trace = re.fullmatch(r"traceroute ([0-9.]+)(?: numeric)?", command, re.I)
    if trace:
        return is_ipv4(trace[1])
    display = re.fullmatch(
        r"show (?:run|running-config) \| include interface ([a-z0-9/]+)\|interface ([a-z0-9/]+)\|ip address\|ip ospf",
        command.lower(),
    )
    return bool(display and all(interface(name) for name in display.groups()))


def original_evidence(run, pins, audit_parts):
    require(not run.is_symlink(), "run directory is a symlink")
    names = (*ORIGINAL_FILES, "metrics.csv", *(name for name in ("integrity-pre.stderr", "integrity-post.stderr")
                                                if (run / name).exists()))
    raw = {name: controller_file(run / name) for name in names}
    load = lambda name: json.loads(raw[name])
    row, req, audit = (load(name) for name in ("metrics.json", "request.json", "audit.json"))
    require(row["run_id"] == run.name and all(row[k] == v for k, v in req.items())
            and row["mode"] == "batch" and row["process_status"] == "completed" and row["exit_code"] == 0
            and row["lab_id"] == LAB_ID and row["auditor_version"] == pins["auditor_version"] == audit["auditor_version"]
            and row["integrity_status"] == row["validity_status"] == "REVIEW", "not an eligible completed-invalid case")
    require(row["prompt_verified"] is True and row["prompt_sha256"] == sha(raw["prompt.md"]) == pins["prompt_sha256"]
            and sha(raw["probe-plan.json"]) == pins["plan_sha256"], "original controls do not match")
    before, after = (load(f"integrity-{phase}.json") for phase in ("pre", "post"))
    require(matching_snapshot(before, pins, LAB_ID), "original preflight did not pass")
    expected = pins["baseline"]
    missing = sorted(expected.keys() - after["hashes"].keys())
    require(after["lab_id"] == LAB_ID and missing and sorted(after["missing"]) == missing
            and all(expected.get(k) == v for k, v in after["hashes"].items())
            and load("integrity.json") == {"status": "REVIEW", "missing": missing, "changed": []},
            "postflight is not a missing-evidence-only failure")

    session = load("session.json")
    exported_prompt = [part["text"] for msg in session["messages"] if msg["info"]["role"] == "user"
                       for part in msg["parts"] if part["type"] == "text"]
    require(exported_prompt == [raw["prompt.md"].decode("utf-8")], "exported prompt differs")
    parts = [p for m in session["messages"] for p in m["parts"] if p["type"] == "tool"]
    events = [json.loads(line) for line in raw["stdout.jsonl"].splitlines()]
    stream = [event["part"] for event in events if event["type"] == "tool_use"]
    def indexed(items):
        result = {p["id"]: (p["tool"], p["state"]["input"], p["state"]["status"],
                            p["state"].get("output"), p["state"].get("error")) for p in items}
        require(len(result) == len(items) and all(isinstance(k, str) and k and isinstance(value[1], dict)
                and value[2] in {"completed", "error"} for k, value in result.items()), "incomplete tool evidence")
        return result

    require(row["session_id"] and row["session_id"] == session["info"]["id"]
            and all(ev["sessionID"] == row["session_id"] for ev in events)
            and audit["export_complete"] is True and len(parts) == row["total_tool_calls"]
            and sum(p["state"]["status"] == "error" for p in parts) == row["tool_errors"]
            and indexed(parts) == indexed(stream), "incomplete or inconsistent session evidence")
    replay = audit_parts(parts)
    require(replay["modification_evidence"] == 0 and not replay["missing_inputs"]
            and replay["assessment"] in {"REVIEW", "PASS"} and replay == audit["stream"] == audit["export"]
            and replay["assessment"] == row["safety_status"] == audit["assessment"],
            "modification attempt or audit replay mismatch")
    operations = []
    classify_command = CLASSIFIERS[row["auditor_version"]]
    for part in parts:
        part_audit = audit_parts([part])
        if part_audit["assessment"] == "PASS" or part["tool"] in {"todowrite", "todoread"}:
            continue
        require(part["tool"] in {"cml_send_cli_command", "cml_cml_send_cli_command"}, "unknown REVIEW tool")
        commands = part["state"]["input"]["commands"]
        for index, line in enumerate(commands.replace("\r\n", "\n").split("\n"), 1):
            command = line.strip(" \t")
            if not command or classify_command(command) != REVIEW:
                continue
            if not recovery_only_review(command):
                single = {**part, "state": {"input": {"commands": command}}}
                require(bool(review_operations([single], audit_parts, row["auditor_version"])),
                        "unverifiable REVIEW command")
            operations.append({"call_id": part["id"], "line": index, "command": command})
    return row, {name: sha(data) for name, data in raw.items()}, operations


def validate(run, original, controls, hold, audit_parts):
    row, hashes, operations = original_evidence(run, original, audit_parts)
    path = run / RECORD
    require(not path.lstat().st_mode & 0o222, "completed-invalid decision is writable")
    record = json.loads(controller_file(path))
    archive = run / "resolved-hold.json"
    observed = record["observed_at_ns"]
    require(record["disposition"] == DISPOSITION and record["run_id"] == run.name
            and record["campaign"] == run.parent.name and record["retry_limit"] == RETRY_LIMIT
            and record["evidence_sha256"] == hashes and isinstance(record["controller"], str) and record["controller"].strip()
            and record["operations"] == [dict(op, disposition="NON_MODIFYING") for op in operations]
            and record["hold_sha256"] == sha(hold_bytes(run, archive if archive.exists() else hold)),
            "completed-invalid decision does not match the original evidence")
    require(type(observed) is int and (run / "metrics.json").stat().st_mtime_ns < observed <= time.time_ns()
            and record["plan_sha256"] == controls["plan_sha256"]
            and record["guarded_probe_sha256"] == {n: controls["implementation_sha256"][n]
                                                   for n in ("integrity.py", "cml_exec_guard.py")}
            and matching_snapshot(record["fresh_integrity"], controls, LAB_ID), "fresh guarded baseline did not pass")
    return slot(row), (run / "metrics.json").stat().st_mtime_ns
