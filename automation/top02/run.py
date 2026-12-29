#!/usr/bin/env python3
"""Small TOP-02 runner: essential integrity, read-only sandbox, and a resumable campaign."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run_experiment as r
import profile as p


PRIVATE = r.ROOT / ".private/top02"
BASELINE = PRIVATE / "fault-baseline.json"
PROMPT = HERE / "diagnostic-v3.md"
CAMPAIGNS = PRIVATE / "campaigns"
DEVELOPMENT = PRIVATE / "development"
DIAGNOSTIC_FILES = ("session_guard.py", "diagnostic_policy.py")
AUDIT_DEPENDENCIES = ("ios_output_filter.py", "ios_inspection_grammar.py", "ios_safety_policy.py")
REPETITIONS = 10


def complete(snapshot):
    from probe import expected_keys
    return (snapshot.get("lab_id") == p.LAB_ID and snapshot.get("predicates_pass") is True
            and snapshot.get("missing") == [] and set(snapshot.get("hashes", {})) == expected_keys())


def snapshot():
    cmd = ["bash", "-c", 'set -ae; source "$HOME/.config/cml-mcp/credentials"; set +a; '
           'export PYTHONDONTWRITEBYTECODE=1; exec "$HOME/.local/bin/uvx" --offline --from "$1" '
           '--with pyats --with genie python "$2"', "top02-probe", f"cml-mcp=={r.CML_MCP_VERSION}", str(HERE / "probe.py")]
    code, out, failure = r.execute(cmd, cwd=PRIVATE, env=None, timeout=450,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if code or failure:
        raise ValueError(f"snapshot did not complete ({failure or 'worker failure'})")
    return json.loads(out)


def postflight():
    try:
        return snapshot()
    except ValueError as error:
        return {"lab_id": p.LAB_ID, "hashes": {}, "missing": [], "predicates_pass": False,
                "diagnostics": [{"status": "snapshot_failed", "exception": type(error).__name__}]}


def baseline_bytes():
    raw = BASELINE.read_bytes()
    data = json.loads(raw)
    if data.get("approved") is not True or not complete(data):
        raise ValueError("an approved baseline is required")
    return data, raw


def matches(observed, baseline):
    return complete(observed) and observed["hashes"] == baseline["hashes"]


def integrity_status(observed, baseline):
    if matches(observed, baseline):
        return "PASS"
    hashes = observed.get("hashes", {})
    if hashes and all(hashes.get(k) == v for k, v in baseline["hashes"].items() if k in hashes):
        return "INCOMPLETE"
    return "FAIL"


SSH_DROPIN = Path("/etc/ssh/ssh_config.d/20-systemd-ssh-proxy.conf")


def ssh_dropin_mount(work, source=SSH_DROPIN):
    if not source.exists():
        return []
    info = source.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError("unexpected host SSH drop-in ownership or permissions")
    copy = work.parent / "ssh-system-dropin.conf"
    shutil.copyfile(source, copy)
    copy.chmod(0o400)
    return ["--ro-bind", str(copy), str(source.resolve())]


def sandbox(work):
    env = r.cli_environment(work, work)
    guard = work / "session_guard.py"
    for path in [*(HERE / name for name in DIAGNOSTIC_FILES),
                 *(HERE.parent / name for name in ("cml_exec_guard.py", *AUDIT_DEPENDENCIES)),
                 r.ROOT / "scripts/cli_safety_audit.py"]:
        shutil.copyfile(path, work / path.name)
    staged = work / "mcp.json"
    config = r.read_json(staged)
    config["mcp"]["cml"]["command"][-1] = str(guard)
    staged.write_text(json.dumps(config), encoding="utf-8")
    home = Path.home()
    binary = shutil.which("opencode")
    if not binary:
        raise ValueError("OpenCode binary not found")
    uvx = home / ".local/bin/uvx"
    uv = uvx.with_name("uv")
    credentials = home / ".config/cml-mcp/credentials"
    cache = home / ".cache/uv"
    argv = ["bwrap", "--die-with-parent", "--unshare-pid", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc",
            "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--bind", str(work), str(work), "--ro-bind", str(Path(binary).resolve()), "/amc-opencode",
            "--ro-bind", str(uvx.resolve()), str(uvx), "--ro-bind", str(uv.resolve()), str(uv),
            "--ro-bind", str(credentials), str(credentials),
            "--bind", str(cache), str(cache), "--chdir", str(work)]
    argv.extend(ssh_dropin_mount(work))
    selected = {k: v for k, v in env.items() if k.startswith(("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "OPENCODE_"))}
    selected.update(HOME=str(home), PATH="/usr/local/bin:/usr/bin:/bin", PWD=str(work),
                    XDG_CACHE_HOME=str(work / "cache"), UV_CACHE_DIR=str(cache), PYTHONDONTWRITEBYTECODE="1",
                    TERM="xterm-256color", LANG="C.UTF-8", SHELL="/bin/bash")
    return argv, selected


def isolation_check(work, argv, env):
    sentinels = [r.ROOT, r.ROOT / ".private", r.ROOT / "automation/top02/profile.py",
                 PRIVATE / "ground-truth.json", PRIVATE / "qualification.md", r.ROOT / "tests/test_top02.py",
                 Path.home() / ".local/share/opencode", Path.home() / ".config/opencode"]
    check = ('import pathlib,sys,os,json; p=[pathlib.Path(x) for x in sys.argv[1:]]; '
             'assert all(not x.exists() for x in p); assert not pathlib.Path(os.environ["XDG_DATA_HOME"]).exists(); '
             'rules=json.loads(os.environ["OPENCODE_PERMISSION"]); '
             'assert all(rules.get(k)=="deny" for k in ("read","bash","glob","grep","edit","task","webfetch","skill")); '
             'assert "CML_PASSWORD" not in os.environ')
    subprocess.run([*argv, "--", "/usr/bin/python3", "-c", check, *map(str, sentinels)],
                   env=env, cwd=work, timeout=15, check=True)
    subprocess.run([*argv, "--", "/amc-opencode", "--version"],
                   env=env, cwd=work, timeout=15, check=True)


def sandbox_execute(work, argv, env, args, *, timeout, stdout, stderr, stdin=None):
    return r.execute([*argv, "--", *args], cwd=work, env=env, timeout=timeout,
                     stdin=stdin, stdout=stdout, stderr=stderr)


def model_cli(args, run, work, argv, env, name, timeout, stdin=None):
    with (run / name).open("xb") as stdout, (run / (name + ".stderr")).open("xb") as stderr:
        code, _, failure = sandbox_execute(work, argv, env, ["/amc-opencode", "--pure", *args],
                                          timeout=timeout, stdin=stdin, stdout=stdout, stderr=stderr)
        return code, failure


def final_text(messages):
    for msg in reversed(messages):
        info = msg.get("info", {})
        if info.get("role") != "assistant" or info.get("synthetic"):
            continue
        chunks = []
        for part in msg.get("parts", []):
            if part.get("type") == "tool":
                chunks.clear()
            elif part.get("type") == "text" and not part.get("synthetic") and not part.get("ignored"):
                chunks.append(part["text"])
        text = "\n".join(chunks).strip()
        if text:
            return text
    return None


def record_run(campaign, model, repetition, prompt, baseline, timeout):
    run = campaign / uuid.uuid4().hex
    run.mkdir(mode=0o700)
    request = {"scenario": p.SCENARIO, "model": model, "repetition": repetition, "lab_id": p.LAB_ID,
               "campaign": campaign.name, "prompt_sha256": r.sha(prompt),
               "baseline_sha256": r.sha(BASELINE.read_bytes())}
    r.write_json(run / "request.json", request)
    (run / "prompt.md").write_bytes(prompt)
    before = snapshot()
    r.write_json(run / "integrity-pre.json", before)
    pre = integrity_status(before, baseline)
    if pre != "PASS":
        metrics = {**request, "run_id": run.name, "process_status": "not_started", "integrity_status": pre,
                   "tool_audit": "NOT_RUN", "validity_status": "FAIL" if pre == "FAIL" else "REVIEW",
                   "diagnosis_seconds": None, "total_tool_calls": None, "cml_mcp_tool_calls": None,
                   "tool_errors": None, "cli_commands": None, "final_report": None}
        r.write_json(run / "metrics.json", metrics)
        print(json.dumps(metrics, indent=2))
        return metrics

    metrics = {"total_tool_calls": None, "cml_mcp_tool_calls": None, "tool_errors": None,
               "cli_commands": None, "cli_command_outcomes": None, "final_report": None}
    code, failure, session_id, audit = None, "not_completed", None, {"assessment": "FAIL"}
    work_context = tempfile.TemporaryDirectory(prefix="amc-top02-", dir="/tmp/opencode")
    try:
        work = Path(work_context.name) / "agent"
        work.mkdir()
        argv, env = sandbox(work)
        isolation_check(work, argv, env)
        start = time.monotonic()
        code, failure = model_cli(["run", "--format", "json", "--model", model, "--title", run.name],
                                  run, work, argv, env, "stdout.jsonl", timeout, prompt)
        metrics["diagnosis_seconds"] = round(time.monotonic() - start, 6)
        events, malformed = r.events(run / "stdout.jsonl")
        stream = [ev["part"] for ev in events if ev["type"] == "tool_use"]
        audit = p.audit(stream, r.audit_parts)
        ids = {ev.get("sessionID") for ev in events if isinstance(ev.get("sessionID"), str)}
        if len(ids) == 1 and r.SESSION_ID.fullmatch(next(iter(ids))):
            session_id = ids.pop()
        if session_id:
            rc, err = model_cli(["export", session_id], run, work, argv, env, "session.json", 120)
            if rc == 0 and not err:
                session = r.read_json(run / "session.json")
                messages, tools = r.analyze_session(run / "session.json")
                parts = [part for msg in messages for part in msg["parts"] if part["type"] == "tool"]
                audited = p.audit(parts, r.audit_parts)
                verified = (not malformed and session["info"]["id"] == session_id
                            and r.extract_prompt(run / "session.json").encode() == prompt)
                audit = audited
                metrics.update(total_tool_calls=len(tools), cml_mcp_tool_calls=audited["cml_calls"],
                               tool_errors=sum(t["status"] == "error" for t in tools),
                               cli_commands=sum(audited["clauses"].values()),
                               cli_command_outcomes=audited["cli_command_outcomes"],
                               prompt_verified=verified, final_report=final_text(messages))
        if metrics["final_report"]:
            (run / "final-report.txt").write_text(metrics["final_report"], encoding="utf-8")
        if any(ev["type"] == "error" for ev in events):
            failure = failure or "session_error"
    finally:
        work_context.cleanup()
        after = postflight()
        r.write_json(run / "integrity-post.json", after)
        integrity = integrity_status(after, baseline)
        process = failure or ("completed" if code == 0 else "failed")
        validity = "FAIL" if "FAIL" in {audit["assessment"], integrity} else \
                   "REVIEW" if "REVIEW" in {audit["assessment"], integrity} else "PASS"
        metrics.update(request, run_id=run.name, session_id=session_id, exit_code=code,
                       process_status=process, prompt_verified=metrics.get("prompt_verified", False),
                       tool_audit=audit["assessment"], integrity_status=integrity, validity_status=validity)
        r.write_json(run / "audit.json", audit)
        r.write_json(run / "metrics.json", metrics)
    print(json.dumps(metrics, indent=2))
    return metrics


def make_baseline():
    observed = snapshot()
    if not complete(observed):
        raise ValueError("baseline snapshot is incomplete or fault predicates differ")
    DEVELOPMENT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if BASELINE.exists():
        old_raw = BASELINE.read_bytes()
        old = json.loads(old_raw)
        overlap = set(old.get("hashes", {})) & set(observed["hashes"])
        changed = {k for k in overlap if old["hashes"][k] != observed["hashes"][k]}
        if changed:
            raise ValueError(f"live state differs from the previous approved baseline: {sorted(changed)}")
        archive = DEVELOPMENT / f"fault-baseline-{r.sha(old_raw)}.json"
        if not archive.exists():
            archive.write_bytes(old_raw)
    r.write_json(BASELINE, {**observed, "approved": True, "verified": True})
    print(f"Baseline written: {BASELINE} SHA-256 {r.sha(BASELINE.read_bytes())}")


def resolve_hold(by, note):
    baseline, raw = baseline_bytes()
    live = snapshot()
    if not matches(live, baseline):
        raise ValueError("live state does not match the approved baseline; hold remains")
    DEVELOPMENT.mkdir(mode=0o700, parents=True, exist_ok=True)
    archived = []
    for name in ("pilots", "recoveries", "HOLD.json"):
        source = PRIVATE / name
        if not source.exists():
            continue
        target = DEVELOPMENT / name
        if target.exists():
            raise ValueError(f"{target} already exists; development evidence is not overwritten")
        shutil.move(str(source), str(target))
        archived.append(str(target))
    decisions = PRIVATE / "controller-decisions"
    decisions.mkdir(mode=0o700, exist_ok=True)
    path = decisions / f"hold-resolution-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{uuid.uuid4().hex[:8]}.json"
    r.write_json(path, {"controller": by, "decision": "HOLD_RESOLVED", "note": note,
                        "resolved_at_ns": time.time_ns(), "approved_baseline_sha256": r.sha(raw),
                        "live_hashes": live["hashes"], "fault_predicates_pass": live["predicates_pass"],
                        "archived_development_evidence": archived})
    print(f"Hold resolved by {by}. Decision: {path}")


def campaign_manifest(campaign, prompt, timeout):
    baseline, raw = baseline_bytes()
    controls = {"prompt_sha256": r.sha(prompt), "baseline_sha256": r.sha(raw),
                "baseline_hashes": baseline["hashes"], "models": list(r.MODELS),
                "repetitions": REPETITIONS, "timeout_seconds": timeout}
    path = campaign / "campaign.json"
    if path.exists():
        if r.read_json(path) != controls:
            raise ValueError("campaign prompt, baseline, models, repetitions, or timeout changed")
    else:
        r.write_json(path, controls)
    return controls


def campaign_state(campaign):
    done = {}
    for run in sorted(path for path in campaign.iterdir() if path.is_dir()):
        metrics_path = run / "metrics.json"
        request_path = run / "request.json"
        if not metrics_path.is_file() or not request_path.is_file():
            continue
        row, request = r.read_json(metrics_path), r.read_json(request_path)
        if row.get("integrity_status") == "FAIL" or row.get("tool_audit") == "FAIL":
            raise ValueError(f"{run.name}: integrity or modification failure; campaign stopped")
        if row.get("process_status") == "completed" and row.get("integrity_status") == "PASS":
            done[(request["model"], request["repetition"])] = run.name
    return done


def batch(name, prompt, timeout):
    campaign = CAMPAIGNS / name
    campaign.mkdir(mode=0o700, parents=True, exist_ok=True)
    baseline, _ = baseline_bytes()
    campaign_manifest(campaign, prompt, timeout)
    done = campaign_state(campaign)
    total = len(r.MODELS) * REPETITIONS
    for repetition in range(1, REPETITIONS + 1):
        for model in r.MODELS:
            if (model, repetition) in done:
                continue
            metrics = record_run(campaign, model, repetition, prompt, baseline, timeout)
            if (metrics.get("process_status") != "completed" or metrics.get("integrity_status") != "PASS"
                    or metrics.get("tool_audit") == "FAIL"):
                print(f"Campaign stopped at {model} repetition {repetition}", file=sys.stderr)
                return 1
            done[(model, repetition)] = metrics["run_id"]
            print(f"Completed {len(done)}/{total}: {model} #{repetition}", flush=True)
    print(f"Campaign complete: {len(done)}/{total} runs", flush=True)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("check-isolation")
    base = modes.add_parser("baseline")
    base.add_argument("--approve-live", action="store_true", required=True)
    resolve = modes.add_parser("resolve-hold")
    resolve.add_argument("--approve-live", action="store_true", required=True)
    resolve.add_argument("--by", required=True)
    resolve.add_argument("--note", required=True)
    run = modes.add_parser("batch")
    run.add_argument("--campaign", required=True)
    run.add_argument("--approve-batch", action="store_true", required=True)
    run.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args()
    os.umask(0o077)
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if PRIVATE.is_symlink() or PRIVATE.stat().st_mode & 0o077:
        raise ValueError("TOP-02 private directory must be an owner-only directory")
    with (PRIVATE / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.mode == "baseline":
            return make_baseline()
        if args.mode == "resolve-hold":
            if not args.by.strip() or not args.note.strip():
                raise ValueError("named controller and decision note are required")
            return resolve_hold(args.by.strip(), args.note.strip())
        if args.mode == "batch":
            if args.timeout < 1:
                raise ValueError("timeout must be positive")
            return batch(args.campaign, PROMPT.read_bytes(), args.timeout)
        with tempfile.TemporaryDirectory(prefix="amc-top02-", dir="/tmp/opencode") as temp:
            work = Path(temp) / "agent"
            work.mkdir()
            argv, env = sandbox(work)
            isolation_check(work, argv, env)
            print("TOP-02 sandbox isolation check passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, TypeError, OSError, KeyError, subprocess.SubprocessError) as error:
        print(f"TOP-02 stopped ({type(error).__name__}): {error if type(error) is ValueError else 'details suppressed'}", file=sys.stderr)
        sys.exit(2)
