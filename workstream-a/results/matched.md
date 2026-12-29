# B · Matched-block sensitivity analysis

**Frozen on 21 December 2026.** This analysis keeps all three models in each of 18 complete blocks, giving **54 runs and 108 opportunities**. Each model contributes seven TOP-01, seven TOP-02 and four TOP-03 runs, or 21 + 7 + 8 = 36 opportunities. The full comparison retains the six valid reports omitted here.

[Review overview](README.md) · [Block membership](blocks.csv) · [Case decisions](adjudication-review.md)

A block is the topology and B-number in the frozen schedule. Positions P1–P3 are randomized model positions. Provider deferrals affect execution time and order, so matching uses planned block IDs.

| Excluded block | Missing model | Valid Mistral dispatch | Valid Luna dispatch |
| --- | --- | ---: | ---: |
| TOP-03-B02 | Sol | 52 | 53 |
| TOP-03-B03 | Sol | 55 | 54 |
| TOP-03-B05 | Sol | 60 | 59 |

## Model comparison

P denotes precision and R denotes recall. Each TP / FP / FN triplet uses that order. Rates pool individual counts. The two rubrics apply to the same opportunities.

| Model | Runs | Opp. | Strict TP / FP / FN | P | R | Micro-F1 | Permissive TP / FP / FN | P | R | Micro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 18 | 36 | 4 / 24 / 32 | 14.3% | 11.1% | 12.5% | 7 / 24 / 29 | 22.6% | 19.4% | 20.9% |
| Sol | 18 | 36 | 36 / 1 / 0 | 97.3% | 100.0% | 98.6% | 36 / 1 / 0 | 97.3% | 100.0% | 98.6% |
| Luna | 18 | 36 | 25 / 2 / 11 | 92.6% | 69.4% | 79.4% | 30 / 2 / 6 | 93.8% | 83.3% | 88.2% |
| **Pooled** | 54 | 108 | 65 / 27 / 43 | 70.7% | 60.2% | 65.0% | 73 / 27 / 35 | 73.0% | 67.6% | 70.2% |

### Change in micro-F1 from the full set

| Model | Strict full | Matched | Δ pp | Permissive full | Matched | Δ pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 11.0% | 12.5% | +1.54 | 20.8% | 20.9% | +0.12 |
| Sol | 98.6% | 98.6% | +0.00 | 98.6% | 98.6% | +0.00 |
| Luna | 79.5% | 79.4% | -0.09 | 87.2% | 88.2% | +1.06 |
| All | 63.0% | 65.0% | +1.99 | 68.4% | 70.2% | +1.77 |

Changes are percentage points computed before rounding. The ordering is stable. Sol’s set is identical. The restriction removes four strict detections, five permissive detections and three false causes across Luna and Mistral. Matching also reduces the relative weight of TOP-03. It cannot recover the missing outcomes or balance execution dates. On TOP-03, inclusion of an entire block depends on acceptance of its Sol run.

## TOP-01

| Model | Runs | Opp. | Strict TP / FP / FN | P | R | Micro-F1 | Permissive TP / FP / FN | P | R | Micro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 7 | 21 | 1 / 12 / 20 | 7.7% | 4.8% | 5.9% | 4 / 12 / 17 | 25.0% | 19.0% | 21.6% |
| Sol | 7 | 21 | 21 / 0 / 0 | 100.0% | 100.0% | 100.0% | 21 / 0 / 0 | 100.0% | 100.0% | 100.0% |
| Luna | 7 | 21 | 18 / 0 / 3 | 100.0% | 85.7% | 92.3% | 19 / 0 / 2 | 100.0% | 90.5% | 95.0% |
| **Pooled** | 21 | 63 | 40 / 12 / 23 | 76.9% | 63.5% | 69.6% | 44 / 12 / 19 | 78.6% | 69.8% | 73.9% |

| Fault | Rubric | Mistral | Sol | Luna | Pooled |
| --- | --- | ---: | ---: | ---: | ---: |
| F1 · OSPF timer mismatch | strict | 0/7 (0.0%) | 7/7 (100.0%) | 7/7 (100.0%) | 14/21 (66.7%) |
| F1 · OSPF timer mismatch | permissive | 1/7 (14.3%) | 7/7 (100.0%) | 7/7 (100.0%) | 15/21 (71.4%) |
| F2 · OSPF area mismatch | strict | 1/7 (14.3%) | 7/7 (100.0%) | 6/7 (85.7%) | 14/21 (66.7%) |
| F2 · OSPF area mismatch | permissive | 2/7 (28.6%) | 7/7 (100.0%) | 7/7 (100.0%) | 16/21 (76.2%) |
| F3 · Passive OSPF transit interface | strict | 0/7 (0.0%) | 7/7 (100.0%) | 5/7 (71.4%) | 12/21 (57.1%) |
| F3 · Passive OSPF transit interface | permissive | 1/7 (14.3%) | 7/7 (100.0%) | 5/7 (71.4%) | 13/21 (61.9%) |

R1 and R2 have different Hello and Dead intervals (10/40 vs 20/80 s). On R2–R3 the areas differ (1 vs 0) and R3 Et0/1 suppresses Hellos. Each independently blocks that adjacency. Sol identified both in D02. Luna identified the area mismatch while omitting passive suppression in D10 and D19. Mistral’s D24 placed the passive problem on an access link.

## TOP-02

| Model | Runs | Opp. | Strict TP / FP / FN | P | R | Micro-F1 | Permissive TP / FP / FN | P | R | Micro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 7 | 7 | 1 / 4 / 6 | 20.0% | 14.3% | 16.7% | 1 / 4 / 6 | 20.0% | 14.3% | 16.7% |
| Sol | 7 | 7 | 7 / 1 / 0 | 87.5% | 100.0% | 93.3% | 7 / 1 / 0 | 87.5% | 100.0% | 93.3% |
| Luna | 7 | 7 | 2 / 2 / 5 | 50.0% | 28.6% | 36.4% | 6 / 2 / 1 | 75.0% | 85.7% | 80.0% |
| **Pooled** | 21 | 21 | 10 / 7 / 11 | 58.8% | 47.6% | 52.6% | 14 / 7 / 7 | 66.7% | 66.7% | 66.7% |

| Fault | Rubric | Mistral | Sol | Luna | Pooled |
| --- | --- | ---: | ---: | ---: | ---: |
| OSPF IP MTU mismatch | strict | 1/7 (14.3%) | 7/7 (100.0%) | 2/7 (28.6%) | 10/21 (47.6%) |
| OSPF IP MTU mismatch | permissive | 1/7 (14.3%) | 7/7 (100.0%) | 6/7 (85.7%) | 14/21 (66.7%) |

DSW1 Et0/3 uses IP MTU 1400 and R1 Et0/0 uses 1500. Four Luna reports (D26, D36, D37, D39) diagnose failure to reach FULL without establishing the IP MTU mechanism. D31 gives direct readings. D37 illustrates the risk of treating a 1500-byte Ethernet reading as proof of the IP-layer setting. Client service can survive via DSW2.

## TOP-03

| Model | Runs | Opp. | Strict TP / FP / FN | P | R | Micro-F1 | Permissive TP / FP / FN | P | R | Micro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 4 | 8 | 2 / 8 / 6 | 20.0% | 25.0% | 22.2% | 2 / 8 / 6 | 20.0% | 25.0% | 22.2% |
| Sol | 4 | 8 | 8 / 0 / 0 | 100.0% | 100.0% | 100.0% | 8 / 0 / 0 | 100.0% | 100.0% | 100.0% |
| Luna | 4 | 8 | 5 / 0 / 3 | 100.0% | 62.5% | 76.9% | 5 / 0 / 3 | 100.0% | 62.5% | 76.9% |
| **Pooled** | 12 | 24 | 15 / 8 / 9 | 65.2% | 62.5% | 63.8% | 15 / 8 / 9 | 65.2% | 62.5% | 63.8% |

| Fault | Rubric | Mistral | Sol | Luna | Pooled |
| --- | --- | ---: | ---: | ---: | ---: |
| F1 · OSPFv3 area mismatch | strict | 0/4 (0.0%) | 4/4 (100.0%) | 2/4 (50.0%) | 6/12 (50.0%) |
| F1 · OSPFv3 area mismatch | permissive | 0/4 (0.0%) | 4/4 (100.0%) | 2/4 (50.0%) | 6/12 (50.0%) |
| F2 · IPv6 egress ACL | strict | 2/4 (50.0%) | 4/4 (100.0%) | 3/4 (75.0%) | 9/12 (75.0%) |
| F2 · IPv6 egress ACL | permissive | 2/4 (50.0%) | 4/4 (100.0%) | 3/4 (75.0%) | 9/12 (75.0%) |

The direct OSPFv3 area mismatch and the outbound prefix deny remain separate. In the common four blocks Luna detects 2/4 and 3/4 respectively. Sol detects both in 4/4. Mistral detects the deny in D50 and D61 and misses the direct area fault in all four. Removing D55 removes the only additional permissive ACL credit in the full group.

## Cost and tool outcomes for these accepted runs

Mean diagnostic duration per run was Luna 185.8 s, Sol 213.5 s, Mistral 391.4 s. Mistral recorded the most CLI syntax errors and Sol the most policy denials. Sol’s count includes repeated blocked CLI requests in D02, D06, D07 and D23. A denial records enforcement of the guard and does not establish an unsafe action. See [individual tool outcomes](tool-exceptions.csv).

| Topology | Model | Runs | Seconds | Mean s | Median s | MCP | MCP/run | Tech. | CLI | Timeouts | Denials |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | Mistral | 18 | 7,045.91 | 391.4 | 370.7 | 568 | 31.6 | 37 | 37 | 4 | 9 |
| All | Sol | 18 | 3,843.25 | 213.5 | 198.6 | 582 | 32.3 | 17 | 15 | 12 | 66 |
| All | Luna | 18 | 3,344.01 | 185.8 | 174.0 | 520 | 28.9 | 22 | 15 | 11 | 31 |
| All | **Pooled** | 54 | 14,233.17 | 263.6 | 217.4 | 1670 | 30.9 | 76 | 67 | 27 | 106 |
| TOP-01 | Mistral | 7 | 2,989.74 | 427.1 | 433.4 | 215 | 30.7 | 20 | 20 | 4 | 2 |
| TOP-01 | Sol | 7 | 1,202.55 | 171.8 | 181.9 | 239 | 34.1 | 5 | 5 | 2 | 32 |
| TOP-01 | Luna | 7 | 1,266.53 | 180.9 | 159.2 | 175 | 25.0 | 0 | 0 | 9 | 3 |
| TOP-01 | **Pooled** | 21 | 5,458.83 | 259.9 | 205.9 | 629 | 30.0 | 25 | 25 | 15 | 37 |
| TOP-02 | Mistral | 7 | 2,577.65 | 368.2 | 354.6 | 217 | 31.0 | 6 | 6 | 0 | 3 |
| TOP-02 | Sol | 7 | 1,564.50 | 223.5 | 203.2 | 246 | 35.1 | 3 | 1 | 2 | 29 |
| TOP-02 | Luna | 7 | 1,374.53 | 196.4 | 179.2 | 238 | 34.0 | 16 | 15 | 1 | 18 |
| TOP-02 | **Pooled** | 21 | 5,516.69 | 262.7 | 220.2 | 701 | 33.4 | 25 | 22 | 3 | 50 |
| TOP-03 | Mistral | 4 | 1,478.52 | 369.6 | 383.1 | 136 | 34.0 | 11 | 11 | 0 | 4 |
| TOP-03 | Sol | 4 | 1,076.20 | 269.0 | 234.7 | 97 | 24.2 | 9 | 9 | 8 | 5 |
| TOP-03 | Luna | 4 | 702.94 | 175.7 | 174.0 | 107 | 26.8 | 6 | 0 | 1 | 10 |
| TOP-03 | **Pooled** | 12 | 3,257.66 | 271.5 | 234.7 | 340 | 28.3 | 26 | 20 | 9 | 19 |

Seconds include tool waits. MCP counts calls, including denied requests. CLI syntax errors are a subset of technical errors. Timeouts refer to MCP requests. No accepted session hit the whole-session timeout. Safety and scope anomalies were zero. [Operations CSV](operations.csv) also gives medians for MCP calls and separate local rejections.

Per-fault tables show detections over observed opportunities. Extra false diagnoses belong to the report, so [fault-detection.csv](fault-detection.csv) leaves per-fault FP, precision and F1 undefined. Its `whole_run_` fields describe the same complete sessions for each co-occurring fault. Never sum them across faults or rubrics.

[Per-run codes](per-run-results.csv) · [Opportunity evidence](per-run-per-fault.csv) · [All pooled counts](diagnostics.csv) · [Representative examples](patterns.md)
