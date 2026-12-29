# CML topologies and reconstruction

The four YAML exports were collected on 28 December 2026 using the lab bindings in the IOL profiles and v2 runner. All four labs reported STOPPED at export time. [Verification table](verification.csv) records the original and public file hashes separately. The projection columns have a narrower scope.

| Import | Nodes / links | Configuration and historical evidence |
|---|---:|---|
| [TOP-01](TOP-01.yaml) | 5 / 4 | R1 Et0/2 default versus R2 Et0/1 hello 20. The audit recorded 10/40 and 20/80 s. R2's right transit uses area 1, R3 uses area 0 and suppresses Hellos on Et0/1. No R1 transit IP MTU override. All 21 accepted postflights matched 23/23 baseline fingerprints each. |
| [TOP-02](TOP-02.yaml) | 5 / 7 | DSW1 Et0/3 IP MTU 1400 versus R1 Et0/0 default, audited as 1500. Verify non-FULL on the direct adjacency, alternate routing, Po1 and working client service. All 21 accepted postflights matched 10/10 each. |
| [TOP-03](TOP-03.yaml) | 5 / 5 | Et0/1 OSPFv3 area 0 on R1 and 1 on R2. BRANCH-FILTER outbound on R2 Et0/0 denies HQ to branch IPv6 prefixes, then permits other IPv6. Check IPv6 transit via R3 and functional IPv4 in the replica. All 18 accepted postflights matched 12/12 each. |
| [VoIP-QoS-Analysis-v2](VoIP-QoS-Analysis-v2.yaml) | 6 / 8 | R1-IOL Et0/1 to R2-IOL Et0/0. CML conditioning enabled at 125 kbps with zero added latency, jitter and loss. Both the YAML and current link record matched these settings and the RC1 preflight. The archived live preflight recorded operational 125. Operational bandwidth is null while stopped. No equivalent Unified baseline exists for this lab. |

For TOP-01, the frozen projection sorts nodes, interfaces and links by local ID and includes the four retrieved link-condition records keyed by their original IDs. For TOP-02 and TOP-03 it sorts nodes by label and links by ID. The original export comparison reported that all three original projections matched their approved baselines before sanitization. The public table retains the original observed projection for TOP-01 only. For TOP-02 and TOP-03, the recorded observed hash is reproducible from the **sanitized** YAML. Sort the two arrays as above, retain just the keys `nodes` and `links` and hash `json.dumps(projection, sort_keys=True).encode()` with SHA-256. These two values differ from the historical baselines. Rechecking the original comparisons requires the restricted originals. The public file hash always covers the entire YAML. The other fingerprints were checked against archived postflights, not inferred from YAML. The [wiring diagrams](../explorer/evidence/topologies.md) summarize operational evidence. The exported startup settings and the historical live state answer different questions.

## Wiring and fault locations

Use the SVG diagrams as the primary technical references for wiring, interfaces and faults. Each diagram links to the YAML export and is followed by an expandable screenshot of the actual CML implementation. The author supplied and approved these PNGs. Green indicators reflect the CML display at capture time. They establish neither protocol operation nor experimental acceptance. [Screenshot rights](../LICENSING.md#exceptions)

Et abbreviates Ethernet. Red links carry the labeled faults. Each line is a physical link, including the two members of Po1. The multimedia diagram shows the configuration and intended guest roles. See the [monitoring architecture](../monitoring/architecture.svg) for control paths and telemetry.

### TOP-01

![TOP-01 network and interfaces](TOP-01.svg)

[Technical diagram](TOP-01.svg) · [Download configuration](TOP-01.yaml)

<details>
<summary>View the TOP-01 implementation in CML</summary>

![SW1 and SW2 connected through the R1–R2–R3 chain](TOP-01.png)

</details>

### TOP-02

![TOP-02 network and interfaces](TOP-02.svg)

[Technical diagram](TOP-02.svg) · [Download configuration](TOP-02.yaml)

<details>
<summary>View the TOP-02 implementation in CML</summary>

![R1 above the paired distribution switches, access switch and CLIENT1](TOP-02.png)

</details>

### TOP-03

![TOP-03 network and interfaces](TOP-03.svg)

[Technical diagram](TOP-03.svg) · [Download configuration](TOP-03.yaml)

<details>
<summary>View the TOP-03 implementation in CML</summary>

![HQ and branch hosts with a direct router link and a second path through R3](TOP-03.png)

</details>

### VoIP-QoS-Analysis-v2

![VoIP-QoS-Analysis-v2 network and interfaces](VoIP-QoS-Analysis-v2.svg)

[Technical diagram](VoIP-QoS-Analysis-v2.svg) · [Download configuration](VoIP-QoS-Analysis-v2.yaml)

<details>
<summary>View the VoIP-QoS-Analysis-v2 implementation in CML</summary>

![Desktop and SIP-C on opposite sides of the conditioned WAN, with separate management links](VoIP-QoS-Analysis-v2.png)

</details>

The updated VoIP screenshot shows the original management connector. In the public YAML, its label is `MGMT-ISOLATED` and its mapping is `AMC-ISOLATED`. The two routers reference `iol-xe-17-18-02`. The guest image fields are intentionally empty because the original Alpine desktop and SIP-C disks are local to the research environment. The [read-only controller check](../docs/rights.md#voip-image-assignments) concerns the original lab.

## Import into a new environment

1. Use a licensed CML installation with IOL-XE and IOL-L2-XE 17.18.02, Alpine and desktop definitions, an unmanaged switch and a local external connector. TOP-03 uses default image bindings. TOP-01's inherited IOSv banner text does not select the platform. Keep its IOL definitions and existing switch hostnames. No disk images are included.
2. Work from separate copies. Choose compatible local images, map AMC-ISOLATED to an isolated local connector **before import**, and configure local guest access. Never attach the example management network to a public bridge. Select equivalent desktop and Alpine images for the two MM guests. Their original disk-specific image references were cleared. Start with Alpine 3.23.3 equivalents.
3. The public exports clear pyATS login values, Alpine bootstrap credentials, generated self-signed PKI blocks and device change timestamps. MM site notes and connector names were replaced. The IOL routing, switching, seeded faults and conditioned WAN remain intact. Supply local login settings and regenerate any needed device certificates. The files have been parsed and statically checked. They have not been boot-tested.
4. Import each lab separately, preserving titles and data links. Record your own lab and link IDs. Configure the MM guests using [monitoring instructions](../monitoring/README.md). CML YAML omits installed software, disk changes, runtime secrets and controller-side services.
5. For independent validation, check node and link readiness, allow TOP-01 its 120 s stabilization and compare the operational observations above with the audit. Generate new baseline pins in the new environment. Imported IDs, credentials and management bindings will change hashes. Never substitute replica hashes for the original scientific fingerprints.
