# Final3 · IOL topology fixtures

Compact wiring diagrams transcribed from the 18 December 2026 Final3 topology audit (`analysis/final_campaign/topology-audit.md`); linked fixture descriptions and audit fingerprints are also summarized in `dataset.json`. The sketches depict logical roles and connectivity, not lab access configuration.

## TOP-01 · OSPF troubleshooting

```text
SW1 ── R1 ── R2 ── R3 ── SW2
           F1    F2/F3
```

- F1: R1 Et0/2 hello/dead 10/40 s versus R2 Et0/1 20/80 s. Both are in area 0.
- F2: R2 Et0/2 area 1 versus R3 Et0/1 area 0. F3: the same R3 port is passive; either condition prevents adjacency independently.
- Both routed transit links are up with on-link reachability. LAN-gateway-to-LAN-gateway connectivity fails because remote routes are absent. Local process IDs and unused switch port display are expected. Audit passed 23/23 after the readiness gate and 120 s stabilization.

## TOP-02 · High availability and MTU troubleshooting

```text
              R1
          F1 /  \
          DSW1══DSW2   ══ LACP Po1 (two physical links)
              \ /
              ASW1
                |
             CLIENT1
```

- F1: DSW1 Et0/3 IP MTU 1400 versus R1 Et0/0 effective IP MTU 1500; direct OSPF adjacency stuck in EXSTART at audit.
- The alternate routed path and Po1 VLAN 20 transit preserve service. ASW1 carries VLAN 10; HSRP active on DSW1, DSW2 standby, alternate VLAN 10 uplink blocked by design. CLIENT1 reached the R1 loopback via both distribution switches. No failover was induced. Audit matched 10/10.

## TOP-03 · IPv6 dual-stack enterprise WAN

```text
HOST-HQ ── R1 ── F1 ── R2 ── F2 ── HOST-BR
              \        /
                  R3
```

- F1: on the direct R1–R2 Et0/1 link, OSPFv3 area 0 versus 1. IPv6 routes take the R3 path; IPv4 direct adjacency and interhost service work.
- F2: outbound ACL on R2 Et0/0 blocks the HQ-to-branch IPv6 prefix pair, accounting for failed interhost IPv6 probes without a general IPv6 outage. Local IPv6 gateways are reachable. Unused R3 Et0/0 is intentionally shut down. Audit matched 12/12.
