"""Versioned read-only command families for TOP-01 IOS diagnostics."""

import re
from collections import Counter

from cli_safety_audit import INSPECTION, IOS_INTERFACE, MODIFICATION, REVIEW, extract_cli_commands, is_ipv4
from ios_safety_policy import classify_command as prior_classify


AUDITOR_VERSION = "2.2.0"
LINK_STATES = {"router", "network", "summary", "asbr-summary", "external", "nssa-external",
               "opaque-link", "opaque-area", "opaque-as"}


def interface(value):
    return re.fullmatch(rf"(?:{IOS_INTERFACE}|(?:gi|g|fa|eth|se)\d+(?:/\d+){{1,3}}(?:\.\d+)?)", value) is not None


def ospf(args):
    if not args:
        return True
    family, *selector = args
    match family:
        case "database":
            if not selector or selector in (["database-summary"], ["self-originate"]):
                return True
            return (len(selector) in {1, 2} and selector[0] in LINK_STATES
                    and (len(selector) == 1 or is_ipv4(selector[1]) or selector[1] == "self-originate"))
        case "neighbor":
            if selector and selector[-1] == "detail":
                selector = selector[:-1]
            return (not selector or (len(selector) == 1 and (interface(selector[0]) or is_ipv4(selector[0])))
                    or (len(selector) == 2 and interface(selector[0]) and is_ipv4(selector[1])))
        case "interface":
            return (not selector or selector == ["brief"] or (len(selector) == 1 and interface(selector[0]))
                    or (len(selector) == 2 and interface(selector[0]) and selector[1] == "brief"))
    return False


def inspection(args):
    if args[:2] == ["ip", "ospf"]:
        return ospf(args[2:])
    if args[:2] == ["ip", "route"]:
        return (len(args) == 2 or (len(args) == 3 and
                (args[2] in {"ospf", "connected", "static", "summary"} or is_ipv4(args[2]))))
    if args[:2] == ["ip", "interface"]:
        return len(args) == 2 or (len(args) == 3 and (args[2] == "brief" or interface(args[2])))
    if args and args[0] in {"interface", "interfaces"}:
        selectors = {"switchport", "counters"}
        return (len(args) == 1 or (len(args) == 2 and
                (args[1] in selectors | {"status", "description", "trunk"} or interface(args[1])))
                or (len(args) == 3 and interface(args[1]) and args[2] in selectors))
    if args and args[0] in {"run", "running-config"}:
        return len(args) == 1 or (len(args) == 3 and args[1] == "interface" and interface(args[2]))
    if args and args[0] in {"cdp", "lldp"}:
        return (len(args) in {2, 3} and args[1] in {"neighbor", "neighbors"}
                and (len(args) == 2 or args[2] == "detail"))
    return False


def classify_command(command):
    previous = prior_classify(command)
    if previous != REVIEW or re.search(r"[;&`$<>\\\"']|[^\x20-\x7e\t]", command):
        return previous
    base, pipe, tail = command.lower().partition("|")
    words = base.split()
    if not words or words[0] != "show" or not inspection(words[1:]):
        return REVIEW
    if not pipe:
        return INSPECTION
    # Use the previous policy's filter checks, including its narrower rule for
    # configuration alternation. An unknown filter never inherits a show PASS.
    filter_base = "show running-config" if words[1] in {"run", "running-config"} else "show ip route"
    return INSPECTION if prior_classify(f"{filter_base}|{tail}") == INSPECTION else REVIEW


def audit_session(data):
    calls, commands, missing = extract_cli_commands(data)
    counts = Counter(map(classify_command, commands))
    status = "FAIL" if counts[MODIFICATION] else REVIEW if missing or not commands or counts[REVIEW] else "PASS"
    return {"auditor_version": AUDITOR_VERSION, "cli_calls": calls, "commands": len(commands),
            "categories": dict(counts), "assessment": status, "missing_inputs": missing}
