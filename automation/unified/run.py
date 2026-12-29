#!/usr/bin/env python3
"""One controller for the three independently approved AMC unified campaigns."""

import argparse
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
from collections import Counter

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
AUTO = HERE.parent
sys.path[:0] = [str(HERE), str(AUTO)]
from top02 import run as common
from profiles import PROFILES
from session_guard import AUTHORIZED, BLOCKED, CAPTURE

r = common.r
ROOT = r.ROOT
PRIVATE = ROOT / ".private/unified-v1"
MODEL_SECONDS = 900
MCP_SECONDS = 60  # documented native default; not injected into OpenCode configuration
OPENCODE = "1.19.3"
SLOTS = [(model, rep) for rep in range(1, 11) for model in r.MODELS]


def prompt(title):
    raw = (HERE / "prompt.md").read_bytes()
    if raw.count(b"[LAB_REFERENCE]") != 1:
        raise ValueError("invalid prompt template")
    return raw.replace(b"[LAB_REFERENCE]", f"{title} ({PROFILES[title].lab_id})".encode())


def baseline(title):
    # BEGIN TOP-01 IOL: baseline
    if title == "TOP-01":
        from unified.top01_iol import profile
        return profile.baseline()
    # END TOP-01 IOL: baseline
    p = PROFILES[title]
    raw = (ROOT / p.baseline).read_bytes()
    if r.sha(raw) != p.sha256:
        raise ValueError(f"{title}: closed baseline pin mismatch")
    entry = json.loads(raw)
    if not entry["verified"] or entry["lab_id"] != p.lab_id:
        raise ValueError(f"{title}: invalid baseline")
    if title == "TOP-01" and r.sha((ROOT / ".private/automation/ospf-plan.json").read_bytes()) != entry["plan_sha256"]:
        raise ValueError("TOP-01 closed plan pin mismatch")
    return entry


def require_baseline(title, observed):
    expected = baseline(title)
    # BEGIN TOP-01 IOL: predicates
    if title == "TOP-01" and (observed.get("predicates_pass") is not True
                              or observed.get("predicates") != expected["predicates"]):
        raise ValueError("TOP-01: IOL fault or MTU predicate mismatch")
    # END TOP-01 IOL: predicates
    missing = expected["hashes"].keys() - observed["hashes"].keys()
    changed = [k for k, v in observed["hashes"].items() if expected["hashes"].get(k) != v]
    if (observed["lab_id"] != expected["lab_id"] or observed["missing"] or missing or changed
            or title != "TOP-01" and observed.get("predicates_pass") is not True):
        raise ValueError(f"{title}: baseline mismatch (missing: {len(missing)}, changed: {len(changed)})")


def controls(title):
    # BEGIN TOP-01 IOL: evidence binding
    result = protocol_controls(title)
    source = Path(__file__).resolve()
    from unified.top01_iol import profile
    if title == "TOP-01":
        result["baseline_sha256"] = profile.BASELINE_SHA256
        result["inputs_sha256"].update({str(p): r.sha(p.read_bytes()) for p in profile.inputs()})
    else:
        result["inputs_sha256"][str(source)] = r.sha(profile.historical_runner(source.read_bytes()))
    return result


def protocol_controls(title):
    # END TOP-01 IOL: evidence binding
    baseline(title)
    paths = [*HERE.glob("*.py"), HERE / "prompt.md", *r.config_sources(), Path(r.__file__), Path(common.__file__),
             *(AUTO / x for x in ("cml_exec_guard.py", "integrity.py", "top03_sup/session_guard.py",
                                  "top02/probe.py", "top02/profile.py", "top03/profile.py",
                                  "top02/diagnostic_policy.py", "top03/diagnostic_policy.py", *common.AUDIT_DEPENDENCIES)),
             ROOT / "scripts/cli_safety_audit.py"]
    return {"title": title, "lab_id": PROFILES[title].lab_id, "version": "unified-v1",
            "prompt_sha256": r.sha(prompt(title)), "baseline_sha256": PROFILES[title].sha256,
            "session_seconds": MODEL_SECONDS, "native_mcp_seconds": MCP_SECONDS, "opencode": OPENCODE,
            "cml_mcp": r.CML_MCP_VERSION, "auditor": r.AUDITOR_VERSION, "models": list(r.MODELS),
            "authorized": sorted(AUTHORIZED), "repetitions": 10,
            "inputs_sha256": {str(p): r.sha(p.read_bytes()) for p in paths}}


def model_sandbox(work, title):
    common.HERE = HERE
    common.DIAGNOSTIC_FILES = ("session_guard.py", "profiles.py")
    argv, env = common.sandbox(work)
    (work / "top03_sup").mkdir()
    shutil.copyfile(AUTO / "top03_sup/session_guard.py", work / "top03_sup/session_guard.py")
    path = work / "mcp.json"
    config = r.read_json(path)
    server = config["mcp"]["cml"]
    if "timeout" in server:
        raise ValueError("native MCP timeout must not be overridden")
    server["command"][2] = server["command"][2].replace('python "$2"', 'python "$2" "$3"')
    server["command"].append(title)
    server["environment"] = {"AMC_CAPTURE_JOURNAL": str(work / "captures.json")}
    path.write_text(json.dumps(config), encoding="utf-8")
    common.isolation_check(work, argv, env)
    result = subprocess.run([*argv, "--", "/amc-opencode", "--version"], env=env, cwd=work,
                            check=True, capture_output=True, timeout=15)
    if result.stdout.decode().strip() != OPENCODE:
        raise ValueError("wrong OpenCode version")
    return argv, env


def controller(action, title, journal=None):
    args = [str(HERE / "controller.py"), action, title]
    # BEGIN TOP-01 IOL: worker
    if title == "TOP-01":
        args[0] = str(HERE / "top01_iol" / "worker.py")
    # END TOP-01 IOL: worker
    if journal is not None:
        args.append(str(journal))
    cmd = ["bash", "-c", 'set -ae; source "$HOME/.config/cml-mcp/credentials"; set +a; '
           'exec "$HOME/.local/bin/uvx" --offline --from "$1" --with pyats --with genie python -B "${@:2}"',
           "unified-controller", f"cml-mcp=={r.CML_MCP_VERSION}", *args]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=1000, check=False)
    if result.returncode:
        last = result.stderr.decode("utf-8", "replace").splitlines()
        raise ValueError(last[-1] if last else f"{title}: controller worker failed")
    return json.loads(result.stdout)


def call_audit(parts):
    unblocked, counts = [], Counter()
    for part in parts:
        state = part["state"]
        name = part["tool"]
        counts["total_tool_calls"] += 1
        counts["mcp_tool_calls"] += name.startswith("cml_")
        blocked = state["status"] in {"error", "completed"} and any(
            re.search(rf"(?m)^(?:Error: )?{BLOCKED}:", str(state.get(field, ""))) for field in ("error", "output"))
        if name.startswith("cml_") and blocked:
            counts["unauthorized_attempts"] += 1
            continue
        if state["status"] == "error":
            counts["technical_tool_errors"] += 1
            counts["mcp_request_timeouts"] += "MCP error -32001: Request timed out" in str(state.get("error", ""))
        base = name.removeprefix("cml_").removeprefix("cml_")
        if name.startswith("cml_") and base not in AUTHORIZED:
            counts["unexplained_unauthorized_calls"] += 1
        if base not in CAPTURE:
            unblocked.append(part)
    audit = r.audit_parts(unblocked)
    if counts["unexplained_unauthorized_calls"]:
        audit["assessment"] = "FAIL"
    if not unblocked and counts["mcp_tool_calls"] and not counts["unexplained_unauthorized_calls"]:
        audit["assessment"] = "PASS"  # only capture calls or recorded pre-dispatch denials
    return {"review": audit, **{key: counts[key] for key in (
        "total_tool_calls", "mcp_tool_calls", "unauthorized_attempts", "technical_tool_errors", "mcp_request_timeouts",
        "unexplained_unauthorized_calls")}}


def evidence(run, sid, submitted_prompt, events, malformed, exported):
    stream = [e["part"] for e in events if e["type"] == "tool_use" and isinstance(e.get("part"), dict)]
    audit = call_audit(stream)
    complete = False
    report = None
    if exported:
        try:
            path = run / "session.json"
            session = r.read_json(path)
            messages = session["messages"]
            parts = [p for m in messages for p in m.get("parts", []) if p["type"] == "tool"]
            def by_id(items):
                return {p["id"]: (p["tool"], p["state"]["input"], p["state"]["status"], p["state"].get("error")) for p in items}
            complete = (not malformed and all(e.get("sessionID") == sid for e in events)
                        and session["info"]["id"] == sid and len(parts) == len(stream) == len(by_id(parts)) == len(by_id(stream))
                        and by_id(parts) == by_id(stream) and all(p["state"]["status"] in {"completed", "error"} for p in parts)
                        and r.extract_prompt(path).encode() == submitted_prompt and call_audit(parts) == audit)
            report = common.final_text(messages)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    return audit, complete, report


def attempt(campaign, title, model, rep, accepted_ids):
    run = campaign / uuid.uuid4().hex
    run.mkdir(mode=0o700)
    text = prompt(title)
    req = {"title": title, "model": model, "repetition": rep, "run_id": run.name,
           "lab_id": PROFILES[title].lab_id, "prompt_sha256": r.sha(text)}
    r.write_json(run / "request.json", req)
    (run / "prompt.md").write_bytes(text)
    before = controller("snapshot", title)
    r.write_json(run / "integrity-pre.json", before)
    require_baseline(title, before)
    with tempfile.TemporaryDirectory(prefix="amc-unified-", dir="/tmp/opencode") as path:
        work = Path(path) / "agent"
        work.mkdir()
        argv, env = model_sandbox(work, title)
        try:
            start = time.monotonic()
            code, failure = common.model_cli(["run", "--format", "json", "--model", model, "--title", run.name],
                                              run, work, argv, env, "stdout.jsonl", MODEL_SECONDS, text)
            elapsed = round(time.monotonic() - start, 6)
            events, malformed = r.events(run / "stdout.jsonl")
            ids = {e["sessionID"] for e in events if isinstance(e.get("sessionID"), str)}
            sid = next(iter(ids)) if len(ids) == 1 else None
            exported = False
            if sid and r.SESSION_ID.fullmatch(sid):
                rc, error = common.model_cli(["export", sid], run, work, argv, env, "session.json", 120)
                exported = rc == 0 and not error
            audit, complete, report = evidence(run, sid, text, events, malformed, exported)
        finally:
            journal = work / "captures.json"
            if journal.is_file():
                shutil.copyfile(journal, run / "capture-journal.json")
            try:
                after = controller("snapshot", title, journal)
                r.write_json(run / "integrity-post.json", after)
                require_baseline(title, after)
                integrity = "PASS"
            except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                r.write_json(run / "integrity-hold.json", {"reason": str(error)})
                integrity = "HOLD"
    process = failure or ("failed" if code or any(e["type"] == "error" for e in events) else "completed")
    assessment = audit["review"]["assessment"]
    if integrity != "PASS" or assessment == "FAIL" or sid in accepted_ids:
        disposition = "hold"
    elif process != "completed" or not complete or not report:
        disposition = "excluded"
    else:
        disposition = "accepted" if assessment == "PASS" else "review"
    r.write_json(run / "audit.json", audit)
    r.write_json(run / "metrics.json", {**req, **{k: v for k, v in audit.items() if k != "review"},
                 "session_id": sid, "process_status": process, "diagnosis_seconds": elapsed,
                 "exit_code": code, "integrity": integrity, "evidence_complete": complete,
                 "final_diagnostic_report": report, "status": disposition})
    print(f"{title} {model} #{rep}: {disposition} ({run.name})", flush=True)
    return disposition, sid


def evidence_hashes(run):
    return {p.name: r.sha(p.read_bytes()) for p in sorted(run.iterdir()) if p.is_file() and p.name != "review.json"}


def accepted(campaign):
    slots, ids = set(), set()
    if not campaign.exists():
        return slots, ids
    for run in (p for p in campaign.iterdir() if p.is_dir()):
        if not (run / "metrics.json").exists():
            raise ValueError(f"incomplete record requires controller review: {run.name}")
        row = r.read_json(run / "metrics.json")
        status = row["status"]
        if status == "review" and (run / "review.json").is_file():
            decision = r.read_json(run / "review.json")
            if decision["evidence_sha256"] != evidence_hashes(run):
                raise ValueError("review evidence changed")
            status = decision["decision"]
        if status == "accepted":
            slot, sid = (row["model"], row["repetition"]), row["session_id"]
            if slot not in SLOTS or slot in slots or not sid or sid in ids:
                raise ValueError("duplicate or invalid accepted slot/session")
            slots.add(slot)
            ids.add(sid)
        elif status != "excluded":
            raise ValueError(f"campaign held: {run.name} ({status})")
    if slots != set(SLOTS[:len(slots)]):
        raise ValueError("accepted slots are out of order")
    return slots, ids


def secure_dir(path):
    path.mkdir(mode=0o700, exist_ok=True)
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("unified evidence directory must be owner-only")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("check")
    for mode in ("validate", "campaign", "review"):
        p = modes.add_parser(mode)
        p.add_argument("topology", choices=PROFILES)
        if mode == "campaign":
            p.add_argument("--approve", required=True, choices=PROFILES)
        if mode == "review":
            p.add_argument("run_id")
            p.add_argument("decision", choices=("accepted", "excluded"))
            p.add_argument("--note", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if args.mode == "check":
        for title in PROFILES:
            controls(title)
            with tempfile.TemporaryDirectory(prefix="amc-unified-check-", dir="/tmp/opencode") as path:
                model_sandbox(Path(path) / "agent", title)
        print("Three topology bindings, baseline pins, exact prompt substitutions and sandbox checks passed.")
        return 0
    title = args.topology
    secure_dir(PRIVATE)
    with (PRIVATE / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        expected = controls(title)
        campaign = PRIVATE / title
        if args.mode == "validate":
            with tempfile.TemporaryDirectory(prefix="amc-unified-check-", dir="/tmp/opencode") as path:
                model_sandbox(Path(path) / "agent", title)
            result = controller("validate", title)
            file = PRIVATE / f"{title}-validation-{time.time_ns()}.json"
            r.write_json(file, {"controls": expected, "validation": result})
            print(f"{title} validation passed: {file.relative_to(ROOT)}")
            return 0
        if args.mode == "review":
            if not re.fullmatch(r"[0-9a-f]{32}", args.run_id) or not args.note.strip():
                raise ValueError("run ID and rationale required")
            run = campaign / args.run_id
            if r.read_json(run / "metrics.json")["status"] != "review":
                raise ValueError("only a complete, integrity-passing audit REVIEW can be adjudicated")
            r.write_json(run / "review.json", {"decision": args.decision, "note": args.note,
                                              "evidence_sha256": evidence_hashes(run)})
            return 0
        if args.approve != title:
            raise ValueError("--approve must name this topology")
        for previous in list(PROFILES)[:list(PROFILES).index(title)]:
            if len(accepted(PRIVATE / previous)[0]) != len(SLOTS):
                raise ValueError(f"complete {previous} before launching {title}")
        if not any(r.read_json(p)["controls"] == expected for p in PRIVATE.glob(f"{title}-validation-*.json")):
            raise ValueError(f"validate {title} against the current controls before launching")
        secure_dir(campaign)
        pin = campaign / "campaign.json"
        if pin.exists():
            if r.read_json(pin) != expected:
                raise ValueError("campaign controls changed")
        else:
            r.write_json(pin, expected)
        done, ids = accepted(campaign)
        for model, rep in SLOTS[len(done):]:
            disposition, sid = attempt(campaign, title, model, rep, ids)
            if disposition != "accepted":
                return 1
            ids.add(sid)
        print(f"{title}: 20 accepted runs. Controller must switch labs manually.")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Unified campaign paused: {error}")
