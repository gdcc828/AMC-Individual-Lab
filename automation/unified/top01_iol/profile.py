"""Controller-only pins for the approved TOP-01 Unified IOL variant."""

import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LAB_ID = "@AMC_TOP01@"
PLAN = HERE / "plan.json"
BASELINE = ROOT / ".private/unified-v1/TOP-01-iol-baseline.json"
BASELINE_SHA256 = "9b2ff3321fc6c8e22ac548807b0f7dee58aaa15b4d01271a4c790ee5690b6feb"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inputs():
    return (Path(__file__).resolve(), HERE / "worker.py", PLAN)


def baseline():
    raw = BASELINE.read_bytes()
    if sha(raw) != BASELINE_SHA256:
        raise ValueError("TOP-01 Unified IOL baseline pin mismatch")
    entry = json.loads(raw)
    if (entry["lab_id"] != LAB_ID or entry["variant"] != "TOP-01 Unified IOL"
            or entry["verified"] is not True or entry["predicates_pass"] is not True or entry["missing"]):
        raise ValueError("invalid TOP-01 Unified IOL baseline")
    if sha(PLAN.read_bytes()) != entry["plan_sha256"]:
        raise ValueError("TOP-01 Unified IOL plan pin mismatch")
    return entry


def historical_runner(source):
    """Reconstruct the closed v1 runner bytes, leaving every unmarked byte intact."""
    for section in (b"baseline", b"predicates", b"evidence binding", b"worker"):
        pattern = rb"(?ms)^    # BEGIN TOP-01 IOL: " + section + rb"\n.*?^    # END TOP-01 IOL: " + section + rb"\n"
        source, count = re.subn(pattern, b"", source)
        if count != 1:
            raise ValueError("TOP-01 IOL extension boundary is invalid")
    return source
