"""Gate calls, not MCP discovery. Forward admitted CLI bundles unchanged."""

import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shlex
import sys

if (Path(__file__).resolve().parent.parent / "cml_exec_guard.py").is_file():
    automation_dir = Path(__file__).resolve().parent.parent
    sys.path[:0] = [str(automation_dir), str(automation_dir.parent / "scripts")]
from cml_exec_guard import CML_MCP_VERSION, disable_exec_config_init
from top03_sup.session_guard import IOS_DENY, unsafe_shell
from profiles import PROFILES

BLOCKED = "AMC_UNIFIED_UNAUTHORIZED"
CAPTURE = frozenset("""
start_packet_capture stop_packet_capture check_packet_capture_status
get_captured_packet_overview get_packet_capture_data
""".split())
SCOPED = CAPTURE | frozenset("""
get_nodes_for_cml_lab get_interfaces_for_node get_all_links_for_lab send_cli_command
download_lab_topology get_annotations_for_cml_lab
""".split())
AUTHORIZED = SCOPED | frozenset("""
get_cml_information get_cml_status get_cml_statistics get_cml_licensing_details
get_cml_node_definitions get_node_definition_detail get_cml_labs get_cml_lab_by_title
""".split())


def linux(line):
    if unsafe_shell(line):
        return False
    for index, text in enumerate(line.split("|")):
        head, *args = shlex.split(text)
        if index:
            if head == "grep" and re.fullmatch(r"(?:-[EFiwnvxo]+ )*[^\n]+", " ".join(args)):
                opts = [a for a in args if a.startswith("-")]
                if (len(args) - len(opts) == 1 and all(re.fullmatch(r"-[EFiwnvxo]+", a) for a in opts)
                        and (not re.search(r"[*?\[\]]", text) or re.search(r"(?:'[^']*'|\"[^\"]*\")\s*$", text))):
                    continue
            if head in {"head", "tail"} and (not args or len(args) == 2 and args[0] == "-n" and args[1].isdigit()):
                continue
            return False
        if head in {"ping", "ping6"}:
            counts = [a[2:] or (args[i+1] if i+1 < len(args) else "")
                      for i, a in enumerate(args) if a.startswith("-c")]
            if not counts or not all(re.fullmatch(r"[1-9]\d*", x) for x in counts) or any(
                    a.startswith("--") or re.search(r"[\s/*?\[\]]", a)
                    or a.startswith("-") and not a.startswith("-c") and ("c" in a or "f" in a)
                    for a in args):
                return False
        elif head in {"ip", "bridge", "tc", "ss", "ifconfig", "route", "arp"}:
            if any(a.startswith("--") or a == "-b" or re.search(r"[*?\[\]]", a)
                   or head == "ss" and re.match(r"^-[a-zA-Z]*D", a)
                   or "/" in a and not re.fullmatch(r"[0-9a-fA-F:.]+/\d+", a)
                   for a in args):
                return False
        elif head in {"traceroute", "traceroute6", "tracepath", "tracepath6"}:
            if any(a.startswith("--") or re.search(r"[\s/]", a) for a in args):
                return False
        elif head in {"hostname", "uptime", "uname"}:
            if args and (head == "hostname" or not all(re.fullmatch(r"-[a-zA-Z]+", a) for a in args)):
                return False
        elif head == "cat" and args and set(args) <= {"/etc/hosts", "/etc/resolv.conf"}:
            continue
        else:
            return False
    return True


def admitted(platform, raw):
    if not isinstance(raw, str) or not raw.strip() or re.search(r"[^\x20-\x7e\t\r\n]|\r(?!\n)", raw):
        return False
    try:
        for line in filter(None, (line.strip() for line in raw.splitlines())):
            if platform == "linux":
                if not linux(line):
                    return False
                continue
            if platform != "ios" or IOS_DENY.search(line) or re.search(r"[;&`<>]", line):
                return False
            cmd, *tail = line.lower().split(None, 1)
            rest = tail[0] if tail else ""
            if cmd in {"sh", "sho", "show"}:
                word = rest.split()[0] if rest.split() else ""
                if not word or any(bad.startswith(word) for bad in ("history", "logging", "archive", "tech-support", "file", "aliases")):
                    return False
                if "|" in rest:
                    filters = rest.split("|", 1)[1].split()
                    if not filters or not any(word.startswith(filters[0]) for word in
                                              ("include", "exclude", "begin", "section", "count")):
                        return False
            elif cmd not in {"ping", "traceroute", "trace"} or "|" in rest:
                return False
        return True
    except ValueError:
        return False


def capture_status(lab_id, link_id):
    from cml_mcp.tools.dependencies import get_cml_client_dep
    return get_cml_client_dep().get(f"/labs/{lab_id}/links/{link_id}/capture/status")


def lab_metadata(lab_id):
    from cml_mcp.tools.dependencies import get_cml_client_dep
    return get_cml_client_dep().get(f"/labs/{lab_id}")


def install(server, title, *, status=capture_status, metadata=lab_metadata, owned=None, journal=None):
    from fastmcp.exceptions import ToolError
    from fastmcp.server.middleware import Middleware
    from fastmcp.tools.base import ToolResult

    profile = PROFILES[title]
    owned = {} if owned is None else owned
    lock = asyncio.Lock()

    def persist():
        if journal is not None:
            pending = journal.with_suffix(".tmp")
            pending.write_text(json.dumps(owned), encoding="utf-8")
            pending.replace(journal)

    def deny(reason):
        raise ToolError(f"{BLOCKED}: {reason}")

    class Policy(Middleware):
        async def on_call_tool(self, context, call_next):
            name, args = context.message.name, context.message.arguments or {}
            if name not in AUTHORIZED:
                deny("operation is not authorized in this campaign")
            if name in SCOPED and args.get("lab_id") != profile.lab_id:
                deny("only the assigned lab is authorized")
            if name == "get_cml_lab_by_title" and args.get("title") != title:
                deny("only the assigned lab is authorized")
            if name in {"get_cml_lab_by_title", "get_cml_labs"}:
                if name == "get_cml_labs" and args.get("user") is not None:
                    return ToolResult(content=[], structured_content={"result": []})
                row = await metadata(profile.lab_id)
                if row.get("id") != profile.lab_id or row.get("lab_title") != title:
                    raise ToolError("Assigned lab lookup could not be verified")
                # Both stock schemas accept these required metadata fields; retain the full
                # title-lookup shape, but don't enumerate other labs to resolve the title.
                if name == "get_cml_labs":
                    from cml_mcp.types import SimplifiedLab
                    rows = [SimplifiedLab(**row).model_dump(mode="json", exclude_unset=True)]
                    return ToolResult(content=rows, structured_content={"result": rows})
                from cml_mcp.cml.simple_webserver.schemas.labs import Lab
                row = Lab(**row).model_dump(mode="json", exclude_unset=True)
                return ToolResult(content=row, structured_content=row)
            if name == "send_cli_command" and (args.get("console", 0) != 0 or not admitted(
                    profile.nodes.get(args.get("label")), args.get("commands"))):
                deny("CLI request is outside the diagnostic policy")
            if name not in CAPTURE or name == "check_packet_capture_status":
                return await call_next(context)
            link = args.get("link_id")
            if not isinstance(link, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", link):
                deny("capture requires a link UUID")
            async with lock:
                if name != "start_packet_capture" and link not in owned:
                    deny("no capture started in this run on this link")
                before = (await status(profile.lab_id, link))["starttime"]
                if name == "start_packet_capture":
                    if args.get("maxtime") is None and args.get("maxpackets") is None:
                        deny("a native time or packet bound is required")
                    if before is not None:
                        deny("a capture is already active on this link")
                    requested_at = datetime.now(timezone.utc)
                    result = await call_next(context)
                    if not result.is_error:
                        started = (await status(profile.lab_id, link))["starttime"]
                        if not started or datetime.fromisoformat(started.replace("Z", "+00:00")) < requested_at.replace(microsecond=0):
                            raise ToolError("Capture start could not be verified")
                        owned[link] = started
                        persist()
                    return result
                if not before or before != owned[link]:
                    deny("capture is no longer the verified active capture of this run")
                result = await call_next(context)
                if name == "stop_packet_capture" and not result.is_error:
                    owned.pop(link)
                    persist()
                elif name != "stop_packet_capture" and (await status(profile.lab_id, link))["starttime"] != before:
                    raise ToolError("Capture changed during retrieval")
                return result

    server.add_middleware(Policy())


def main():
    if version("cml-mcp") != CML_MCP_VERSION or len(sys.argv) != 2 or sys.argv[1] not in PROFILES:
        raise SystemExit("Unified MCP requires a known lab and cml-mcp 0.40.0")
    from cml_mcp.__main__ import main as stock_main
    from cml_mcp.server import server_mcp
    from cml_mcp.tools import cli

    disable_exec_config_init(cli)
    install(server_mcp, sys.argv[1], journal=Path(os.environ["AMC_CAPTURE_JOURNAL"])
            if "AMC_CAPTURE_JOURNAL" in os.environ else None)
    stock_main()


if __name__ == "__main__":
    main()
