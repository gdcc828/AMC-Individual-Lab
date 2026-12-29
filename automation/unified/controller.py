"""Controller-only live checks. This module is never mounted in the model sandbox."""

import asyncio
from importlib import import_module
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
AUTO = HERE.parent
ROOT = AUTO.parent
sys.path[:0] = [str(AUTO), str(ROOT / "scripts")]
from unified.profiles import PROFILES


async def inventory(client, title):
    profile = PROFILES[title]
    states = {name: await client.get(f"/labs/{p.lab_id}") for name, p in PROFILES.items()}
    if any(m["lab_title"] != name for name, m in states.items()):
        raise ValueError("lab UUID or neutral title mismatch")
    if states[title]["state"] != "STARTED" or any(m["state"] not in {"STOPPED", "DEFINED_ON_CORE"}
                                                    for n, m in states.items() if n != title):
        raise ValueError(f"Only {title} must be running; lab states are controller-operated")
    p = f"/labs/{profile.lab_id}"
    nodes = await client.get(p + "/nodes", params={"data": True, "exclude_configurations": True})
    types = {"alpine": "linux", "iosv": "ios", "iosvl2": "ios", "iol-xe": "ios", "ioll2-xe": "ios"}
    if {n["label"]: types.get(n["node_definition"]) for n in nodes} != profile.nodes:
        raise ValueError("device admission profile does not match live inventory")
    links = await client.get(p + "/links", params={"data": True})
    return [link["id"] for link in links]


async def captures(client, title, links, journal=None):
    """Never stop a capture unless this run recorded the same active start marker."""
    owned = json.loads(journal.read_text()) if journal is not None and journal.is_file() else {}
    for link in links:
        path = f"/labs/{PROFILES[title].lab_id}/links/{link}/capture"
        active = (await client.get(path + "/status"))["starttime"]
        if active is not None and owned.get(link) == active:
            await client.put(path + "/stop")
            active = (await client.get(path + "/status"))["starttime"]
        if active is not None:
            raise ValueError("unowned or uncleared capture; controller inspection required")


async def snapshot(title):
    if title == "TOP-01":
        import integrity
        integrity.LAB_TITLE = title  # isolated controller process only
        plan = json.loads((ROOT / ".private/automation/ospf-plan.json").read_bytes())
        return await asyncio.to_thread(integrity.live_snapshot, plan)
    folder = "top" + title[-2:]
    sys.path.insert(0, str(AUTO / folder))
    profile = import_module(folder + ".profile")
    profile.TITLE = title
    sys.modules["profile"] = profile  # the historical worker imports its profile by this name
    return await import_module("top02.probe").capture()


async def validate_native(title, links):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[str(HERE / "session_guard.py"), title], env=dict(os.environ))
    profile = PROFILES[title]
    link_args = {"lab_id": profile.lab_id, "link_id": links[0]}
    with open(os.devnull, "w") as quiet:
        async with stdio_client(params, errlog=quiet) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            assert len((await session.list_tools()).tools) == 52

            async def call(name, args):
                async with asyncio.timeout(60):
                    result = await session.call_tool(name, args)
                if result.isError:
                    raise ValueError(f"native validation failed: {name}")
                return result

            await call("get_cml_labs", {})
            await call("get_cml_lab_by_title", {"title": title})
            await call("download_lab_topology", {"lab_id": profile.lab_id})
            await call("get_annotations_for_cml_lab", {"lab_id": profile.lab_id})
            live = {}
            for label, platform in profile.nodes.items():
                raw = "ip addr show\nip route show" if platform == "linux" else "show clock\nshow ip interface brief"
                result = await call("send_cli_command", {"lab_id": profile.lab_id, "label": label, "commands": raw})
                text = "\n".join(part.text for part in result.content if part.type == "text")
                if any(f"Command: {line}" not in text for line in raw.splitlines()):
                    raise ValueError(f"native multiline output incomplete: {label}")
                live[label] = platform

            await call("start_packet_capture", {**link_args, "maxtime": 90})
            try:
                status = await call("check_packet_capture_status", link_args)
                if not status.structuredContent or not status.structuredContent.get("starttime"):
                    raise ValueError("native capture status did not report an active capture")
                # Routed lab links normally carry control traffic. Keep collection bounded even
                # if the first link has no such traffic; validate the native API, not packet parsing.
                for _ in range(8):
                    overview = await call("get_captured_packet_overview", link_args)
                    if overview.structuredContent and overview.structuredContent.get("result") or any(
                            part.type == "text" and part.text not in {"[]", ""} for part in overview.content):
                        break
                    await asyncio.sleep(2)
                else:
                    raise ValueError("validation link had no captured packets")
                import base64
                binary = await call("get_packet_capture_data", link_args)
                data = binary.structuredContent.get("result") if binary.structuredContent else binary.content[0].text
                if len(base64.b64decode(data, validate=True)) <= 24:
                    raise ValueError("validation PCAP has no packet records")
            finally:
                await call("stop_packet_capture", link_args)
            status = await call("check_packet_capture_status", link_args)
            if status.structuredContent and status.structuredContent.get("starttime"):
                raise ValueError("validation capture is still active after stop")
            blocked = await session.call_tool("get_packet_capture_data", link_args)
            if not blocked.isError or not any("AMC_UNIFIED_UNAUTHORIZED" in part.text for part in blocked.content if part.type == "text"):
                raise ValueError("stopped validation capture remains accessible to a model")
        async with stdio_client(params, errlog=quiet) as (read, write), ClientSession(read, write) as fresh:
            await fresh.initialize()
            for name in ("get_captured_packet_overview", "get_packet_capture_data", "stop_packet_capture"):
                result = await fresh.call_tool(name, link_args)
                if not result.isError or not any("AMC_UNIFIED_UNAUTHORIZED" in part.text for part in result.content if part.type == "text"):
                    raise ValueError("new process could access the validation capture")
    return live


async def main(action, title, journal=None):
    from cml_mcp.tools.dependencies import get_cml_client_dep, cleanup_global_client

    client = get_cml_client_dep()
    try:
        links = await inventory(client, title)
        await captures(client, title, links, journal)
        if action == "validate":
            before = await snapshot(title)
            from unified.run import require_baseline
            require_baseline(title, before)
            live = await validate_native(title, links)
            await captures(client, title, links)
            after = await snapshot(title)
            require_baseline(title, after)
            return {"before": before, "after": after, "multiline": live, "pcap": "PASS"}
        return await snapshot(title)
    finally:
        await cleanup_global_client()


if __name__ == "__main__":
    try:
        action, title, *args = sys.argv[1:]
        print(json.dumps(asyncio.run(main(action, title, Path(args[0]) if args else None))))
    except Exception as error:
        # Do not echo API exceptions, configuration, device output, or credentials.
        print(f"{type(error).__name__}: {error}" if type(error) is ValueError else type(error).__name__, file=sys.stderr)
        sys.exit(1)
