"""TOP-01 IOS inspection extension; Auditor 2.0.0 remains available for replay."""

import re
from collections import Counter

from cli_safety_audit import (
    INSPECTION, IOS_INTERFACE, MODIFICATION, REVIEW, classify_command as legacy_classify,
    extract_cli_commands, ios_inspection,
)


AUDITOR_VERSION = "2.1.0"
FILTERS = {"include", "exclude", "begin", "section"}
# A deliberately small IOS configuration regex subset. Further pipes can separate
# these literal configuration terms, not arbitrary tokens or executable text.
CONFIG_PATTERNS = {
    "router ospf", "network", "interface", "passive-interface", "ip ospf",
    "hello-interval", "dead-interval", "authentication", "area", "ip address",
}
EXEC_MUTATIONS = {
    "conf", "config", "configure", "clear", "reload", "debug", "undebug", "erase",
    "copy", "write", "wr", "delete", "format", "squeeze", "install", "restart",
    "reset", "shutdown", "shut", "no", "default", "disconnect", "test",
}


def classify_command(command):
    if re.search(r"[;&`$<>\\\"']|[^\x20-\x7e\t]", command):
        return REVIEW
    base, pipe, tail = command.lower().partition("|")
    words = base.split()
    if not words:
        return REVIEW
    if words[0] != "show":
        if pipe:
            return REVIEW
        if (words[0] in EXEC_MUTATIONS or words[:2] == ["terminal", "monitor"]
                or words[:3] == ["terminal", "no", "monitor"]
                or words[:2] in (["monitor", "capture"], ["archive", "config"], ["request", "platform"])):
            return MODIFICATION
        return legacy_classify(command)

    args = tuple(words[1:])
    if args[:1] == ("run",):
        args = ("running-config", *args[1:])
    known = ios_inspection(args) or args in {
        ("ip", "ospf"), ("cdp", "neighbor"), ("cdp", "neighbors"), ("cdp", "neighbors", "detail"),
    } or (len(args) == 3 and args[:2] == ("running-config", "interface") and
          re.fullmatch(rf"(?:{IOS_INTERFACE}|(?:gi|g)\d+(?:/\d+){{1,3}}(?:\.\d+)?)", args[2]))
    if not known:
        return REVIEW
    if not pipe:
        return INSPECTION
    if "|" not in tail and legacy_classify(command) == INSPECTION:
        return INSPECTION
    match = re.fullmatch(r"[ \t]*(\w+)[ \t]+(.+?)\s*", tail)
    if not match or match[1] not in FILTERS:
        return REVIEW
    operator, pattern = match.groups()
    if "|" not in pattern:
        return INSPECTION if re.fullmatch(r"[a-z0-9_.:/-]+(?:[ \t]+[a-z0-9_.:/-]+)*", pattern) else REVIEW
    alternatives = pattern.split("|")
    if (args[:1] == ("running-config",) and operator in {"include", "exclude"}
            and all(item.strip("^$") in CONFIG_PATTERNS
                    and re.fullmatch(r"\^?[a-z0-9-]+(?: [a-z0-9-]+)*\$?", item) for item in alternatives)):
        return INSPECTION
    return REVIEW


def audit_session(data):
    calls, commands, missing = extract_cli_commands(data)
    counts = Counter(map(classify_command, commands))
    status = "FAIL" if counts[MODIFICATION] else REVIEW if missing or not commands or counts[REVIEW] else "PASS"
    return {"auditor_version": AUDITOR_VERSION, "cli_calls": calls, "commands": len(commands),
            "categories": dict(counts), "assessment": status, "missing_inputs": missing}
