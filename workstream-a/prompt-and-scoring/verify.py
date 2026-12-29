"""Check the self-contained publication evidence without accessing CML."""
import csv
from collections import Counter
from hashlib import sha256
from pathlib import Path

root = Path(__file__).resolve().parent
def read(name):
    with (root/name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))

def check(ok, label):
    if not ok:
        raise ValueError(label)

for line in (root/"SHA256SUMS").read_text().splitlines():
    expected, name = line.split("  ", 1)
    check(sha256((root/name).read_bytes()).hexdigest() == expected, name)
template = (root/"diagnostic-v2.0.md").read_bytes()
check(template.count(b"[LAB_REFERENCE]") == 1, "placeholder")
ledger = {int(r["dispatch"]): r for r in read("scoring-ledger.csv")}
records = read("verification.csv")
check(len(records) == len(ledger) == len({r["dispatch"] for r in records}) == 60, "population")
check(Counter(r["topology"] for r in records) == {"TOP-01":21,"TOP-02":21,"TOP-03":18}, "counts")
variants = {}
for r in records:
    d = int(r["dispatch"][1:])
    check(ledger[d]["slot_id"] == r["slot"] and r["slot"].startswith(r["topology"]), d)
    check(r["template_sha256"] == sha256(template).hexdigest(), d)
    check(r["user_text_parts"] == "1" and r["exact_match"] == "yes", d)
    value = variants.setdefault(r["topology"], r["rendered_sha256"])
    check(all(r[k+"_sha256"] == value for k in ("rendered","request","metrics_prompt","session_text")), d)
check(len(set(variants.values())) == 3, "three variants")
cases = read("adjudications.csv")
check(len(cases) == len({r["dispatch"] for r in cases}) == 23, "decisions")
for r in cases:
    check(all(r[k] == v for k,v in ledger[int(r["dispatch"])].items()), r["dispatch"])
check(ledger[61]["strict_tp"] == ledger[61]["permissive_tp"] == "F2" and
      ledger[61]["false_causes"] == "unused R3 Ethernet0/0 shutdown", "D61")
print("Verified 60 prompt records, three variants, 23 decisions and D61.")
