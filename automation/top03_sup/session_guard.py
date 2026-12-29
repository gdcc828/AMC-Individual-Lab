"""Supplementary MCP boundary; permitted CLI input goes to native exec unchanged."""

import re
import shlex
from importlib.metadata import version

from cml_exec_guard import CML_MCP_VERSION, disable_exec_config_init
from ios_output_filter import classify_command


LAB_ID = "@AMC_TOP03@"
LAB_NAME = "TOP-03"
LAB_TOOLS = frozenset("""
get_nodes_for_cml_lab get_all_links_for_lab get_interfaces_for_node
check_packet_capture_status send_cli_command
""".split())
TOOLS = LAB_TOOLS | frozenset("""
get_cml_lab_by_title get_cml_labs get_cml_node_definitions get_node_definition_detail
get_cml_information get_cml_status get_cml_statistics get_cml_licensing_details
""".split())
BLOCKED = "TOP-03-SUP blocked CLI request"

# Deny mutation and execution indirection, not commands the historical auditor
# merely fails to recognize. Inspect copies of the lines; never execute them separately.
IOS_DENY = re.compile(r"^(?:do|alias|conf\w*|cle(?:a(?:r)?)?|rel(?:o(?:a(?:d)?)?)?|"
                     r"deb\w*|wri\w*|wr|cop\w*|del\w*|era\w*|format|install|"
                     r"request|archive|monitor|test|event|tcl\w*|guestshell|app-hosting|"
                     r"shell|more|enable|disable|exit|logout|terminal|file|set|hw-module)\b|"
                     r"^sh(?:o(?:w)?)?\s+(?:history|logging|archive|tech-support)\b|"
                     r"\|\s*(?:red(?:i(?:r(?:e(?:c(?:t)?)?)?)?)?|app(?:e(?:n(?:d)?)?)?|tee)\b", re.I)
SHELL_DENY = frozenset("""
ash bash sh dash zsh ksh busybox env command builtin eval exec source . sudo su doas chroot
runuser setpriv ionice chpst start-stop-daemon screen tmux
python python3 perl ruby node lua awk gawk sed xargs find make timeout nohup setsid nice time
touch rm mv cp install ln truncate dd tee mkdir rmdir mkfifo mknod chmod chown chgrp setfacl
mount umount sysctl iptables ip6tables nft ebtables modprobe insmod rmmod depmod
brctl vconfig ipset ethtool mii-tool
reboot poweroff halt shutdown kill killall pkill service rc-service rc-update
vi vim nano ed less more script patch git apk tar unzip gzip gunzip
history dmesg logread logger clear reset stty passwd adduser addgroup deluser delgroup
ssh scp sftp telnet ftp nc netcat socat curl wget tftp tcpdump
""".split())
NET_MUTATIONS = frozenset("add append change replace delete del flush set save restore exec".split())
# iproute-family utilities also accept abbreviated subcommands. `sh`/`s`
# commonly mean show, but an ambiguous `s` can also select set on some objects.
NET_MUTATIONS |= {verb[:n] for verb in NET_MUTATIONS for n in range(1, len(verb))} - {"sh"}


def unsafe_shell(line):
    # Shell control operators/substitution can introduce commands other than
    # those inspected here. A simple read-only pipeline is still possible.
    if re.search(r"[;&`$<>\\()]|\|\|", line):
        return True
    lexer = shlex.shlex(line, posix=True, punctuation_chars="|")
    lexer.whitespace_split = True
    lexer.commenters = ""
    group = list(lexer)
    while group:
        end = group.index("|") if "|" in group else len(group)
        if not end or end == len(group) - 1:
            return True
        head, *args = group[:end]
        if (head in SHELL_DENY or not re.fullmatch(r"[a-zA-Z0-9_.+-]+", head)
                or (head in {"ip", "bridge", "tc", "ss"} and NET_MUTATIONS.intersection(args))
                or (head in {"ip", "bridge", "tc"} and
                    any(re.match(r"^--?ba?(?:t(?:c(?:h)?)?)?(?:=|$)", a) for a in args))
                or (head == "ifconfig" and (any(not re.fullmatch(r"[-\w.:]+", a) for a in args)
                                            or sum(not a.startswith("-") for a in args) > 1
                                            or {"up", "down", "promisc", "allmulti"}.intersection(args)))
                or (head in {"route", "arp"} and any(a in NET_MUTATIONS | {"-s", "-d", "-f"} for a in args))
                or (head == "ss" and any(a == "--kill" or re.match(r"^-[^-]*K", a) for a in args))
                or any(a.startswith(("/var/log", "/run/log", "/proc/", "/sys/")) for a in args)):
            return True
        group = group[end + 1:]
    return False


def safe_bundle(label, raw):
    if not isinstance(label, str) or not isinstance(raw, str) or not raw.strip():
        return False
    if re.search(r"[^\x20-\x7e\t\r\n]|\r(?!\n)", raw):
        return False
    try:
        return all(classify_command(line) != "POTENTIAL_MODIFICATION"
                   and not (unsafe_shell(line) if label.strip().upper() in {"HOST-HQ", "HOST-BR"} else
                            IOS_DENY.search(line) or re.search(r"[;&`<>]", line))
                   for line in (line.strip() for line in raw.splitlines()) if line)
    except ValueError:
        return False


def install(server):
    from fastmcp.exceptions import ToolError
    from fastmcp.server.middleware import Middleware

    # Replace only the two discovery handlers; the alias is a lookup, not a
    # change to the lab. A projected response gets its own correct MCP schema.
    lab = {"id": LAB_ID, "lab_title": LAB_NAME}

    @server.tool(annotations={"readOnlyHint": True})
    def get_cml_lab_by_title(title: str) -> dict[str, str]:
        """Look up the designated lab by its exact title."""
        if title != LAB_NAME:
            raise ToolError("No such lab in the supplementary session")
        return lab

    @server.tool(annotations={"readOnlyHint": True})
    def get_cml_labs(user: str | None = None) -> list[dict[str, str]]:
        """List labs available to this session. Only the designated lab is visible."""
        return [lab] if user is None else []

    class Supplement(Middleware):
        async def on_list_tools(self, context, call_next):
            return [tool for tool in await call_next(context) if tool.name in TOOLS]

        async def on_call_tool(self, context, call_next):
            name, args = context.message.name, context.message.arguments or {}
            if name not in TOOLS or (name in LAB_TOOLS and args.get("lab_id") != LAB_ID):
                raise ToolError("Only supplementary read-only tools for TOP-03 are available")
            if name == "send_cli_command" and not safe_bundle(args.get("label"), args.get("commands")):
                raise ToolError(BLOCKED)
            return await call_next(context)

    server.add_middleware(Supplement())


def main():
    if version("cml-mcp") != CML_MCP_VERSION:
        raise SystemExit("Unsupported supplementary CML MCP version")
    from cml_mcp.__main__ import main as mcp_main
    from cml_mcp.server import server_mcp
    from cml_mcp.tools import cli

    disable_exec_config_init(cli)
    install(server_mcp)
    mcp_main()


if __name__ == "__main__":
    main()
