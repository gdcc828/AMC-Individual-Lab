# Workstream B · Multimedia Diagnosis v1.0

The study closed on 22 December 2026 with 12 accepted reports on three recordings. The [scientific closeout](scientific-closeout.md) summarizes the results. The 27 December live demonstration is supplementary and contributes no observations.

| Deployment | MM-01 | MM-02 | MM-03 | Total |
|---|---:|---:|---:|---:|
| Sol | 12 | 12 | 12 | 36/36 |
| Luna | 9 | 11 | 8 | 28/36 |
| GPT OSS | 2 | 2 | 1 | 5/36 |
| Mistral | 3 | 0 | 1 | 4/36 |
| **Pooled** | **26/48** | **25/48** | **22/48** | **73/144** |

## Three recordings

| Scenario | Competing UDP | Input | Recorded telemetry | Native UDP | Reference |
|---|---:|---|---|---|---|
| MM-01 | 20 kbps | [K7D](inputs/K7D/evidence.txt) | [Series](telemetry/MM-01/series.csv) | [Intervals](telemetry/MM-01/intervals.csv) | [Diagnosis](references/K7D/diagnosis.md) · [Calculations](references/K7D/calculations.json) |
| MM-02 | 60 kbps | [Q2F](inputs/Q2F/evidence.txt) | [Series](telemetry/MM-02/series.csv) | [Intervals](telemetry/MM-02/intervals.csv) | [Diagnosis](references/Q2F/diagnosis.md) · [Calculations](references/Q2F/calculations.json) |
| MM-03 | 100 kbps | [B9N](inputs/B9N/evidence.txt) | [Series](telemetry/MM-03/series.csv) | [Intervals](telemetry/MM-03/intervals.csv) | [Diagnosis](references/B9N/diagnosis.md) · [Calculations](references/B9N/calculations.json) |

## From evidence to scores

1. Read the [methods and limitations](methodology/README.md), [original prompt](inputs/prompt.txt) and [original rubric](methodology/rubric.md).
2. Select a [complete report](evidence/README.md) and follow its R-number through the [final ledger](adjudication/final_ledger.csv), [cell audit](adjudication/cell_verification.csv), [reader agreement](adjudication/agreement.json), [five ratifications](adjudication/ratification.csv) and [case notes](adjudication/verification.md).
3. Inspect the [report scores](results/report_scores.csv), [breakdown by model, scenario and dimension](results/breakdown.csv), [execution measures](results/execution.csv) and [performance](results/performance.csv). Rows labeled All overlap their component rows.
