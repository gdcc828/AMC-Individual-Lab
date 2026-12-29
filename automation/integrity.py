"""Controller-side CML snapshot worker. Uses the installed CML SDK, not MCP or an LLM."""

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

from cml_exec_guard import run_guarded_exec


LAB_ID = "@AMC_TOP01@"
LAB_TITLE = "TOP-01 OSPF Troubleshooting"
CONFIG = {"show running-config", "ip addr show"}
OPERATIONAL = {
    "show ip interface brief", "show ip route", "show ip ospf neighbor",
    "show ip ospf interface brief", "show ip protocols", "show interfaces status",
    "show vlan brief", "show spanning-tree", "ip route show", "ip link show",
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def validate_plan(plan):
    if plan["lab_id"] != LAB_ID or not plan["nodes"]:
        raise ValueError("wrong lab or empty node plan")
    protocol_checks = set()
    keys = {"configuration:topology", "operational:cml-states"}
    for node, checks in plan["nodes"].items():
        config = False
        operational = False
        commands = {check["command"] for check in checks}
        for check in checks:
            command = check["command"]
            if command in CONFIG:
                config = True
                if check.get("ignore_lines"):
                    raise ValueError("configuration exclusions are not supported")
                kind = "configuration"
            elif command in OPERATIONAL:
                operational = True
                protocol_checks.add(command)
                kind = "operational"
            else:
                raise ValueError("unsupported probe command")
            key = f"{kind}:{node}:{command}"
            expect_empty = check.get("expect_empty", False)
            if expect_empty and (command != "show ip ospf neighbor" or check.get("require")
                                 or check.get("ignore_lines") or "show ip ospf interface brief" not in commands):
                raise ValueError("empty OSPF neighbor output needs per-node OSPF interface corroboration")
            if key in keys or (not expect_empty and not check.get("require")):
                raise ValueError("duplicate check or missing expected-output pattern")
            keys.add(key)
            for pattern in ([] if expect_empty else [check["require"], *check.get("ignore_lines", [])]):
                re.compile(pattern)
                if re.search(pattern, ""):
                    raise ValueError("probe patterns must not match empty text")
        if not (config and operational):
            raise ValueError("each planned node needs configuration and operational checks")
    if not {"show ip ospf neighbor", "show ip route", "show ip interface brief"} <= protocol_checks:
        raise ValueError("OSPF plan requires neighbor, route and interface checks")
    return keys


def normalized_output(check, output, *, iosv=False):
    if not isinstance(output, str) or re.search(
        r"--More--|%\s*(?:Invalid|Incomplete|Ambiguous|Unrecognized)|(?:not found|Permission denied)\s*$",
        output, re.I | re.M,
    ):
        raise ValueError("incomplete or rejected probe output")
    if check.get("expect_empty"):
        if output.strip():
            raise ValueError("expected an empty OSPF neighbor table")
        return "<empty OSPF neighbor table>"
    lines = [line.rstrip() for line in output.splitlines() if line.strip()]
    if check["command"] == "show running-config":
        if not lines or lines[-1] != "end":
            raise ValueError("running-config is missing its end marker")
        headers = r"Building configuration\.\.\.|Current configuration : \d+ bytes|! (?:Last configuration change|NVRAM config last updated).*"
        lines = [line for line in lines if not re.fullmatch(headers, line)]
        # IOSv's display metadata can leave a second bare separator. Keep the
        # original single separator before `version`. IOSvL2 uses its own formatting.
        if iosv and lines[:2] == ["!", "!"] and len(lines) > 2 and lines[2].startswith("version "):
            lines.pop(0)
    elif check["command"] == "show ip ospf neighbor":
        # Keep neighbor ID, priority, state, address and interface, but not the countdown.
        lines = [re.sub(r"^(\s*[\d.]+\s+\d+\s+\S+\s+)\d+:\d\d:\d\d(?=\s)", r"\1<timer>", line)
                 for line in lines]
    elif check["command"] == "show ip route":
        # Keep next hops, distances, metrics and interfaces, but not learned-route age.
        lines = [re.sub(r"(\bvia\s+[\d.]+,\s*)(?:\d+:\d\d:\d\d|(?:\d+[ywdhms])+)(?=,|$)",
                        r"\1<age>", line) for line in lines]
    normalized = "\n".join(line for line in lines if not any(
        re.fullmatch(pattern, line) for pattern in check.get("ignore_lines", [])
    ))
    if not normalized or not re.search(check["require"], normalized, re.M):
        raise ValueError("probe output is missing a required observation")
    return normalized


def wait_for_nodes(lab, expected, timeout, interval):
    """Poll only CML state. Configuration and operational probes still run separately."""
    deadline = time.monotonic() + timeout
    while True:
        lab.sync_states()
        nodes = lab.nodes() if callable(lab.nodes) else lab.nodes
        ready = {node.label for node in nodes if node.state == "BOOTED"}
        if expected <= ready:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"node readiness timeout ({len(expected & ready)}/{len(expected)} BOOTED)")
        time.sleep(min(interval, remaining))


def read_probe(pyats, node, command, diagnose):
    def read():
        return run_guarded_exec(pyats.run_command, node, command,
                                init_exec_commands=["terminal length 0"] if command.startswith("show ") else [])
    try:
        return read()
    except Exception as exc:
        if type(exc).__name__ not in {"ConnectionError", "ConnectError", "ConnectTimeout"}:
            raise
        if diagnose:
            diagnose("node_cli_retry", exc)
        pyats.cleanup(node)
        time.sleep(1)
        return read()


def collect(plan, lab, pyats, decode_topology, diagnose=None):
    """Take a fresh observation; never return raw configuration or credentials."""
    validate_plan(plan)
    if lab.id != LAB_ID or lab.title != LAB_TITLE:
        raise ValueError("unexpected lab identity")
    topology = decode_topology(lab.download())
    if not topology["nodes"] or not topology["links"]:
        raise ValueError("empty topology export")
    for group in ("nodes", "links"):
        topology[group].sort(key=lambda item: item["id"])
    for node in topology["nodes"]:
        node["interfaces"].sort(key=lambda item: item["id"])
    lab.sync_states()
    # SDK releases expose the collections either as methods or as properties.
    cml_nodes = lab.nodes() if callable(lab.nodes) else lab.nodes
    cml_links = lab.links() if callable(lab.links) else lab.links
    nodes = {node.label: node.state for node in cml_nodes}
    iosv_nodes = {node.label for node in cml_nodes if node.node_definition == "iosv"}
    links = {link.id: link.state for link in cml_links}
    if (not links or not all(links.values()) or not set(plan["nodes"]) <= nodes.keys()
            or any(nodes[node] != "BOOTED" for node in plan["nodes"])):
        raise ValueError("lab inventory or states unavailable")
    conditions = {link.id: link.get_condition() for link in cml_links}
    if any(not isinstance(value, dict) or not isinstance(value.get("enabled"), bool)
           for value in conditions.values()):
        raise ValueError("link conditioning unavailable")
    hashes = {
        "configuration:topology": digest({"nodes": topology["nodes"], "links": topology["links"],
                                          "link_conditions": conditions}),
        "operational:cml-states": digest({"nodes": nodes, "links": links}),
    }
    missing = []
    for node, checks in plan["nodes"].items():
        for check in checks:
            command = check["command"]
            kind = "configuration" if command in CONFIG else "operational"
            key = f"{kind}:{node}:{command}"
            try:
                output = read_probe(pyats, node, command, diagnose)
                hashes[key] = digest(normalized_output(check, output, iosv=node in iosv_nodes))
            except Exception as exc:
                # Third-party exception messages can contain credentials or device output.
                missing.append(key)
                if diagnose:
                    diagnose("node_cli", exc)
    return {"lab_id": LAB_ID, "hashes": hashes, "missing": missing}


def live_snapshot(plan, wait_timeout=0, poll_interval=5, diagnose=None):
    import yaml
    from virl2_client import ClientLibrary
    from virl2_client.models.cl_pyats import ClPyats

    validate_plan(plan)
    host, user, password = (os.environ[name] for name in ("CML_URL", "CML_USERNAME", "CML_PASSWORD"))
    verify = os.getenv("CML_VERIFY_SSL", "true").lower() in {"true", "1", "yes"}
    stage = "cml_connect"
    try:
        client = ClientLibrary(host, user, password, ssl_verify=verify)
        lab = client.join_existing_lab(LAB_ID)
        if wait_timeout:
            stage = "node_readiness"
            if lab.id != LAB_ID or lab.title != LAB_TITLE:
                raise ValueError("unexpected lab identity")
            wait_for_nodes(lab, set(plan["nodes"]), wait_timeout, poll_interval)
        stage = "testbed"
        pyats = ClPyats(lab)
        try:
            pyats.sync_testbed(user, password)
            for device in pyats._testbed.devices.values():
                if device.name != "terminal_server":
                    device.credentials.default.username = os.environ["PYATS_USERNAME"]
                    device.credentials.default.password = os.environ["PYATS_PASSWORD"]
                    device.credentials.enable.password = os.getenv("PYATS_AUTH_PASS") or device.credentials.default.password
            stage = "integrity_collect"
            return collect(plan, lab, pyats, yaml.safe_load, diagnose=diagnose)
        finally:
            pyats.cleanup()
    except Exception as exc:
        if diagnose:
            diagnose(stage, exc)
        raise


def exception_detail(stage, exc):
    """Keep exception types and vetted details; never include free-form SDK messages."""
    message = str(exc)
    safe = {"unexpected lab identity", "empty topology export", "lab inventory or states unavailable",
            "link conditioning unavailable", "incomplete or rejected probe output",
            "running-config is missing its end marker", "expected an empty OSPF neighbor table",
            "probe output is missing a required observation"}
    detail = message if message in safe or re.fullmatch(r"node readiness timeout \([0-9]+/[0-9]+ BOOTED\)", message) else "details redacted"
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    http = f" HTTP={code}" if type(code) is int and 100 <= code <= 599 else ""
    return f"AMC_PROBE stage={stage} exception={type(exc).__name__}{http}: {detail}"


if __name__ == "__main__":
    # Never emit third-party console output, authentication data, or raw tracebacks.
    with os.fdopen(os.dup(1), "w") as protocol, os.fdopen(os.dup(2), "w") as diagnostics, open(os.devnull, "w") as quiet:
        os.dup2(quiet.fileno(), 1)
        os.dup2(quiet.fileno(), 2)
        def diagnose(stage, error):
            print(exception_detail(stage, error), file=diagnostics, flush=True)
        try:
            plan = json.loads(Path(sys.argv[1]).read_bytes())
            wait = int(sys.argv[2]) if len(sys.argv) > 2 else 0
            json.dump(live_snapshot(plan, wait_timeout=wait, diagnose=diagnose), protocol)
        except Exception as exc:
            diagnose("worker_exit", exc)
            sys.exit(1)
