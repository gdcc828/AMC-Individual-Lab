# AMC Individual Lab · AI-assisted network troubleshooting and multimedia diagnosis

**Gerson Castellanos Cárdenas**  
M.Sc. Communication Systems and Networks · TH Köln  
Advanced Multimedia Communications · Winter Semester 2026/27

[Reproduce the analyses](REPRODUCIBILITY.md) · [Browse the topologies](topologies/README.md) · [Download the Explorer dataset](packages/AMC-Experiment-Explorer-Final.zip) · [Watch the demonstration](demonstration/README.md)

A routing adjacency can fail while clients still reach their destination. A receiver can report lower throughput even when every datagram eventually arrives. How well can a model distinguish a network fault from its symptoms, and what evidence supports its explanation?

This project examines that question in two settings. In the first, the model chooses which observations to collect. In the second, each deployment receives the same recorded evidence. The project spans **72 accepted evaluations** across the two studies. Each study has its own experimental unit, scoring rules and limitations.

## Workstream A · Final3 Unified v2.0

Three deployments investigated seeded faults in Cisco Modeling Labs (CML). Each fresh OpenCode session had read-only diagnostic tools exposed through the Model Context Protocol (MCP). A separate controller checked the fixture and session evidence. Operational acceptance was independent of diagnostic quality.

| Lab | Diagnostic challenge |
|---|---|
| [TOP-01 · OSPF](topologies/TOP-01.svg) | Separate a timer mismatch, an area mismatch and a passive transit interface. |
| [TOP-02 · High availability](topologies/TOP-02.svg) | Localize an MTU mismatch while an alternate path preserves client service. |
| [TOP-03 · Dual stack](topologies/TOP-03.svg) | Distinguish an OSPFv3 adjacency failure from an outbound IPv6 filter. |

The **full cohort** includes all 60 accepted runs from 63 planned positions. The **matched cohort** includes the 18 blocks in which all three deployments completed a run. Each seeded fault present in a run counts as one detection opportunity.

| Cohort | Runs | Opportunities | Strict micro-F1 | Permissive micro-F1 |
|---|---:|---:|---:|---:|
| Full | 60 | 120 | 63.0% | 68.4% |
| Matched | 54 | 108 | 65.0% | 70.2% |

Strict scoring requires an evidence-supported, localized causal mechanism in the final response. Permissive scoring also credits specified partial diagnoses. Across the full cohort, the number of credited detections rose from 69 to 78, with 30 false positives under both rules. The distinction matters when a report correctly localizes an abnormal adjacency but leaves its cause unresolved.

[Study design and slot disposition](workstream-a/methodology/README.md) · [Prompt and scoring](workstream-a/prompt-and-scoring/README.md) · [Results by deployment](workstream-a/results/README.md) · [Reports](workstream-a/evidence/README.md)

## Workstream B · Multimedia Diagnosis v1.0

Four deployments interpreted three shared recordings of a voice call over a [125 kbps WAN](topologies/VoIP-QoS-Analysis-v2.svg). The competing UDP loads were 20, 60 and 100 kbps. Each deployment received the same prompt and telemetry for a given recording, without interactive tools. Each report could earn two points on each of six dimensions.

| Deployment | 20 kbps | 60 kbps | 100 kbps | Total |
|---|---:|---:|---:|---:|
| Sol | 12 | 12 | 12 | 36/36 |
| Luna | 9 | 11 | 8 | 28/36 |
| GPT OSS | 2 | 2 | 1 | 5/36 |
| Mistral | 3 | 0 | 1 | 4/36 |
| **All reports** | **26/48** | **25/48** | **22/48** | **73/144** |

Across the 12 reports, degradation detection earned 16/24 points and quantitative analysis earned 7/24. One important distinction was whether a lower receiver rate reflected delayed delivery or datagram loss. The [60 kbps account](workstream-b/telemetry/MM-02/accounting.json) records 751 sent and 751 received despite a longer receiver interval. These rubric points measure a different task from Final3 micro-F1.

[Recordings and references](workstream-b/README.md) · [Evaluation method](workstream-b/methodology/README.md) · [Rubric](workstream-b/methodology/rubric.md) · [Scientific findings](workstream-b/scientific-closeout.md) · [Reports](workstream-b/evidence/README.md) · [Scores](workstream-b/results/report_scores.csv)

## Experiment Explorer · offline dataset

The [local package](explorer/README.md) and [downloadable ZIP](packages/AMC-Experiment-Explorer-Final.zip) provide the data, dictionary, selected evidence and checksums for offline inspection. The [hosted Explorer](https://amc-experiment-explorer-final.valiantmangrove.chatgpt.site) was synchronized and verified in Phase 7C. Hosted access remains private. The workstream directories contain the complete accepted reports and scoring records.

## Supplementary live VoIP QoS demonstration

[Watch the MP4](demonstration/AMC-Live-VoIP-QoS-Demonstration.mp4) · [Viewing guide](demonstration/README.md) · [Monitoring architecture](monitoring/architecture.svg) · [Guest and host setup](monitoring/README.md)

The 27 December 2026 recording follows a call through a voice-only baseline, 60 kbps of competing UDP and recovery. Grafana combines router counters, Asterisk state and independent RTP, RTCP and UDP observations through Prometheus. This separate demonstration is excluded from both studies. The formal MM-02 recording is available as [recorded evidence](workstream-b/inputs/Q2F/evidence.txt).

## Quick start

From the root of a complete copy, use Python 3.11 or later with its standard library.

```bash
python3 -I -B reproduce.py
```

A successful run ends with `PASS`. The command verifies checksums and reproduces numerical analyses from the frozen judgments and observations. It requires no network, credentials, lab or model access. [Reproducibility](REPRODUCIBILITY.md) distinguishes this calculation from a new diagnostic review or an independent campaign.

## Scope and limitations

* Three Sol positions on TOP-03 remained unfilled after incomplete integrity checks. Matching retains the same four observed Sol runs on that topology. Selection effects remain.
* Multimedia acquisition used one recording per load in fixed order and one report per deployment and scenario. Load and order vary together. The measurements cannot establish listener experience or one-way delay.
* Review involved AI assistance and controller decisions. These descriptive results concern the tested deployments and fixtures. They do not establish general model rankings or statistical generalization.

## Repository guide

| Purpose | Starting points |
|---|---|
| Understand the design | [Research evolution](docs/research-evolution.md) · [CML diagrams, screenshots and exports](topologies/README.md) |
| Inspect the evidence | [Final3](workstream-a/README.md) · [Multimedia Diagnosis](workstream-b/README.md) · [Verified prompt supplement](packages/Final3-verified-prompt-and-scoring.zip) |
| Study the implementation | [Experimental tools](docs/tools.md) · [Environment reconstruction](docs/reconstruction.md) |
| Trace file origins | [Manifest guide](docs/manifest.md) · [Publication manifest](publication-manifest.csv) · [SHA-256 checksums](SHA256SUMS) |

## Citation and licensing

Please cite Gerson Castellanos Cárdenas, *AMC Individual Lab · AI-assisted network troubleshooting and multimedia diagnosis*, TH Köln, Winter Semester 2026/27. See [CITATION.cff](CITATION.cff) for machine-readable metadata.

This independent student academic project was developed within Advanced Multimedia Communications at TH Köln. No institutional endorsement or certification is implied.

Eligible project software uses the [MIT License](LICENSES/MIT.txt). Original academic documentation, diagrams and author-controlled data use [CC BY 4.0](LICENSES/CC-BY-4.0.txt). Both allow commercial and non-commercial reuse under their conditions. See the [file scope and exceptions](LICENSING.md) and [rights review](docs/rights.md) for model outputs, third-party notices, branding and the publication-approved video.
