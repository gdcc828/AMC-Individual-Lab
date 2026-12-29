# A · All valid executions

**Frozen on 21 December 2026.** All 60 accepted runs contribute **120 opportunities**. TOP-01, TOP-02 and TOP-03 contribute 63, 21 and 36 respectively. Six planned opportunities remain unobserved on TOP-03. No imputed outcomes enter the counts.

[Review overview](README.md) · [Block membership](blocks.csv) · [Case decisions](adjudication-review.md)

## Model comparison

P denotes precision and R denotes recall. Each TP / FP / FN triplet uses that order. Rates pool individual counts. The two rubrics apply to the same opportunities.

| Model | Runs | Opp. | Strict TP / FP / FN | P | R | Micro-F1 | Permissive TP / FP / FN | P | R | Micro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 21 | 42 | 4 / 27 / 38 | 12.9% | 9.5% | 11.0% | 8 / 27 / 34 | 22.9% | 19.0% | 20.8% |
| Sol | 18 | 36 | 36 / 1 / 0 | 97.3% | 100.0% | 98.6% | 36 / 1 / 0 | 97.3% | 100.0% | 98.6% |
| Luna | 21 | 42 | 29 / 2 / 13 | 93.5% | 69.0% | 79.5% | 34 / 2 / 8 | 94.4% | 81.0% | 87.2% |
| **Pooled** | 60 | 120 | 69 / 30 / 51 | 69.7% | 57.5% | 63.0% | 78 / 30 / 42 | 72.2% | 65.0% | 68.4% |

Sol has the highest observed micro-F1 under both rubrics, with one additional false diagnosis in D45. Luna gains four MTU credits and one area credit under the permissive rubric. Mistral gains three TOP-01 credits and one TOP-03 ACL credit. Four Mistral completion markers retain six opportunities as misses.

The TOP-03 denominator differs by model. See the [matched analysis](matched.md) for a common set of blocks and the [operational account](reliability.md) for missingness.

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
| Mistral | 7 | 14 | 2 / 11 / 12 | 15.4% | 14.3% | 14.8% | 3 / 11 / 11 | 21.4% | 21.4% | 21.4% |
| Sol | 4 | 8 | 8 / 0 / 0 | 100.0% | 100.0% | 100.0% | 8 / 0 / 0 | 100.0% | 100.0% | 100.0% |
| Luna | 7 | 14 | 9 / 0 / 5 | 100.0% | 64.3% | 78.3% | 9 / 0 / 5 | 100.0% | 64.3% | 78.3% |
| **Pooled** | 18 | 36 | 19 / 11 / 17 | 63.3% | 52.8% | 57.6% | 20 / 11 / 16 | 64.5% | 55.6% | 59.7% |

| Fault | Rubric | Mistral | Sol | Luna | Pooled |
| --- | --- | ---: | ---: | ---: | ---: |
| F1 · OSPFv3 area mismatch | strict | 0/7 (0.0%) | 4/4 (100.0%) | 4/7 (57.1%) | 8/18 (44.4%) |
| F1 · OSPFv3 area mismatch | permissive | 0/7 (0.0%) | 4/4 (100.0%) | 4/7 (57.1%) | 8/18 (44.4%) |
| F2 · IPv6 egress ACL | strict | 2/7 (28.6%) | 4/4 (100.0%) | 5/7 (71.4%) | 11/18 (61.1%) |
| F2 · IPv6 egress ACL | permissive | 3/7 (42.9%) | 4/4 (100.0%) | 5/7 (71.4%) | 12/18 (66.7%) |

R1 and R2 disagree on the OSPFv3 area of the direct link. Routing can continue via R3. R2’s outbound BRANCH-FILTER separately denies HQ-to-branch IPv6 traffic. Across accepted runs, 8/18 diagnose the former and 11/18 diagnose the latter strictly. D57 and D67 separate the two. D50 and D70 detect the deny but miss the independent adjacency fault.

## Cost and tool outcomes for these accepted runs

Mean diagnostic duration per run was Luna 185.0 s, Sol 213.5 s, Mistral 389.3 s. Mistral recorded the most CLI syntax errors and Sol the most policy denials. Sol’s count includes repeated blocked CLI requests in D02, D06, D07 and D23. A denial records enforcement of the guard and does not establish an unsafe action. See [individual tool outcomes](tool-exceptions.csv).

| Topology | Model | Runs | Seconds | Mean s | Median s | MCP | MCP/run | Tech. | CLI | Timeouts | Denials |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | Mistral | 21 | 8,175.11 | 389.3 | 373.5 | 683 | 32.5 | 39 | 39 | 4 | 19 |
| All | Sol | 18 | 3,843.25 | 213.5 | 198.6 | 582 | 32.3 | 17 | 15 | 12 | 66 |
| All | Luna | 21 | 3,886.01 | 185.0 | 176.8 | 604 | 28.8 | 26 | 15 | 13 | 37 |
| All | **Pooled** | 60 | 15,904.37 | 265.1 | 221.7 | 1869 | 31.1 | 82 | 69 | 29 | 122 |
| TOP-01 | Mistral | 7 | 2,989.74 | 427.1 | 433.4 | 215 | 30.7 | 20 | 20 | 4 | 2 |
| TOP-01 | Sol | 7 | 1,202.55 | 171.8 | 181.9 | 239 | 34.1 | 5 | 5 | 2 | 32 |
| TOP-01 | Luna | 7 | 1,266.53 | 180.9 | 159.2 | 175 | 25.0 | 0 | 0 | 9 | 3 |
| TOP-01 | **Pooled** | 21 | 5,458.83 | 259.9 | 205.9 | 629 | 30.0 | 25 | 25 | 15 | 37 |
| TOP-02 | Mistral | 7 | 2,577.65 | 368.2 | 354.6 | 217 | 31.0 | 6 | 6 | 0 | 3 |
| TOP-02 | Sol | 7 | 1,564.50 | 223.5 | 203.2 | 246 | 35.1 | 3 | 1 | 2 | 29 |
| TOP-02 | Luna | 7 | 1,374.53 | 196.4 | 179.2 | 238 | 34.0 | 16 | 15 | 1 | 18 |
| TOP-02 | **Pooled** | 21 | 5,516.69 | 262.7 | 220.2 | 701 | 33.4 | 25 | 22 | 3 | 50 |
| TOP-03 | Mistral | 7 | 2,607.71 | 372.5 | 373.5 | 251 | 35.9 | 13 | 13 | 0 | 14 |
| TOP-03 | Sol | 4 | 1,076.20 | 269.0 | 234.7 | 97 | 24.2 | 9 | 9 | 8 | 5 |
| TOP-03 | Luna | 7 | 1,244.95 | 177.8 | 176.8 | 191 | 27.3 | 10 | 0 | 3 | 16 |
| TOP-03 | **Pooled** | 18 | 4,928.85 | 273.8 | 238.5 | 539 | 29.9 | 32 | 22 | 11 | 35 |

Seconds include tool waits. MCP counts calls, including denied requests. CLI syntax errors are a subset of technical errors. Timeouts refer to MCP requests. No accepted session hit the whole-session timeout. Safety and scope anomalies were zero. [Operations CSV](operations.csv) also gives medians for MCP calls and separate local rejections.

Per-fault tables show detections over observed opportunities. Extra false diagnoses belong to the report, so [fault-detection.csv](fault-detection.csv) leaves per-fault FP, precision and F1 undefined. Its `whole_run_` fields describe the same complete sessions for each co-occurring fault. Never sum them across faults or rubrics.

[Per-run codes](per-run-results.csv) · [Opportunity evidence](per-run-per-fault.csv) · [All pooled counts](diagnostics.csv) · [Representative examples](patterns.md)
