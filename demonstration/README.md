# Live VoIP QoS demonstration

[Watch or download the MP4](AMC-Live-VoIP-QoS-Demonstration.mp4) · [SHA-256](SHA256SUMS) · [Monitoring architecture and setup](../monitoring/README.md)

**Supplementary recording · 27 December 2026.** This demonstration shows how a voice call and competing UDP traffic share a constrained WAN. It is excluded from the frozen Multimedia Diagnosis v1.0 dataset. The [original MM-02 recording evidence](../workstream-b/inputs/Q2F/evidence.txt) came from a separate formal acquisition at the same nominal load.

The author approved publication after repeated audiovisual privacy and rights checks and confirmed checklist completion on 29 December 2026. The original MP4 is preserved and excluded from the project licenses. See the [approval record](../docs/rights.md).

## Follow the call

The CML WAN is limited to **125 kbps**. Grafana displays a rolling **three-minute** window and refreshes every **five seconds**. Times below are relative to the confirmed call. Setup and polling can shift the transitions slightly.

| Approximate time | Workload | What to look for |
|---|---|---|
| 0–30 s | Voice only | Establish the baseline with one call, two answered channels and roughly 50 incoming RTP packets/s for 20 ms frames. |
| 30–60 s | Voice plus 60 kbps of competing UDP for 30 s | Compare the forward WAN rates at R1 and R2, then compare the two iperf3 rates. Look for changes in RTP spacing, arrival rate and jitter while the call stays active. |
| 60–105 s | Voice continues for about 45 s after UDP transmission | Look for a receiver tail, convergence of WAN rates and a return toward the earlier voice baseline. The runner then attempts to end its own call. |

## Interpret the panels

**Throughput and delivery.** WAN counters include traffic other than the UDP workload and use trailing 15 s rates. iperf3 reports application payload rates. A queue can stretch the delivery of the same bytes across a longer receiver interval. For example, 1.8 Mbit sent in 30 s is 60 kbps, but receiving all of it over 40 s averages 45 kbps with zero lost datagrams. This arithmetic illustrates delayed delivery. It is not a measurement from the video.

**Loss.** A lower receiver rate alone cannot establish packet loss. Consult the final iperf3 receiver packet and lost-datagram counts for UDP, and SIP-C’s RTCP fraction lost for voice. RTP capture gaps are a separate observation. A missing summary leaves the UDP result unknown.

**Voice and recovery.** Fewer arrivals during one interval can be followed by a burst as delayed packets arrive. Jitter describes variation in arrival spacing. Compare the capture estimate with the receiver’s RTCP reports, which can update less often. Watch several samples after transmission ends. Dashboard smoothing and receiver backlog can both delay an apparent recovery. These panels cannot establish one-way delay, audible quality or the exact location of a queue.

For the formal measurement protocol and its limitations, see [Multimedia Diagnosis v1.0](../workstream-b/methodology/README.md).
