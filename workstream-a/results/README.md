# Final3 · Diagnostic and operational results

[Full analysis](full.md) · [Matched analysis](matched.md) · [Diagnostic table](diagnostics.csv) · [Representative examples](patterns.md)

| Model | Full runs | Full strict | Full permissive | Matched runs | Matched strict | Matched permissive |
|---|---:|---:|---:|---:|---:|---:|
| Mistral | 21 | 11.0% | 20.8% | 18 | 12.5% | 22.9% |
| Sol | 18 | 98.6% | 98.6% | 18 | 98.6% | 98.6% |
| Luna | 21 | 79.5% | 87.2% | 18 | 79.4% | 88.2% |
| **Pooled micro-F1** | **60** | **63.0%** | **68.4%** | **54** | **65.0%** | **70.2%** |

The 120 full and 108 matched fault opportunities share a single [run table](per-run-results.csv) and [fault table](per-run-per-fault.csv). Use the matched flag and [block membership](blocks.csv). Unobserved faults contribute no false negatives. Count false causes at report level. Repeated whole-session costs in [fault aggregates](fault-detection.csv) must never be added across faults.

## Evidence and decisions

Join dispatch 1 to D01 and so on. The [ledger](../prompt-and-scoring/scoring-ledger.csv) contains the final decisions. The [23-case register](../prompt-and-scoring/adjudications.csv), [review](adjudication-review.md), [change history](changes.csv) and [freeze](freeze.json) record their authority. D61 has one FP under both rubrics. Earlier codes in changes.csv are historical. The freeze cites the original source ledger digest.

The [report index](../evidence/README.md) links to the response text. [Excerpts](report-excerpts.csv) and [observations](observations.csv) retain original line locators. Part aliases starting with T join tool records across tables. The report_sha256 column always refers to original text. Use published_sha256 for the public copy.

## Operational evidence

[Operations](operations.csv) measure accepted sessions. [Reliability](reliability.md) covers the original schedule and all [dispatches](dispatches.csv), including nonaccepted outcomes. See [timing](timing.json), [service intervals](../service-windows.csv), [quota windows](quota.csv), [model tool timeouts](model-mcp-timeouts.csv) and [tool exceptions](tool-exceptions.csv).
