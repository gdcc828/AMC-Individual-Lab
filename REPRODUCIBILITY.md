# Reproducing the published numbers

## 1. Inspect the evidence

* **Final3** · Start with [full and matched results](workstream-a/results/README.md). Join the [report index](workstream-a/evidence/index.csv) to the [scoring ledger](workstream-a/prompt-and-scoring/scoring-ledger.csv) by dispatch (D01 corresponds to 1). The [slot record](workstream-a/methodology/slots.csv) includes unsuccessful attempts. Three unfilled Sol positions on TOP-03 reduce the full set to 60 runs. The matched set retains the 18 complete three-model blocks.
* **Multimedia Diagnosis** · Follow each [recording](workstream-b/README.md) to its visible input and reference calculations. Join the [report scores](workstream-b/results/report_scores.csv) to the [two readings and final decisions](workstream-b/adjudication/final_ledger.csv) by report. Each report has six dimensions worth 0–2 points each. The 27 December video is supplementary.

## 2. Run offline

From the root of a complete copy with original file bytes, use Python 3.11 or later with its standard library. No installation, network, credentials, model inference, CML or private files are needed.

```bash
python3 -I -B reproduce.py
```

The [entry point](reproduce.py) checks [SHA256SUMS](SHA256SUMS), including the media and [manifest](publication-manifest.csv), then runs the [prompt verifier](workstream-a/prompt-and-scoring/verify.py), [slot check](workstream-a/tools/schedule.py), [input and UDP checks](workstream-b/tools/inputs.py) and [numerical analysis](scripts/reproduce.py). It prints to the terminal and creates no result files. Success ends with `PASS` and exit status 0. Keep assertions enabled. On failure check the named file, missing large files and newline conversion before interpreting any partial output.

| Expected comparison | Strict micro-F1 | Permissive micro-F1 |
|---|---:|---:|
| All 60 runs · 120 opportunities | 63.0% | 68.4% |
| Matched 54 runs · 108 opportunities | 65.0% | 70.2% |
| Luna · full | 79.5% | 87.2% |
| Luna · matched | 79.4% | 88.2% |

The analysis reads the [local Explorer data](explorer/dataset.json) and public ledgers. It checks the per-fault hits and false causes, then pools counts within each group. Micro-F1 is `2TP / (2TP + FP + FN)`. The analysis also checks operations, reliability and timing.

For multimedia, expect 12 report totals, Sol **36/36**, Luna **28/36**, GPT OSS **5/36**, Mistral **4/36** and **73/144** overall. The two readings agree on **67/72** before adjudication (Cohen’s κ **0.8886**, linearly weighted κ **0.9289**). Five ratified decisions resolve the differences. The calculation JSON for K7D, Q2F and B9N must match byte for byte.

These calculations take the published judgments as inputs. An independent diagnostic reassessment would require new readings of the reports against the [Final3 method](workstream-a/prompt-and-scoring/scoring.md) and [multimedia rubric](workstream-b/methodology/rubric.md). Record such findings separately. The public checks cannot authenticate private session or provider records.

## 3. Reconstruct the environment

**CML import and boot validation and complete guest reconstruction remain untested.** Use separate copies of the [four configuration exports](topologies/README.md), compatible licensed images and isolated management networking. Replace access settings and lab bindings locally. Preserve the seeded faults and the 125 kbps WAN. Follow the [host and guest instructions](monitoring/README.md) for Asterisk, SIP endpoints, SNMPv3, AMI, SSH, TShark and monitoring. The [tool inventory](docs/tools.md) describes the [Final3 controller](automation/unified_v2/final3.py), [RC1 acquisition](workstream-b/tools/formal-rc1/acquire.py), [evaluation runner](workstream-b/tools/evaluation-v2/evaluate.py), [transport proxy](transport/thki_proxy.py), templates and optional synthetic tests. The original qualification receipts, private operational logs and provider settings are excluded. Live controllers require new controls and locally qualified services.

## 4. Plan an independent campaign

Follow the [environment and build procedure](docs/reconstruction.md). Qualify local services and record versions, new baseline hashes, preflights and raw evidence in a separate workspace. For Final3 use the [design and acceptance rules](workstream-a/methodology/README.md), guarded read-only tools and fresh sessions. For multimedia use the [formal acquisition and evaluation protocol](workstream-b/methodology/README.md) with the prefix20 build on both endpoints. Keep acquisition, model evaluation and anonymous review separate. A new campaign requires its own access approvals, measurements and adjudications. The original controller services are outside the offline workflow.
