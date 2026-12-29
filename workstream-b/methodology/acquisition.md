# RC1 · Three accepted acquisitions


| Case | TX kbps / duration s | RX kbps / duration s | TX / RX intervals | Call bounds s | RC1 |
|---|---:|---:|---:|---:|---|
| [MM-01](../telemetry/MM-01/decision.json) | 20.078 / 30.003 | 20.075 / 30.007 | 10 / 11 | 179.356–180.184 | Pass |
| [MM-02](../telemetry/MM-02/decision.json) | 60.078 / 30.001 | 46.009 / 39.175 | 10 / 14 | 179.351–180.362 | Pass |
| [MM-03](../telemetry/MM-03/decision.json) | 100.077 / 30.001 | 59.420 / 48.509 | 10 / 17 | 179.332–180.227 | Pass |

Each case used the same 195 s observation period, 180 s call target, 30 s forward UDP transmission and nominal 120 s recovery. Idle and voice-only phases lasted 15 s and 30 s respectively. The 125 kbps operational WAN readback and playback configuration matched prior validation before and after each run. Each pair of 16-frame voice header samples had 15 consecutive 160-tick steps and a common SSRC for PT0. The order was fixed at 20, 60 and 100 kbps with verified idle resets. This is one independent recording per condition. There is no estimate of repeatability or randomized acquisition order.

The same unmodified prefix20 executable was staged by absolute path on both Alpine guests. The SHA-256 was `c711e850f240a5c2c9509ed812ae3f58e3c73dfbf10a77bd6af84243ffb3e577`. Both readiness probes confirmed listener ownership, successful termination, separate output streams and final absence. No rebuild or system installation occurred. All six workload processes completed native exchange with exit 0 and no watchdog activity. Each 120 s limit ran from its own process launch.

| Case | Estimated TX span s | RX data end s | TX / RX process lifetime s | TX / RX exit observations s | First RX summary scrape s |
|---|---|---:|---:|---:|---:|
| MM-01 | 45.228–75.231 | 75.777 | 30.024 / 30.492 | 75.569 / 75.589 | 76.960 |
| MM-02 | 45.810–75.811 | 84.534 | 45.973 / 51.518 | 91.394 / 96.564 | 99.542 |
| MM-03 | 45.359–75.360 | 94.405 | 62.177 / 73.105 | 107.740 / 118.201 | 121.089 |

Relative times use the acquisition clock. Native start timestamps use offset-corrected one-second bin midpoints. Maximum estimated timing uncertainty was below 0.671 s, with offset drift below 0.060 s. Small apparent inversions, including MM-01 receiver end versus process exit, are within these bounds. First publication observations are scrape times. Actual first packets and exact one-way delays are unavailable. Call bounds span confirmation to hangup request and dial to verified hangup.

## UDP accounting

Native TX sum_sent and RX sum_received are preserved in separate raw JSONL logs and udp.json. The linked accounting records keep the derived arithmetic distinct. N is sent count, H the highest sequence included by RX, L the reported gaps, R the receiver payload bytes divided by 300 and T the terminal positions N minus H.

| Case | Native TX / RX bytes | N | H | L | Native RX loss | Derived R | T | TX / RX native out of order |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [MM-01](../telemetry/MM-01/accounting.json) | 75,300 / 75,300 | 251 | 251 | 0 | 0% | 251 | 0 | 0 / 0 |
| [MM-02](../telemetry/MM-02/accounting.json) | 225,300 / 225,300 | 751 | 751 | 0 | 0% | 751 | 0 | 0 / 0 |
| [MM-03](../telemetry/MM-03/accounting.json) | 375,300 / 360,300 | 1,251 | 1,251 | 50 | 3.996803% | 1,201 | 0 | 0 / 0 |

All native sessions and reversed sockets matched. Every interval reconciled exactly by bytes and sequence increments. All three satisfied N = R + L + T, with identical TX and RX views of the received totals. Both the approved ledger and the retained historical equality comparison passed on these formal data. No pilot verdict changed.

**Limits.** Per RC1, the common formal monitoring path excludes diagnostic UDP sequence tracing and socket sampling. Duplicate counts, independently observed reordering and arrivals after the receiver cutoff are unavailable. Both native order counters were zero. There were no terminal positions outside H. The extended RX durations describe the receiving interval and do not establish late packet counts. The 50 UDP gaps in MM-03 are separate from the voice loss observations.

## Measurement completeness and findings

Each required WAN counter and rate yielded 65/65 samples. Each capture had 65 aligned pairs, 5/10/10/40 per nominal phase, five in every transition window and ten in the final 30 s. No counter resets, joint blackouts, affected windows or discard increments were observed. AMI coverage was 65/65 in each case with one call and two up channels in the answered interior. Trimmed RTP and RTCP coverage was 58/58, 57/57 and 58/58 respectively. The expected count varies with scrape alignment. There were no missing expected measurement slots or interpolated values.

| Case | RTP pps, baseline / sending / final 30 s | Capture jitter ms, same windows | Late RA out / RC in kbps | Peak cumulative RTCP loss | Stable return after TX |
|---|---:|---:|---:|---:|---|
| MM-01 | 50.02 / 50.00 / 50.00 | 1.22 / 1.21 / 1.34 | 108.90 / 108.96 | 0 | Stable throughout |
| MM-02 | 50.01 / 38.55 / 49.99 | 1.46 / 11.24 / 1.08 | 154.60 / 118.40 | 0 | 38.73 s |
| MM-03 | 50.01 / 29.78 / 50.01 | 1.67 / 15.42 / 1.64 | 201.00 / 118.84 | 75 | 75.73 s |

Medians use the last 18 s before sending for baseline. WAN medians use the last 15 s of sending for the trailing 15 s rate window. Upstream traffic includes other traffic and overhead. RTCP is sampled every 3 s and held for at most 12 s. Counts of scrapes do not imply independent reports.

MM-01 showed no sustained impairment. MM-02 and MM-03 showed temporary impairment consistent with forward capacity pressure, with sustained joint returns at 114.54 and 151.09 s respectively. Each case had 5/5 final 15 s and 10/10 final 30 s pairs in band with no new observed loss. The measured data cannot identify a specific dropping queue or establish audible quality. No rejection or repetition depended on effect size or recovery.

