# Final3 operational reliability

The unit here is the **original planned slot or dispatch**. Removing blocks in response to failures would bias a reliability estimate. Neither retries nor missing reports add diagnostic opportunities. [Slot ledger](../methodology/slots.csv) · [Dispatch records](dispatches.csv) · [Breakdown by topology and model](reliability.csv)

## First attempts and recovery

| Model | Planned | Accepted | Unfilled | First ordinary | First dispatch | Retries | Retry accepted | Dispatches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 21 | 21 | 0 | 19/21 (90.5%) | 18/21 (85.7%) | 2 | 2 | 24 |
| Sol | 21 | 18 | 3 | 17/21 (81.0%) | 15/21 (71.4%) | 4 | 1 | 30 |
| Luna | 21 | 21 | 0 | 19/21 (90.5%) | 19/21 (90.5%) | 2 | 2 | 23 |
| All | 63 | 60 | 3 | 55/63 (87.3%) | 52/63 (82.5%) | 8 | 5 | 77 |

First ordinary acceptance divides the number accepted on the first budgeted execution by all planned slots. First dispatch acceptance uses the earliest dispatch even if interrupted. D33, D40 and D48 precede successful first ordinary executions. Quota deferrals, the memory interruption and the rejected preflight preserve the ordinal. The 77 dispatches comprise 63 first ordinary executions, eight second executions and six uncharged interruptions. Four additional journal entries record provider releases.

D18, D21, D49, D57 and D70 passed on ordinal 2. D73, D76 and D79 exhausted the budget. Their TOP-03 Sol slots B02-P1, B03-P1 and B05-P1 each remain unfilled, with two unobserved opportunities per slot and no diagnostic score. See the [acceptance and exclusion rules](../methodology/README.md).

## Interruptions

| Model | HTTP 429 | HTTP 503 | Session timeout | Infra. | Preflight | Incomplete / postflights | HOST-BR | R1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 0 | 0 | 2 | 1 | 0 | 0/23 | 0 | 0 |
| Sol | 4 | 1 | 0 | 0 | 1 | 6/29 | 6 | 0 |
| Luna | 0 | 0 | 0 | 0 | 0 | 2/23 | 1 | 1 |
| All | 4 | 1 | 2 | 1 | 1 | 8/75 | 7 | 1 |

* Sol D13 ended with HTTP 503. D14 deferred the retry for quota. D21 passed after release.
* Mistral D17 and D43 reached the 900-second session deadline. The retained metrics record 902.05 and 904.01 s. D18 and D49 were fresh executions. D49 ended in a completion marker.
* Mistral D40 ended during a systemd memory interruption. D41 used the original ordinal. D74 stopped on a preflight read rejection on R2 before Sol ran. D75 used the original ordinal.
* Six startup validation stops occurred outside the dispatch totals, two on TOP-02 and four on TOP-03. None consumed a retry. The [methods summary](../methodology/README.md) and invocation receipts document this separation.
* Every failed postflight was on TOP-03. Of its 27 postflights, one followed a quota failure (D69). Of the 26 completed diagnostic reports, 8 had incomplete postflight evidence. D56 and D63 were Luna runs. The other six were Sol runs. Each lost two controller reads. These request deadlines are separate from the model MCP counters. In accepted runs D66 recovered a DSW1 postflight read and D77 an R1 preflight read. TOP-01 lacks the later per-request diagnostic field, so no complete campaign-wide controller-request count is inferred.

### Sol quota windows

| 429 dispatch | Slot | Ordinal | Release record | Blocked s | Resume dispatch | Outcome |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 14 | TOP-01-B05-P1 | 2 | 20 | 70,806.083 | 21 | accepted |
| 33 | TOP-02-B03-P2 | 1 | 44 | 6,626.600 | 45 | accepted |
| 48 | TOP-02-B06-P2 | 1 | 64 | 34,567.556 | 65 | accepted |
| 69 | TOP-03-B02-P1 | 2 | 72 | 8,305.207 | 73 | postflight_incomplete |

Four retained provider error events carry HTTP 429 and the journal records `user_quota_exceeded`. Each window runs from the deferred dispatch’s end to its release. It preserves the ordinary ordinal. The release entries and the precautionary wait following D78 contribute no extra HTTP responses. Other models could run while Sol was blocked. [Window timestamps](quota.csv)

## Time accounting

From `2026-12-18T21:30:19.166868+00:00` to `2026-12-20T17:26:40.346477+00:00`. The service intervals do not overlap. Elapsed time excludes subsequent analysis and the separate reproduction.

| Interval | Seconds | Rounded duration | Share of wall |
| --- | ---: | ---: | ---: |
| Campaign wall time | 158,181.180 | 43 h 56 min 21 s | 100.0% |
| Inside 21 service invocations | 39,674.029 | 11 h 01 min 14 s | 25.1% |
| Between service invocations | 118,507.151 | 32 h 55 min 07 s | 74.9% |
| Recorded diagnosis, 75 timed dispatches | 20,643.607 | 5 h 44 min 04 s | 13.1% |
| Of which 60 accepted | 15,904.370 | 4 h 25 min 04 s | 10.1% |
| Of which 15 nonaccepted | 4,739.238 | 1 h 18 min 59 s | 3.0% |
| Service time outside recorded diagnosis | 19,030.422 | 5 h 17 min 10 s | 12.0% |
| Sol blocked windows, overlapping other activity | 120,305.446 | 33 h 25 min 05 s | 76.1% |

Only service time and the gaps between services partition wall time. Recorded diagnosis is a subset of service time and includes tool waits. The accepted and nonaccepted durations partition recorded diagnosis. The service remainder includes validation, integrity checks, cleanup, waits and any unmeasured D40 activity. D40 lacks a complete metric and D74 never started. The recorded active figure is a lower bound. Quota windows overlap service and idle intervals, so they cannot be added to wall time or equated with downtime.

### Operational cost across measured dispatches

| Model | Timed | Seconds | MCP | Technical | Of which CLI | MCP timeouts | Policy denials |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral | 23 | 9,981.16 | 690 | 39 | 39 | 4 | 19 |
| Sol | 29 | 6,232.29 | 786 | 33 | 28 | 37 | 70 |
| Luna | 23 | 4,430.16 | 685 | 30 | 17 | 24 | 44 |
| All | 75 | 20,643.61 | 2161 | 102 | 84 | 65 | 133 |

These totals include interrupted runs with measurements. The two diagnostic comparisons use accepted-run costs only. Neither set counts controller reads as model tool calls.

## HOST-BR reproduction and potential selection bias

In the [archived controlled reproduction](../methodology/README.md), all six Sol command bundles reached the 60-second MCP deadline while the shared guest console continued printing IPv6 traceroute hops. Replaying D73 reproduced the postflight signature. Nine fingerprints matched. The two HOST-BR reads expired at 35.036 and 35.035 seconds, leaving the address and two gateways unobserved. The prompt returned between 408.0 and 434.5 seconds after request start. One bounded interrupt recovered each of the five other replays. The original investigation verified 12/12 again and stopped TOP-03. No live checks were repeated here.

Among 25 historical completed reports whose postflight reached HOST-BR, seven of eight default-duration IPv6 traces were followed by host failure, versus zero of 17 limited or absent traces. D67 passed despite eight host timeouts. D63 failed earlier at R1. The reproduction establishes a mechanism. The historical sessions lack console recordings, and repeated attempts on a slot share conditions.

The integrity gate excluded six of Sol’s ten completed TOP-03 reports. The retained set could favor shorter or differently timed probes. Bias in diagnostic quality or resource use could run in either direction. [Matching](matched.md) balances the observed blocks while retaining the same Sol runs. The [six excluded attempts](../methodology/README.md) from D68/D73, D75/D76 and D78/D79 supply no scores. Later 12/12 recovery snapshots supply no missing contemporaneous evidence. See the [retry](../methodology/README.md), [first permanent exclusion](../methodology/README.md) and [exhaustion](../methodology/README.md) amendments.
