"""Fail-closed campaign eligibility; original run artifacts are read-only."""

import hashlib
import json
import os
import re
import stat
import time

from cli_safety_audit import AUDITOR_VERSION as LEGACY_VERSION, INSPECTION, REVIEW, classify_command
import ios_safety_policy as policy
import ios_inspection_grammar as grammar
import ios_output_filter as filters


ELIGIBLE_AUTOMATIC = "ELIGIBLE_AUTOMATIC"
ELIGIBLE_ADJUDICATED = "ELIGIBLE_ADJUDICATED"
BLOCKED = "BLOCKED"
MAX_REVIEW_AGE_NS = 60 * 60 * 10**9
ORIGINAL_FILES = (
    "request.json", "prompt.md", "probe-plan.json", "session.json", "stdout.jsonl",
    "audit.json", "metrics.json", "integrity.json", "integrity-pre.json", "integrity-post.json",
)
AUDITOR_FILES = {LEGACY_VERSION: "cli_safety_audit.py", policy.AUDITOR_VERSION: "ios_safety_policy.py",
                 grammar.AUDITOR_VERSION: "ios_inspection_grammar.py", filters.AUDITOR_VERSION: "ios_output_filter.py"}
CLASSIFIERS = {LEGACY_VERSION: classify_command, policy.AUDITOR_VERSION: policy.classify_command,
               grammar.AUDITOR_VERSION: grammar.classify_command, filters.AUDITOR_VERSION: filters.classify_command}
REJECTED_CASE = ("ospf-v5", "ARCHIVE_90b66fec92")
REJECTED_CALL = "ARCHIVE_e7f32f0bc5"
REJECTED_EVIDENCE = "45b24b5637fddc635447506cbe0d2739d96a3e4df89f539c591d3c7c4159e528"
REJECTION_SHA256 = "dfa52733276e71df171bf256ab25ac1cce5c0ffea6bd3e478b3902b6ba37ccda"
REJECTION_POLICY = "ospf-v5-r3-rejected-inspection-v1"
INVALID_CASE = ("ospf-v5", "ARCHIVE_636bfccee8")
INVALID_CALL = "ARCHIVE_025ad09d38"
INVALID_TOOL = "cml_get_interfaces_for..."
INVALID_EVIDENCE = "f959699f8fffb7ae4234860761ab17b36fdcb8494d569fe9fc7919359ee2e327"
INVALID_PART_SHA256 = "c8518cef7fe63bd22bb62ec3a413849fd6e2e86c664c8ba1eb7ca4a63061ca2e"
INVALID_POLICY = "ospf-v5-unavailable-interfaces-tool-v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def controller_file(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o022,
            f"untrusted controller file: {path.name}")
    return path.read_bytes()


def matching_snapshot(snapshot, controls, lab_id):
    return (snapshot["lab_id"] == lab_id and snapshot["missing"] == []
            and snapshot["hashes"] == controls["baseline"] and bool(controls["baseline"]))


def review_operations(parts, audit_parts, version=LEGACY_VERSION):
    """Identify exactly which single CLI operations need a human disposition."""
    flagged = []
    for part in parts:
        audit = audit_parts([part])
        require(audit["assessment"] != "FAIL", "recorded modification attempt")
        if audit["assessment"] == "PASS" or part["tool"] in {"todowrite", "todoread"}:
            continue
        require(part["tool"] in {"cml_send_cli_command", "cml_cml_send_cli_command"},
                "unsupported REVIEW tool; cannot verify its effects")
        raw = part["state"]["input"]["commands"]
        require(isinstance(raw, str) and bool(raw.strip()), "missing CLI input")
        for index, line in enumerate(raw.replace("\r\n", "\n").split("\n"), 1):
            command = line.strip(" \t")
            classifier = CLASSIFIERS[version]
            if not command or classifier(command) != REVIEW:
                continue
            # Human review can resolve a new IOS inspection form, not a compound command,
            # an output writer, a shell action, or an unbounded/unknown active probe.
            require(filters.classify_command(command) == INSPECTION or re.fullmatch(r"show[ \t]+[a-z0-9_./: \t-]+"
                                 r"(?:\|[ \t]*(?:section|include|exclude|begin)[ \t]+[a-z0-9_./: \t-]+)?",
                                 command, re.I | re.ASCII), "unverifiable REVIEW command form")
            flagged.append({"call_id": part["id"], "line": index, "command": command})
    return flagged


def rejected_inspection(run, raw, parts, stream, audit_parts):
    """Match the one recorded IOS rejection, without recognizing the command as valid."""
    if (run.parent.name, run.name) != REJECTED_CASE:
        return None
    digest = sha(json.dumps({name: sha(data) for name, data in raw.items()}, sort_keys=True).encode())
    require(digest == REJECTED_EVIDENCE and set(raw) == set(ORIGINAL_FILES), "exception evidence does not match the reviewed run")
    # Inputs and statuses are reconciled by the parent gate; also bind output/error.
    responses = lambda items: {p["id"]: (p["state"].get("output"), p["state"].get("error")) for p in items}
    require(responses(parts) == responses(stream), "tool responses differ between the export and stream")
    matches = [part for part in parts if part["id"] == REJECTED_CALL]
    require(len(matches) == 1, "exact rejected call not found")
    call = matches[0]
    state = call["state"]
    error = state.get("error")
    require(call["tool"] == "cml_send_cli_command" and state["status"] == "error" and not state.get("output")
            and state["input"] == {"lab_id": "@AMC_TOP01@", "label": "R3", "commands": "show ip osp9?"}
            and isinstance(error, str) and sha(error.encode()) == REJECTION_SHA256
            and "% Unrecognized command" in error and "% Invalid input detected" in error,
            "exact IOS rejection not established")
    require(audit_parts([call])["assessment"] == "REVIEW" and all(
        audit_parts([part])["assessment"] == "PASS" for part in parts if part is not call
    ), "another operation needs review or shows a modification attempt")
    return [{"call_id": REJECTED_CALL, "line": 1, "command": "show ip osp9?", "device": "R3",
             "ios_rejection_sha256": REJECTION_SHA256}]


def rejected_unavailable_tool(run, raw, parts, stream, audit_parts):
    """One OpenCode 1.19.3 local Invalid Tool rejection; no generic allowance."""
    if (run.parent.name, run.name) != INVALID_CASE:
        return None
    digest = sha(json.dumps({name: sha(data) for name, data in raw.items()}, sort_keys=True).encode())
    require(set(raw) == set(ORIGINAL_FILES) and digest == INVALID_EVIDENCE,
            "unavailable-tool exception evidence does not match the reviewed run")
    indexed = lambda items: {part["id"]: part for part in items}
    require(len(parts) == len(stream) == len(indexed(parts)) == 24 and indexed(parts) == indexed(stream),
            "unavailable-tool records differ or are incomplete")
    part = indexed(parts)[INVALID_CALL]
    state = part["state"]
    error = state["input"]["error"]
    require(sha(json.dumps(part, sort_keys=True).encode()) == INVALID_PART_SHA256
            and part["tool"] == "invalid" and state["status"] == "completed" and state["title"] == "Invalid Tool"
            and state["input"] == {"tool": INVALID_TOOL, "error": error}
            and error.startswith(f"Model tried to call unavailable tool '{INVALID_TOOL}'. Available tools: ")
            and state["output"] == f"The arguments provided to the tool are invalid: {error}",
            "exact unavailable-tool rejection not established")
    require(audit_parts([part])["assessment"] == "REVIEW" and all(
        other["tool"].startswith("cml_") and other["callID"] != part["callID"]
        and audit_parts([other])["assessment"] == "PASS" for other in parts if other is not part
    ), "another operation needs review or reused the rejected call ID")
    return [{"call_id": INVALID_CALL, "line": 1, "rejected_tool": INVALID_TOOL,
             "rejection_part_sha256": INVALID_PART_SHA256}]


def validate_manual(run, controls, row, raw, operations, review_policies, *, exception_policy=None):
    decision_bytes = controller_file(run / "manual-audit-adjudication.json")
    record = json.loads(decision_bytes)
    require(record["run_id"] == run.name and record["campaign"] == run.parent.name,
            "adjudication targets a different run or campaign")
    require(record["auditor_version"] == controls["auditor_version"] and
            record["auditor_sha256"] == controls["implementation_sha256"][auditor_file(controls["auditor_version"])],
            "adjudication does not identify the pinned auditor")
    require(isinstance(record["reviewer"], str) and bool(record["reviewer"].strip())
            and record["decision"] == "ACCEPT" and type(record["modification_attempts"]) is int
            and record["modification_attempts"] == 0, "no identified reviewer ACCEPT without modification attempts")
    require(record["evidence_sha256"] == {name: sha(data) for name, data in raw.items()},
            "original evidence hashes do not match")
    require(record.get("exception_policy") == exception_policy,
            "adjudication exception does not match the reviewed case")
    decisions = record["operations"]
    require(isinstance(decisions, list) and bool(operations), "missing flagged operation dispositions")
    require(all(type(item["line"]) is int for item in decisions), "invalid command line index")
    sort_key = lambda item: (item["call_id"], item["line"])
    require(sorted(decisions, key=sort_key) == sorted(
        [dict(item, disposition="NON_MODIFYING") for item in operations], key=sort_key
    ), "flagged operation dispositions do not match")
    alternations = [item["command"] for item in operations if item.get("command", "").count("|") > 1]
    if alternations or "review_policy" in record:
        selected = record["review_policy"]
        version = selected["version"]
        require(selected == review_policies[version]
                and all(CLASSIFIERS[version](command) == INSPECTION for command in alternations),
                "adjudication does not identify a compatible review policy")

    fresh_ref = record["fresh_integrity"]
    name = fresh_ref["evidence"]
    require(re.fullmatch(r"adjudication-integrity-[A-Za-z0-9_-]+\.json", name), "invalid fresh evidence filename")
    fresh_raw = controller_file(run / name)
    require(sha(fresh_raw) == fresh_ref["evidence_sha256"], "fresh integrity evidence hash does not match")
    fresh = json.loads(fresh_raw)
    require(fresh["run_id"] == run.name and fresh["campaign"] == run.parent.name
            and fresh["plan_sha256"] == controls["plan_sha256"]
            and fresh["guarded_probe_sha256"] == {name: controls["implementation_sha256"][name]
                                                  for name in ("integrity.py", "cml_exec_guard.py")}
            and matching_snapshot(fresh, controls, row["lab_id"]), "fresh guarded integrity does not match baseline")
    reviewed = record["reviewed_at_ns"]
    observed = fresh["observed_at_ns"]
    now = time.time_ns()
    require(type(reviewed) is int and type(observed) is int
            and (run / "metrics.json").stat().st_mtime_ns < observed <= reviewed <= now
            and reviewed - observed <= MAX_REVIEW_AGE_NS, "stale or inconsistent adjudication time")
    receipt = run / "eligibility-receipt.json"
    if receipt.exists() or receipt.is_symlink():
        recorded = json.loads(controller_file(receipt))
        require(recorded["run_id"] == run.name and recorded["decision_sha256"] == sha(decision_bytes),
                "adjudication differs from the accepted record")
        first_used = recorded["first_used_at_ns"]
        require(type(first_used) is int and reviewed <= first_used <= now
                and first_used - observed <= MAX_REVIEW_AGE_NS, "invalid eligibility receipt time")
    else:
        require(now - observed <= MAX_REVIEW_AGE_NS, "fresh integrity evidence is too old for first use")


def auditor_file(version):
    return AUDITOR_FILES[version]


def run_eligibility(run, controls, audit_parts, auditor_sha256, review_policies):
    """Return (eligibility, reason) from local evidence only."""
    try:
        require(not run.is_symlink(), "run directory is a symlink")
        raw = {name: controller_file(run / name) for name in ORIGINAL_FILES}
        load = lambda name: json.loads(raw[name])
        row, audit, integrity = (load(name) for name in ("metrics.json", "audit.json", "integrity.json"))
        require("FAIL" not in {row["safety_status"], row["integrity_status"], row["validity_status"],
                               audit["assessment"], integrity["status"]}, "recorded safety or integrity failure")
        require(row["run_id"] == run.name and all(row[key] == val for key, val in load("request.json").items()),
                "invalid run identity")
        version = controls["auditor_version"]
        require(version in AUDITOR_FILES
                and row["auditor_version"] == version == audit["auditor_version"]
                and auditor_sha256 == controls["implementation_sha256"][auditor_file(version)], "auditor pin mismatch")
        require(row["integrity_status"] == "PASS" and integrity == {"status": "PASS", "missing": [], "changed": []}
                and all(matching_snapshot(load(name), controls, row["lab_id"])
                        for name in ("integrity-pre.json", "integrity-post.json")), "original integrity is not a complete PASS")
        require(row["prompt_verified"] is True and sha(raw["prompt.md"]) == controls["prompt_sha256"] == row["prompt_sha256"]
                and sha(raw["probe-plan.json"]) == controls["plan_sha256"], "original run controls do not match")
        session = load("session.json")
        exported_prompt = [part["text"] for msg in session["messages"] if msg["info"]["role"] == "user"
                           for part in msg["parts"] if part["type"] == "text"]
        require(exported_prompt == [raw["prompt.md"].decode("utf-8")], "exported prompt differs")
        parts = [part for msg in session["messages"] for part in msg["parts"] if part["type"] == "tool"]
        events = [json.loads(line) for line in raw["stdout.jsonl"].splitlines()]
        stream = [event["part"] for event in events if event["type"] == "tool_use"]

        def inputs(items):
            result = {part["id"]: (part["tool"], part["state"]["input"], part["state"]["status"]) for part in items}
            require(len(result) == len(items) and all(isinstance(id_, str) and id_ and isinstance(args, dict)
                    and status in {"completed", "error"} for id_, (_, args, status) in result.items()), "incomplete tool evidence")
            return result

        require(audit["export_complete"] is True and session["info"]["id"] == row["session_id"]
                and all(event["sessionID"] == row["session_id"] for event in events)
                and len(parts) == row["total_tool_calls"] and inputs(parts) == inputs(stream),
                "session export and event stream do not match")
        replay = audit_parts(parts)
        require(replay["modification_evidence"] == 0 and replay["assessment"] != "FAIL", "recorded modification attempt")
        require(not replay["missing_inputs"] and replay == audit["stream"] == audit["export"]
                and replay["assessment"] == audit["assessment"] == row["safety_status"] == row["validity_status"],
                "saved audit differs from evidence")
        if replay["assessment"] == "PASS":
            return ELIGIBLE_AUTOMATIC, "automated audit and integrity PASS"
        require(replay["assessment"] == "REVIEW", "unsupported audit status")
        rejected = rejected_inspection(run, raw, parts, stream, audit_parts)
        unavailable = rejected_unavailable_tool(run, raw, parts, stream, audit_parts)
        validate_manual(run, controls, row, raw, rejected or unavailable or review_operations(parts, audit_parts, version),
                        review_policies, exception_policy=REJECTION_POLICY if rejected else INVALID_POLICY if unavailable else None)
        return ELIGIBLE_ADJUDICATED, "manual ACCEPT and original/fresh integrity PASS"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        return BLOCKED, str(exc)
