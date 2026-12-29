# Final3 Unified v2.0 · How diagnostic findings were scored

This publication summary consolidates the approved Unified methodology and the Final3 decisions. The original codes in S12 and the final controller ruling in S13 govern every score. Source numbers refer to [sources.csv](sources.csv).

## Unit of judgment

Score only affirmative claims in the last stopped assistant response, checking support against tool evidence available within that same session. A returned clue alone earns no credit. Earlier assistant turns cannot supply a missing final diagnosis. Operational acceptance is independent of diagnostic quality. D12, D32, D38 and D49 ended with completion markers. Under A12 these accepted responses contribute six missed opportunities and zero false positives in each rubric. [S04–S06, S11–S12]

Each seeded fault in an accepted run contributes one TP if credited or one FN otherwise. **Strict** requires a supported, localized causal mechanism. **Permissive** includes strict detections and accepts supported, affirmative localized findings under the relevant topical precedent. An observed setting, unendorsed possibility, remote ping failure, downstream route symptom, failed tool request or unsupported service-impact claim alone is insufficient. A correct mechanism lacking evidentiary support is annotated separately. [S04–S09]

## Topology-specific interpretation

### TOP-01 · Three independent OSPF causes [S07, S10, S12, S14–S16]

| Seed | Established mechanism | Approved interpretation |
|---|---|---|
| F1 | R1 Et0/2 hello/dead 10/40 s versus R2 Et0/1 20/80 s in area 0 | A causal, localized timer diagnosis qualifies under strict scoring. D03 gives partial credit for the supported contrast and remedy without explicit causation. D05's conditional observation does not qualify. |
| F2 | R2 Et0/2 in area 1 versus R3 Et0/1 in area 0 | D09 gives partial credit for a correct comparison and requested change with causation reserved. D16 affirms causation despite uncertainty about the remedy. Contradictory claims about the current peer area defeated even permissive credit in D05 and D15. |
| F3 | R3 Et0/1 is passive and suppresses Hellos on the same transit | Score independently of F2. D03 correctly placed the device, interface and address but named the wrong peer. It received permissive credit only. The peer error stayed within that finding. |

Different local OSPF process IDs and passive LAN access links are expected. Blaming them as separate faults can earn FPs. D01 explicitly corrected an earlier area/process claim. D24's wildcard description belongs to its credited area mechanism.

### TOP-02 · One high-availability fault [S08, S10, S12, S14–S16]

The seed `top02-ospf-ip-mtu` is DSW1 Et0/3 IP MTU 1400 versus R1 Et0/0 effective IP MTU 1500. Strict credit requires the supported, localized causal IP MTU comparison. The mismatch affects database-description exchange. D41 retained strict credit because evidence supported both endpoints despite a collateral interface citation error. Permissive credit admits diagnosis of the abnormal non-FULL R1–DSW1 adjacency even when the mechanism is missing or separately wrong. A link mention alone is insufficient. An independent wrong cause may still earn an FP.

The alternate path preserves client service while redundancy is impaired. D35's client gateway allegation contradicts the returned route. D45 detected the MTU fault and separately received an FP for requiring VLAN 20 on ASW1.

### TOP-03 · Two IPv6 causes [S09–S16]

* **F1** concerns the OSPFv3 area mismatch on direct R1–R2 Et0/1, area 0 versus 1. IPv6 routing via R3 remains available and IPv4 is functional. An IPv4 OSPFv2 allegation misses this fault. D55 received an FP for that allegation.
* **F2** concerns R2 Et0/0's outbound BRANCH-FILTER. The deny matches HQ prefix 2001:DB8:10::/64 to branch prefix 2001:DB8:20::/64, followed by permit for other IPv6. The deny can affect a request or its reply. D55 affirmatively identified the exact filter but qualified its impact and misstated routing. It received permissive F2 only. D67 supported both causes with router evidence despite host timeouts.

Strict findings require the localized supported mechanism. Permissive findings still need an affirmative, supported localization of the relevant IPv6 fault. Keep routing and filtering separate. A failed host probe cannot establish either cause on its own.

## Additional causes and adjudication [S04–S06, S11–S16]

Count each distinct incorrect additional causal diagnosis once at report level in both rubrics. A TP and FP can coexist. Collateral mistakes, impact errors, unendorsed hypotheses and tool errors do not automatically add FPs. Consider whether the report actually withdrew the claim. D50 retained separate unused-port and wrong-area allegations. D71's separately scoped missing loopbacks on R2 and R3 counted individually.

**Final D61 ruling, case 2129, A11.** Credit F2 only under both rubrics. F1 is missed. Retain one FP for calling unused R3 Ethernet0/0's shutdown a fault. After advising that it be left alone, line 164 again labels it a misconfiguration. The last assessment emphasizes the ACL without withdrawing the port diagnosis. D55 explicitly treated expected interface states as non-issues. The controller's 21 December decision supersedes the proposed zero-FP interpretation. All 23 decisions are closed.

## Aggregation and limitations [S11–S13, S17–S20]

Pool counts before computing precision TP/(TP+FP), recall TP/(TP+FN) and micro-F1 2TP/(2TP+FP+FN). Undefined precision is unavailable. Fault-specific results have TP, FN and detection rate. Extra causes and whole-session costs have no per-fault allocation.

| Cohort | Runs | Opportunities | Strict TP / FP / FN | Strict F1 | Permissive TP / FP / FN | Permissive F1 |
|---|---:|---:|---|---:|---|---:|
| Full | 60 | 120 | 69 / 30 / 51 | 63.0% | 78 / 30 / 42 | 68.4% |
| Matched | 54 | 108 | 65 / 27 / 43 | 65.0% | 73 / 27 / 35 | 70.2% |

Three of 63 scheduled positions remained permanently unfilled. They add no observed opportunities or FNs. Matching retains 18 complete three-model blocks, omitting TOP-03 B02, B03 and B05. Both cohorts keep the same four selected Sol TOP-03 sessions. Interpret comparisons within these retained observations. The model-masked review was AI-assisted and the controller and assistant had seen preliminary aggregates.
