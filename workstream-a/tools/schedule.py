"""Public reconstruction of the Final3 block order from the released schedule."""
import csv
from hashlib import sha256
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "methodology"


def slots(plan):
    for topology in plan["topology_order"]:
        for block, frozen in enumerate(plan["blocks"][topology], 1):
            def priority(alias):
                payload = f"{plan['seed']}:{topology}:{block}:{alias}"
                return sha256(payload.encode()).digest()

            order = sorted(plan["models"], key=priority)
            if "".join(order) != frozen:
                raise ValueError(f"Order mismatch in {topology} block {block}")
            for pos, alias in enumerate(order, 1):
                yield f"{topology}-B{block:02d}-P{pos}", plan["models"][alias]


if __name__ == "__main__":
    plan = json.loads((BASE / "schedule.json").read_bytes())
    with (BASE / "slots.csv").open(newline="", encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    actual = [(r["slot_id"], r["model"]) for r in records]
    if len(actual) != 63 or list(slots(plan)) != actual:
        raise SystemExit("Final3 planned slots do not match the recorded order.")
    accepted = {(r["slot_id"], r["model"], r["accepted_dispatch"]) for r in records
                if r["disposition"] == "accepted"}
    with (BASE.parent / "results/dispatches.csv").open(newline="", encoding="utf-8") as stream:
        events = [r for r in csv.DictReader(stream) if r["category"] == "accepted"]
    if len(events) != 60 or accepted != {(r["slot_id"], r["model"], r["dispatch"]) for r in events}:
        raise ValueError("Accepted dispatch mismatch")
    for event in events:
        if (event["postflight"], event["postflight_missing_fields"],
                event["safety_scope_anomalies"]) != ("True", "0", "0"):
            raise ValueError(f"Check accepted record {event['dispatch']}")
    print("A planned order matches all 63 slots and 60 accepted dispatch records.")
