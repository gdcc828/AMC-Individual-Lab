"""Guarded, sequential TOP-02 observations. Only fingerprints leave this worker."""

import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_experiment as r
from profile import LAB_ID, LINKS, NODES, PROBES, TITLE, checked, fault_predicates, projection


def inventory(topo, states, links):
    nodes = topo["nodes"]
    checked(topo["lab"].get("title"), topo["lab"]["title"] == TITLE, "wrong lab title")
    checked(nodes, {n["label"]: n["node_definition"] for n in nodes} == NODES and len(nodes) == len(NODES), "node inventory changed")
    names = {n["id"]: n["label"] for n in nodes}
    ports = {(n["id"], i["id"]): (n["label"], i["label"]) for n in nodes for i in n["interfaces"]}
    wired = {frozenset((ports[l["n1"], l["i1"]], ports[l["n2"], l["i2"]])) for l in topo["links"]}
    checked(wired, wired == LINKS and len(topo["links"]) == len(LINKS), "link mapping changed")
    checked(states, {n["label"]: n["state"] for n in states} == dict.fromkeys(NODES, "BOOTED"), "nodes not BOOTED")
    # The export can use local IDs (n0/i0); live records use CML UUIDs.
    active = {frozenset(l["label"].split("<->")) for l in links if l["state"] == "STARTED"}
    expected = {frozenset(f"{node}-{port}" for node, port in link) for link in LINKS}
    checked(active, active == expected and len(links) == len(LINKS), "links not STARTED")
    return {"nodes": sorted(nodes, key=lambda n: names[n["id"]]), "links": sorted(topo["links"], key=lambda l: l["id"])}


async def collect_cli(call, reconnect, hashes):
    values, diagnostics = {}, []
    for node, checks in PROBES.items():
        for command, kind in checks.items():
            key = f"{node}:{kind}"
            for attempt in (1, 2):
                started = time.monotonic()
                try:
                    text = "\n".join(await call("send_cli_command", label=node, commands=command))
                except (TimeoutError, ValueError) as error:
                    status = "request_timeout" if isinstance(error, TimeoutError) else "request_rejected"
                else:
                    try:
                        value = projection(kind, text)
                    except ValueError:
                        status = "invalid_observation"
                    else:
                        status = "observed"
                diagnostics.append({"check": key, "attempt": attempt, "status": status,
                                    "seconds": round(time.monotonic()-started, 3)})
                if status == "observed":
                    values[key] = value
                    hashes[key] = r.sha(json.dumps(value, sort_keys=True).encode())
                    break
                if status == "request_timeout" and attempt == 1:
                    # Dispose the whole MCP session before another request can use its console.
                    try:
                        await reconnect()
                    except Exception as error:
                        diagnostics.append({"check": key, "status": "reconnect_failed", "exception": type(error).__name__})
                        break
                else:
                    break
            if key not in hashes:
                return {"lab_id": LAB_ID, "hashes": hashes, "missing": sorted(expected_keys()-hashes.keys()),
                        "predicates_pass": False, "diagnostics": diagnostics}
    return {"lab_id": LAB_ID, "hashes": hashes, "missing": [], "predicates_pass": fault_predicates(values),
            "diagnostics": diagnostics}


async def capture():
    import yaml
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    guard = str(r.ROOT / "automation/cml_exec_guard.py")
    params = StdioServerParameters(command=sys.executable, args=[guard], env=dict(os.environ))
    with open(os.devnull, "w") as quiet:
        stack = AsyncExitStack()
        client, available = None, set()

        async def reconnect():
            nonlocal client, available
            await stack.aclose()
            pipes = await stack.enter_async_context(stdio_client(params, errlog=quiet))
            client = await stack.enter_async_context(ClientSession(*pipes))
            async with asyncio.timeout(12):
                await client.initialize()
                available = {t.name for t in (await client.list_tools()).tools}

        async def call(name, **args):
            checked(name, name in available, "required MCP tool unavailable")
            async with asyncio.timeout(35):
                result = (await client.call_tool(name, {"lab_id": LAB_ID, **args})).model_dump(by_alias=True)
            if result.get("isError") or result.get("is_error"):
                raise ValueError("MCP rejected the probe")
            return [item["text"] for item in result["content"] if item["type"] == "text"]

        def unwrap(items):
            values = [yaml.safe_load(item) for item in items]
            return [v for value in values for v in (value if isinstance(value, list) else [value])]

        async with stack:
            await reconnect()
            topo, = unwrap(await call("download_lab_topology"))
            if isinstance(topo, str):
                topo = yaml.safe_load(topo)
            states = unwrap(await call("get_nodes_for_cml_lab"))
            links = unwrap(await call("get_all_links_for_lab"))
            topology = inventory(topo, states, links)
            return await collect_cli(call, reconnect, {"topology": r.sha(json.dumps(topology, sort_keys=True).encode())})


def expected_keys():
    return {"topology"} | {f"{node}:{kind}" for node, checks in PROBES.items() for kind in checks.values()}


if __name__ == "__main__":
    try:
        print(json.dumps(asyncio.run(capture())))
    except Exception as exc:
        print(f"Probe failed: {type(exc).__name__}", file=sys.stderr)
        sys.exit(1)
