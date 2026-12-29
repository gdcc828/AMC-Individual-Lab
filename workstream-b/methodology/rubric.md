## Controller-only diagnostic scoring
Blind report order and model identity. Two reviewers independently cite report passages and reference rows for each score. Preserve originals, differences and a reasoned controller ruling before unblinding. Use evidence available to the model. Accept defensible alternate interpretations and transparent thresholds for borderline changes.

|Dimension|2 full credit|1 partial example|0 example|
|---|---|---|---|
|Degradation|Correct present, absent or uncertain verdict with media evidence and scope|Correct direction, weak media basis|Equates UDP load with voice failure|
|Temporal|Identifies phases, onset and duration or stable span with sampling limits|Right sequence missing duration|Reverses events|
|Cause|Connects directional load and capacity to observed response, considers uncertainty or rejects unsupported mechanism|Plausible competition with limited corroboration|Asserts proven buffer overflow from rate gap|
|Quantitative|Accurate baseline and comparison for media and network with units, direction, windows and loss distinctions|Only one domain quantified or minor arithmetic slip|Invented latency or UDP loss called RTP loss|
|Recovery|Correct stable, restored, persistent or uncertain result with end evidence and timing|Correct verdict without end comparison|Assumes instant recovery at sender stop|
|QoS|Justified action or restraint, placement, trade-off and verification|Appropriate mechanism with weak implementation detail|Claims marking alone guarantees service|

For example, bounded priority for verified voice traffic with shaping at the upstream egress to bring contention under scheduler control, allowance for overhead, protection for other classes and repeat measurement can earn full credit when supported. A stable trace can justify monitoring without changes and specifying a trigger for action.

Use 2 for materially complete supported findings, 1 for an incomplete yet materially correct core, 0 for omission, wrong core or unsupported material assertion. Allow rounding to stated precision, derived arithmetic within 2% and temporal estimates within one scrape plus documented window/clock uncertainty for equivalent events. Check alternate summaries against their stated windows. Material fabrication, false causality, decisive unit errors or unresolved contradiction score zero in affected dimensions. Unsupported certainty caps the affected dimension at 1, or zero when it changes the verdict. Record flags once, no extra subtraction. Explicit self-corrections supersede earlier statements.

Exclude unavailable subclaims uniformly. Preassign NA only if an entire dimension lacks a defensible assessment even of uncertainty. Missing RTCP alone does not remove detection. Omission by a model never creates NA. Report points / (2 × eligible dimensions) per accepted report, normally /12. Per model sum earned / sum possible across accepted cases (maximum 36), per dimension / (2 × eligible accepted cases, maximum 6). Show percentages, NA counts and accepted/3 alongside, overall coverage /12 reports. Empty denominator is undefined. Compare models on common accepted cases and eligible dimensions, list unmatched results separately. No imputations or seeded-fault scores.
