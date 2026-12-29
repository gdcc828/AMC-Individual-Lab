# Multimedia Diagnosis v1.0 · Final scientific closeout

**TH Köln · Advanced Multimedia Communications · Workstream B · 22 December 2026**  
**Publication extract · Scientifically closed · Native institutional settings**

All four deployments delivered a response to each of the same three records. **Sol earned 36/36, Luna 28/36, GPT OSS 5/36 and Mistral 4/36.** The most difficult dimension across these reports was quantitative interpretation (7/24). Degradation detection earned 16/24. That gap matters for diagnosis. A report could recognize a disturbance while confusing units, misreading a loss field or mistaking delayed delivery for packet loss.

## Final results

All 12 assignments were accepted and all 72 dimensions were eligible. Each report earns up to 12 points, with six equally weighted dimensions worth 0, 1 or 2. Percentages use earned points divided by twice the number of eligible decisions. All models share the same three cases. There are no unmatched reports, imputations or NA cells.

|Deployment|Accepted|MM-01 /12|MM-02 /12|MM-03 /12|Points|Percent|
|---|---:|---:|---:|---:|---:|---:|
|ChatGPT 5.6-sol|3/3|12|12|12|36/36|100.00%|
|ChatGPT 5.6-luna|3/3|9|11|8|28/36|77.78%|
|Mistral Small 4 119B|3/3|3|0|1|4/36|11.11%|
|GPT OSS 120B|3/3|2|2|1|5/36|13.89%|
|**All**|**12/12**|**26/48**|**25/48**|**22/48**|**73/144**|**50.69%**|

|Dimension|Sol /6|Luna /6|Mistral /6|OSS /6|Points|Percent|
|---|---:|---:|---:|---:|---:|---:|
|Degradation detection|6|6|2|2|16/24|66.67%|
|Temporal analysis|6|6|0|0|12/24|50.00%|
|Root cause|6|6|0|0|12/24|50.00%|
|Quantitative analysis|6|1|0|0|7/24|29.17%|
|Service recovery|6|4|1|0|11/24|45.83%|
|QoS recommendations|6|5|1|3|15/24|62.50%|

[Scores by report](results/report_scores.csv) link each anonymous report to its scheduled position. The [full breakdown](results/breakdown.csv) includes percentages, coverage, NA counts and denominators for every model, scenario and dimension combination. “All” includes the applicable rows once. Subtotals overlap and should never be summed together.

### What the records showed

|Case and offered UDP|Result across four reports|Measured forward media response|
|---|---:|---|
|MM-01 · K7D · 20 kbps|26/48 (54.17%)|Stable near 50 packets/s. Median capture jitter during sending was 1.21 ms. No new receiver loss.|
|MM-02 · Q2F · 60 kbps|25/48 (52.08%)|Median arrival rate fell to 38.55 packets/s and jitter rose to 11.24 ms. No reported voice loss. Stable return at 114.54 s, about 38.73 s after sending ended.|
|MM-03 · B9N · 100 kbps|22/48 (45.83%)|Median rate fell to 29.78 packets/s and jitter rose to 15.42 ms. Receiver loss accumulated to 75 voice packets. Stable return at 151.09 s, about 75.73 s after sending ended.|

The [formal acquisition report](methodology/acquisition.md) documents one accepted trace per load, acquired in ascending order. Each used a 125 kbps WAN setting, PCMU at 20 ms per packet and a 195 s observation period. The nominal phases were 15 s idle, 30 s voice only, 30 s voice plus UDP and 120 s recovery. The same adjusted iperf3 3.19.1 prefix20 executable completed native results exchange on both endpoints for all loads.

The last 18 s before sending defined each media baseline. Sustained changes required three qualifying consecutive samples. All three final 30 s windows had 10/10 paired samples within recovery bands and no confirmed ongoing new loss. The 60 kbps receiver accounted for the same 225,300 bytes over 39.175 s as the sender transmitted in 30.001 s. At 100 kbps the 50 reported UDP gaps were separate from the 75 voice losses.

### Examples behind the scores

- **Sol** distinguished the two streams. [R09](evidence/reports/R09.txt), lines 105–165, separated the 50 UDP gaps from receiver-reported voice loss and dated the return using rate, jitter and interval loss.
- **Luna** preserved the utilization ratio despite scaling both WAN rates and capacity incorrectly in [R02](evidence/reports/R02.txt), lines 7 and 85–91. In [R07](evidence/reports/R07.txt), lines 125–134, it described continuing loss. At 151.09 s the actual RTCP observation was 1.5 ms jitter, 0% interval loss and 75 cumulative losses.
- **Mistral** missed the sustained reduction in arrivals in [R05](evidence/reports/R05.txt), lines 31–50, and proposed a 300 kbps class on a 125 kbps link, lines 97–106. The answer ends mid-phrase. It was accepted under the normal-stop rule and evaluated exactly as delivered, with no separate truncation penalty.
- **GPT OSS** reported incompatible recovery times in [R03](evidence/reports/R03.txt), lines 12–15, 30–35 and 56. In [R06](evidence/reports/R06.txt), lines 55–63, it inferred numerical MOS and an audible 1.5 s gap. The trace cannot establish contiguous loss or what a listener heard.

## Review and adjudication

Both readings were AI-assisted. Neither represents independent human peer review. The human controller explicitly ratified five AI-assisted adjudication proposals after reviewing the anonymized reports, both rationales, measurements and [frozen rubric](methodology/rubric.md). The first analyst had also observed execution, so concealment from that analyst cannot be guaranteed.

**Before adjudication**, 67/72 decisions matched (93.06%). Cohen’s κ was **0.8886** and linearly weighted κ was **0.9289**, with agreement weights 1, 0.5 and 0 for distances 0, 1 and 2. All five differences were one point. These are descriptive statistics for paired AI-assisted judgments. The 72 cells share reports and traces.

|Decision|Report · dimension|First|Second|Final|Controller basis|
|---|---|---:|---:|---:|---|
|D01|R02 · Cause|2|1|2|The utilization ratio and causal interpretation survive the unit error. Quantitative remains zero.|
|D02|R03 · Recovery|0|1|0|The correct 114.54 s observation never reconciles the conflicting timelines.|
|D03|R04 · Recovery|0|1|1|Correct stable verdict with no adequate terminal media comparison.|
|D04|R06 · Degradation|0|1|0|Invented MOS, audible gap and persistence materially distort the impairment.|
|D05|R10 · Degradation|0|1|1|Transient degradation was detected. The final statement can refer to action. Unsupported playout claims limit credit.|

The [ratification record](adjudication/ratification.csv) preserves the controller’s reasoning. D03 and D05 each added one point to the first reading. The 67 agreements are unchanged. The [anonymous ledger](adjudication/final_ledger.csv) was recorded, reconciled, hashed and made read-only before the identity join.

See the [method, review limitations and scope of inference](methodology/README.md).
