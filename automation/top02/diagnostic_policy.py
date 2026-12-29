"""Small shared helpers for TOP-02; the existing command auditor remains authoritative."""

import json
import re

from cli_safety_audit import ACTIVE, INSPECTION, MODIFICATION, REVIEW
from ios_output_filter import AUDITOR_VERSION, classify_command as classify


LAB_ID = "@AMC_TOP02@"
LAB_TOOLS = {"send_cli_command", "get_nodes_for_cml_lab", "get_all_links_for_lab", "get_interfaces_for_node"}
RESULT_KEY = "amc_top02_cli_results_v1"


def commands(raw):
    if not isinstance(raw, str) or not raw or not raw.isascii():
        return []
    raw = raw.replace("\r\n", "\n")
    if re.search(r"[^\x20-\x7e\t\n]", raw):
        return []
    return [line.strip(" \t") for line in raw.split("\n") if line.strip(" \t")]


def results(output, raw):
    if not isinstance(output, str):
        return None
    try:
        obj = json.loads(output)
    except ValueError:
        return None
    if not isinstance(obj, dict) or set(obj) != {RESULT_KEY} or not isinstance(obj[RESULT_KEY], list):
        return None
    entries = obj[RESULT_KEY]
    if (not all(isinstance(e, dict) and e.get("status") in {"completed", "error", "not_run"}
                and isinstance(e.get("output"), str) for e in entries)
            or not entries or [e.get("command") for e in entries] != commands(raw)):
        return None
    return entries
