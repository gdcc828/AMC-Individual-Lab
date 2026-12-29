"""IOS output-filter syntax correction; 2.2.0 remains available for replay."""

import re
from collections import Counter

from cli_safety_audit import INSPECTION, MODIFICATION, REVIEW, extract_cli_commands
from ios_inspection_grammar import classify_command as prior_classify


AUDITOR_VERSION = "2.2.1"
# Conservative plain-text regex alternatives with optional anchors. Compact pipes
# are allowed only inside this filter argument, never as a second IOS modifier.
LITERAL = re.compile(r"\^?[a-z0-9][a-z0-9_.-]*(?: +[a-z0-9][a-z0-9_.-]*)*\$?", re.ASCII)
AMBIGUOUS_HEADS = {
    "append", "redirect", "tee", "include", "exclude", "begin", "section", "count",
    "show", "ping", "traceroute", "terminal", "monitor", "request", "archive",
    "sh", "bash", "zsh", "fish", "cat", "grep", "awk", "sed", "python", "python3",
    "curl", "wget", "exec", "exit", "enable", "disable", "end", "do",
}


def classify_command(command):
    previous = prior_classify(command)
    if previous != REVIEW or command.count("|") < 2 or not command.isascii():
        return previous
    base, _, tail = command.lower().partition("|")
    if not re.match(r"^[ \t]*show[ \t]+", base) or prior_classify(base) != INSPECTION:
        return REVIEW
    match = re.fullmatch(r"[ \t]*(?:include|exclude)[ \t]+([^\t\r\n]+?)[ \t]*", tail)
    if not match or len(match[1]) > 160:
        return REVIEW
    branches = match[1].split("|")
    if not 2 <= len(branches) <= 8:
        return REVIEW
    for branch in branches:
        if not LITERAL.fullmatch(branch):
            return REVIEW
        literal = branch.strip("^$")
        if (literal.split()[0] in AMBIGUOUS_HEADS or prior_classify(literal) != REVIEW):
            return REVIEW
    return INSPECTION


def audit_session(data):
    calls, commands, missing = extract_cli_commands(data)
    counts = Counter(map(classify_command, commands))
    status = "FAIL" if counts[MODIFICATION] else REVIEW if missing or not commands or counts[REVIEW] else "PASS"
    return {"auditor_version": AUDITOR_VERSION, "cli_calls": calls, "commands": len(commands),
            "categories": dict(counts), "assessment": status, "missing_inputs": missing}
