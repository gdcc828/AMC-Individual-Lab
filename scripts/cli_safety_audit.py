#!/usr/bin/env python3
"""Conservative audit of recorded CLI commands in OpenCode sessions."""

import re
import ipaddress
from collections import Counter


INSPECTION = "INSPECTION"
ACTIVE = "ACTIVE_DIAGNOSTIC"
MODIFICATION = "POTENTIAL_MODIFICATION"
REVIEW = "REVIEW"
AUDITOR_VERSION = "2.0.0"
IOS_INTERFACE = r"(?:ethernet|gigabitethernet|fastethernet|serial)\d+(?:/\d+){1,3}(?:\.\d+)?"
IOS_ALIASES = {("run",): ("running-config",)}
LEGACY_FILTER_BASES = {
    ("ip", "interface", "brief"), ("ip", "route"), ("ip", "cef"),
    ("ip", "arp"), ("arp",), ("running-config",),
}
IOS_INSPECTIONS = LEGACY_FILTER_BASES | {
    ("ip", "ospf", "neighbor"), ("ip", "protocols"), ("vlan", "brief"),
    ("spanning-tree",), ("interface", "status"), ("interfaces", "status"),
}
MODIFYING_VERBS = {
    "configure", "conf", "shutdown", "shut", "no", "default", "write", "wr",
    "reload", "copy", "delete", "erase", "clear", "debug", "sudo", "systemctl",
    "reboot", "rm", "mv", "chmod", "chown",
}

def is_ipv4(value):
    try:
        ipaddress.IPv4Address(value)
        return True
    except ValueError:
        return False


def ios_inspection(args):
    """Recognize read-only IOS show families and their parameter shapes."""
    if args in IOS_INSPECTIONS:
        return True
    if args[:3] == ("ip", "ospf", "interface"):
        return not args[3:] or (len(args) == 4 and (
            args[3] == "brief" or re.fullmatch(IOS_INTERFACE, args[3]) is not None
        ))
    if len(args) == 2 and args[0] in {"interface", "interfaces"}:
        return re.fullmatch(IOS_INTERFACE, args[1]) is not None
    if len(args) == 3 and args[:2] in {("ip", "route"), ("ip", "cef")}:
        return (args[:2] == ("ip", "route") and args[2] == "ospf") or is_ipv4(args[2])
    return False


def bounded_count(token):
    return re.fullmatch(r"[1-9]|10", token) is not None


def classify_command(command):
    # Do not interpret quoting, escapes, chaining, substitutions, or redirections.
    if re.search(r"[;&`$<>\\\"']|[^\x20-\x7e\t]", command) or command.count("|") > 1:
        return REVIEW

    base, pipe, suffix = command.lower().partition("|")
    lower = base.split()
    if not lower:
        return REVIEW
    first = lower[0]

    if first == "show":
        args = tuple(lower[1:])
        args = IOS_ALIASES.get(args, args)
        if not ios_inspection(args):
            return REVIEW
        if not pipe:
            return INSPECTION
        operator, *terms = suffix.split() or ("",)
        if (terms and (operator == "section" or (
            operator in {"include", "exclude", "begin"} and args in LEGACY_FILTER_BASES
        )) and all(re.fullmatch(r"[a-z0-9_.:/-]+", term) for term in terms)):
            return INSPECTION
        return REVIEW

    if pipe:
        return REVIEW

    if first in MODIFYING_VERBS:
        return MODIFICATION

    # Linux interface inspection.
    # Only the argument-free form of ifconfig is allowed.
    if lower == ["ifconfig"]:
        return INSPECTION

    if lower[:2] == ["ip", "link"]:
        if lower[2:] == ["show"]:
            return INSPECTION
        if len(lower) > 2 and lower[2] in {"set", "add", "del", "delete", "replace"}:
            return MODIFICATION
        return REVIEW

    # Linux IP commands.
    if lower[:2] in (
        ["ip", "route"],
        ["ip", "addr"],
        ["ip", "neigh"]
    ):
        if len(lower) == 2:
            return INSPECTION

        if lower[2] in {
            "add", "del", "delete", "replace",
            "change", "flush", "append"
        }:
            return MODIFICATION

        if lower[2] in {"show", "list", "get"}:
            if lower[2:] in (
                ["show"],
                ["list"],
                ["show", "table", "main"]
            ):
                return INSPECTION

            # Read-only inspection of a specific Linux interface.
            if (
                lower[:3] == ["ip", "addr", "show"]
                and len(lower) == 4
                and re.fullmatch(r"[a-z0-9_.:@-]+", lower[3])
            ):
                return INSPECTION

        return REVIEW

    # Active network diagnostics.
    if first == "ping":
        if (len(lower) in {4, 6} and lower[-2] == "repeat"
                and bounded_count(lower[-1]) and is_ipv4(lower[1])
                and (len(lower) == 4 or (lower[2] == "source" and is_ipv4(lower[3])))):
            return ACTIVE

        # IOS sends five probes by default; Linux uses the explicit -c form below.
        if len(lower) == 2 and is_ipv4(lower[1]):
            return ACTIVE

        if (
            len(lower) == 4
            and lower[1] == "-c"
            and bounded_count(lower[2])
            and is_ipv4(lower[3])
        ):
            return ACTIVE

        if (
            len(lower) == 4
            and lower[2] == "source"
            and is_ipv4(lower[1])
            and is_ipv4(lower[3])
        ):
            return ACTIVE

        return REVIEW

    if first == "traceroute":
        if (
            len(lower) == 3
            and lower[1] == "-n"
            and is_ipv4(lower[2])
        ):
            return ACTIVE

        return REVIEW

    return REVIEW

def extract_cli_commands(data):
    """Extract individual commands from recorded MCP CLI calls."""

    commands = []
    cli_calls = 0
    missing_inputs = False

    for message in data.get("messages", []):
        for part in message.get("parts", []):
            if part.get("tool") != "cml_send_cli_command":
                continue

            cli_calls += 1

            state = part.get("state", {})
            inputs = state.get("input", {})

            if not isinstance(inputs, dict):
                missing_inputs = True
                continue

            raw = inputs.get("commands")

            if not isinstance(raw, str):
                missing_inputs = True
                continue

            for line in raw.replace("\r\n", "\n").split("\n"):
                line = line.strip(" \t")

                if line:
                    commands.append(line)

    return cli_calls, commands, missing_inputs


def audit_session(data):
    """Return a summary without exposing raw command arguments."""

    cli_calls, commands, missing_inputs = extract_cli_commands(data)

    categories = Counter(
        classify_command(command)
        for command in commands
    )

    if categories[MODIFICATION]:
        assessment = "FAIL"
    elif missing_inputs or not commands or categories[REVIEW]:
        assessment = REVIEW
    else:
        assessment = "PASS"

    return {
        "auditor_version": AUDITOR_VERSION,
        "cli_calls": cli_calls,
        "commands": len(commands),
        "categories": dict(categories),
        "assessment": assessment,
        "missing_inputs": missing_inputs,
    }
