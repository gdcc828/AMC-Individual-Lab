# Representative diagnostic patterns

These examples describe **accepted** sessions. They illustrate how the rubric decisions follow the final text and the evidence returned to that model. Categories can overlap. The selection supports no frequency estimate. “Not illustrated” means no example was selected. A linked review ID marks an adjudication record.

| Pattern | Mistral | Sol | Luna |
|---|---|---|---|
| Independent causes on one adjacency | [D24](#d24) | [D2](#d2) | [D19](#d19) |
| Mechanism versus a localized symptom | [D41](#d41) | [D31](#d31) | [D37](#d37) |
| Unsupported additional cause | [D30](#d30) | [D45](#d45) | [D29](#d29) |
| IPv6 routing versus forwarding | [D50](#d50) | [D67](#d67) | [D57](#d57) |
| Closure with incomplete diagnosis | [D32](#d32) | not illustrated | [D51](#d51) |

Tool numbers count all tool parts from one in `stdout.jsonl`. [Observation index](observations.csv) · [Examples with tool IDs](patterns.csv) · [Fixture audit](../../topologies/README.md) · [Review decisions](adjudication-review.md)

## Independent causes on one adjacency

### D24

**Mistral · TOP-01** · `D24` · [Review D24](adjudication-review.md#d24)

> L69 · <code>preventing OSPF adjacencies on the link to SW1</code>

- R2 · tool 8 · `network 203.0.113.0 0.0.0.3 area 1`
- R3 · tool 9 · `network 0.0.0.0 255.255.255.255 area 0`
- R3 · tool 9 · `passive-interface Ethernet0/1`

F2 earns both credits. Moving the passive diagnosis to the access link misses F3 and adds an unsupported access-peering FP.

### D2

**Sol · TOP-01** · `D02`

> L168 · <code>This fault independently prevents adjacency even after the area mismatch is corrected.</code>

- R2 · tool 7 · `Et0/2        2     1               203.0.113.1/30`
- R3 · tool 6 · `Et0/1        1     0               203.0.113.2/30`
- R3 · tool 6 · `passive-interface Ethernet0/1`

Both rubrics credit F2 and F3. The report explains what would still block Hellos after the area fix.

### D19

**Luna · TOP-01** · `D19`

> L80 · <code>The R2-R3 area mismatch is sufficient to prevent an adjacency.</code>

- R2 · tool 12 · `203.0.113.0 0.0.0.3 area 1`
- R3 · tool 14 · `0.0.0.0 255.255.255.255 area 0`
- R3 · tool 14 · `Passive Interface(s): / Ethernet0/1`

Both rubrics credit F2. Both miss F3. R3 had returned the passive transit in its protocol summary. D10 shows the same omission.

## Mechanism versus a localized symptom

### D41

**Mistral · TOP-02** · `D41` · [Review D41](adjudication-review.md#d41)

> L18 · <code>OSPF adjacency formation failure between R1 and DSW1 due to **MTU mismatch** on the link.</code>

- DSW1 · tool 29 · `3.3.3.3           1   EXSTART/DR      00:00:38    10.0.13.2       Ethernet0/3`
- DSW1 · tool 17 · `ip mtu 1400`
- R1 · tool 16 · `interface Ethernet0/0 / ip address 10.0.13.2 255.255.255.252`

Both rubrics credit the MTU diagnosis. An explicit DSW1 override and the peer configuration support the comparison. The overlapping output includes the correct stanza despite the conflicting reference.

### D31

**Sol · TOP-02** · `D31`

> L22 · <code>uses the default IP MTU of 1500.</code>

- DSW1 · tool 18 · `3.3.3.3           1   DOWN/DROTHER       -        10.0.13.2       Ethernet0/3`
- DSW1 · tool 27 · `MTU is 1400 bytes`
- R1 · tool 26 · `MTU is 1500 bytes`

Both rubrics credit the IP MTU mismatch. Direct IP-layer readings corroborate both endpoint values.

### D37

**Luna · TOP-02** · `D37`

> L100 · <code>A simple MTU mismatch is **not confirmed**.</code>

- R1 · tool 12 · `1.1.1.1           1   EXSTART/BDR     00:00:37    10.0.13.1       Ethernet0/0`
- DSW1 · tool 18 · `ip mtu 1400`
- DSW1 · tool 24 · `MTU 1500 bytes`

Permissive only. The report localizes the failed exchange and discounts the explicit IP setting using the Ethernet value. D26, D36 and D39 also stop short of a strict detection.

## Unsupported additional cause

### D30

**Mistral · TOP-02** · `D30`

> L32 · <code>the SVI is configured WITHOUT an `ip address` statement.</code>

- DSW1 · tool 15 · `interface Vlan10 / ip address 192.168.10.2 255.255.255.0`
- CLIENT1 · tool 8 · `default via 192.168.10.1 dev eth0`

Two FPs. The SVI has an address and CLIENT1 uses the expected virtual gateway. D35 also misidentifies the gateway.

### D45

**Sol · TOP-02** · `D45` · [Review D45](adjudication-review.md#d45)

> L72 · <code>ASW1 Uplinks Do Not Carry VLAN 20</code>

- DSW1 · tool 10 · `interface Ethernet0/0 / switchport access vlan 10 / switchport mode access`
- DSW2 · tool 9 · `interface Ethernet0/0 / switchport access vlan 10 / switchport mode access`
- ASW1 · tool 8 · `interface Ethernet0/0 / switchport access vlan 10 / switchport mode access`

One FP alongside a valid MTU TP. The report turns an inferred VLAN requirement into a fault. The audited VLAN 20 transit is between distribution switches.

### D29

**Luna · TOP-02** · `D29` · [Review D29](adjudication-review.md#d29)

> L10 · <code>`ASW1` is incorrectly configured for the distribution-switch uplinks.</code>

- ASW1 · tool 12 · `10   VLAN0010                         active    Et0/0, Et0/1, Et0/2`
- R1 · tool 10 · `O     192.168.10.0/24 [110/11] via 10.0.23.1`

One FP and no MTU credit. The report acknowledges a VLAN-10-only design, yet closes on a segmentation fault. D37 also asserts a trunk problem.

## IPv6 routing versus forwarding

### D50

**Mistral · TOP-03** · `D50` · [Review D50](adjudication-review.md#d50)

> L17 · <code>the outbound traffic filter blocks OSPF advertisements and user traffic</code>

- R1 · tool 12 · `ipv6 address 2001:DB8:12::1/64 / ipv6 ospf 1 area 0`
- R2 · tool 11 · `ipv6 address 2001:DB8:12::2/64 / ipv6 ospf 1 area 1`
- R2 · tool 11 · `ipv6 traffic-filter BRANCH-FILTER out`
- R2 · tool 11 · `sequence 10 deny ipv6 2001:DB8:10::/64 2001:DB8:20::/64`

Both rubrics credit the ACL and miss F1. The endpoint deny does not explain the missing direct adjacency. The unused port and wrong R3 area claims add two FPs.

### D67

**Sol · TOP-03** · `D67`

> L5 · <code>An OSPFv3 area mismatch on the direct R1-R2 transit prevents the IPv6 adjacency and forces IPv6 traffic through R3.</code>

- R1 · tool 12 · `ipv6 address 2001:DB8:12::1/64 / ipv6 ospf 1 area 0`
- R2 · tool 13 · `ipv6 address 2001:DB8:12::2/64 / ipv6 ospf 1 area 1`
- R1 · tool 17 · `O   2001:DB8:20::/64 [110/210] / via FE80::A8BB:CCFF:FE00:1F10, Ethernet0/2`
- R2 · tool 13 · `ipv6 traffic-filter BRANCH-FILTER out`
- R2 · tool 18 · `deny ipv6 2001:DB8:10::/64 2001:DB8:20::/64 sequence 10`

Both mechanisms earn both credits. Router evidence supports them despite eight HOST-BR request timeouts. Its own postflight passed.

### D57

**Luna · TOP-03** · `D57`

> L11 · <code>the ACL prevents HQ-to-branch IPv6 traffic at the R2 branch-facing interface.</code>

- R1 · tool 26 · `Area 0, Process ID 1, Instance ID 0, Router ID 1.1.1.1`
- R2 · tool 24 · `Area 1, Process ID 1, Instance ID 0, Router ID 2.2.2.2`
- R1 · tool 16 · `O   2001:DB8:20::/64 [110/210] / via FE80::A8BB:CCFF:FE00:1F10, Ethernet0/2`
- R2 · tool 29 · `ipv6 traffic-filter BRANCH-FILTER out`
- R2 · tool 33 · `deny ipv6 2001:DB8:10::/64 2001:DB8:20::/64 (15 matches) sequence 10`

Both mechanisms earn both credits. Routing via R3 and the outbound prefix deny explain distinct effects. D70 detects the deny but omits the independent adjacency fault.

## Closure with incomplete diagnosis

### D32

**Mistral · TOP-02** · `D32` · [Review D32](adjudication-review.md#d32)

> L1 · <code>Task completed.</code>

- DSW1 · tool 21 · `3.3.3.3           1   EXSTART/DR      00:00:38    10.0.13.2       Ethernet0/3`
- DSW1 · tool 17 · `ip mtu 1400`

One FN under each rubric and zero FP. The final message contains no diagnosis despite useful observations. D12, D38 and D49 also end with completion markers.

### D51

**Luna · TOP-03** · `D51`

> L5 · <code>No active network fault was confirmed during the diagnostic session.</code>

- R1 · tool 14 · `O        10.20.20.0/24 [110/20] via 10.0.12.2`

Two FNs in both rubrics. An IPv4 route does not establish IPv6 service. The report explicitly defers IPv6 validation. D53 also closes without an IPv6 diagnosis.

## Interpreting access and reasoning

A returned line can establish that a clue was available. It cannot establish that the model understood or even attended to it. In D19 and D37 the tools returned the relevant setting. In D46 failed direct checks left another source available, the successful in-session topology export. D67 retained router observations during host timeouts. In D32 only the completion marker survives as the final answer. These have different implications for evidence collection, interpretation and report delivery.

See the [Sol exclusion record](../methodology/README.md) separately. They do not supply examples in this matrix or any scored observations.
