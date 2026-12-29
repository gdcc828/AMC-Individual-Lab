"""Public evaluation input reconstruction and native UDP accounting checks."""
import csv
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "tools/reference"))
from readback import decode

CASES = {"MM-01": "K7D", "MM-02": "Q2F", "MM-03": "B9N"}


def rows(name):
    with (BASE / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def message(case):
    if case not in CASES.values():
        raise ValueError(case)
    return ((BASE / "inputs/prompt.txt").read_bytes()
            + (BASE / "inputs" / case / "evidence.txt").read_bytes())


def check_inputs():
    order = rows("methodology/schedule.csv")
    scores = rows("results/report_scores.csv")
    expected = [(r["slot"], r["alias"], r["case"]) for r in order]
    actual = [(r["slot"], r["alias"], r["scenario"]) for r in scores]
    if actual != expected or len(actual) != 12 or len({(a, c) for _, a, c in actual}) != 12:
        raise ValueError("Evaluation schedule mismatch")
    explorer = BASE.parent / "explorer/evidence/multimedia"
    prompt = (explorer / "prompt.txt").read_bytes()
    for r in scores:
        case = r["evidence_id"]
        if case != CASES[r["scenario"]]:
            raise ValueError(f"Incorrect case for {r['report']}")
        if message(case) != prompt + (explorer / (case + ".txt")).read_bytes():
            raise ValueError(f"Visible input mismatch for {case}")
    print("B schedule and input bytes match for 12 evaluations.")


def check_udp():
    for scenario, case in CASES.items():
        base = BASE / "telemetry" / scenario
        intervals = rows(base / "intervals.csv")
        book = json.loads((base / "accounting.json").read_bytes())
        visible = decode((BASE / "inputs" / case / "evidence.txt").read_bytes())
        if visible["context"]["id"] != case or visible["context"]["datagram_B"] != 300:
            raise ValueError(f"Incorrect UDP context for {case}")
        normalized = [dict(r, role=r["role"].upper()) for r in intervals]
        if normalized != visible["intervals"]:
            raise ValueError(f"Native intervals differ from the visible record for {case}")
        tx, rx = visible["totals"]
        if (int(tx["datagrams"]), int(rx["datagrams"]), int(rx["lost_datagrams"])) != (
                book["N"], book["H"], book["L"]):
            raise ValueError(f"Native sequence counters differ for {case}")
        totals = {role: sum(int(r["bytes"]) for r in intervals if r["role"] == role)
                  for role in ("tx", "rx")}
        if totals != {"tx": book["N"] * 300, "rx": book["R"] * 300}:
            raise ValueError(f"Native byte totals differ for {scenario}")
        if book["H"] != book["R"] + book["L"] or book["T"] != book["N"] - book["H"]:
            raise ValueError(f"Sequence ledger mismatch for {scenario}")
        print(f"B {scenario} UDP sent {book['N']}, received {book['R']}, "
              f"native gaps {book['L']}, terminal positions {book['T']}")


if __name__ == "__main__":
    check_inputs()
    check_udp()
