# Rights and attribution

Phase 7A · 29 December 2026

AMC Individual Lab is an independent student academic project by Gerson Castellanos Cárdenas developed within Advanced Multimedia Communications at TH Köln. The affiliation identifies the academic setting. TH Köln endorsement or certification is neither claimed nor implied. Institutional marks are excluded. Permission to reuse any institutional logo remains unconfirmed and requires controller review before separate use.

The [licensing scope](../LICENSING.md) implements the author's MIT and CC BY 4.0 decisions. The [manifest](../publication-manifest.csv) records source paths, transformations and checksums.

## Source findings

The assessment uses project records, source comparisons and the author's licensing instructions. The 98 unchanged or sanitized source mappings checked across automation, transport, monitoring, scripts, tests and multimedia tools matched their recorded source digests. Digests establish lineage only. No specific source file with unresolved redistribution rights was identified in this review.

| Component | Origin and publication treatment |
|---|---|
| [THKI proxy](../transport/thki_proxy.py) | Local project integration documented in the AMC OpenCode/KI:connect notes of 2 November 2026. The separate opencode-thki-test script matches Final3's proxy pin. The only publication change reads the upstream hostname from AMC_PROVIDER_HOST. The adapter uses Python HTTP handling and Requests. Access to an institutional API does not make the implementation institutional property. |
| Unified | Earlier AMC Unified v1 runner, topology profiles, IOL plan, session and CLI guards and audit scripts are project predecessors reused by v2. Public copies retain the originals or adapt local bindings and identifiers. |
| Final3 | Project scheduling, qualification, campaign supervision, acceptance and progress tools in [unified_v2](../automation/unified_v2/). Publication excerpts narrow qualification and IOSv support. Templates, checks and offline reconstruction are distinguished in the [tool guide](tools.md). OpenCode, CML MCP and pyATS remain external. |
| Multimedia | Project formal-rc1 acquisition and accounting, reference scripts and evaluation-v2 preparation, dispatch and scoring come from the research multimedia-v1 tree. Publication helpers include the offline input check. The instrumented workload combines project build and fixture tools with upstream iperf3 context. |
| Monitoring | The local AMC VoIP QoS monitoring v2 project supplies the adapter, Compose, provisioning, rules, dashboard and demonstration runner. Guest control comes from the research Lab 05 live tools. The public edition adapts site bindings and credentials and adds reconstruction examples. |

Keep the full [iperf3 3.19.1 license and component notices](../workstream-b/tools/iperf3191-prefix20/LICENSE) with the patch, including the Regents/Lawrence Berkeley National Laboratory notice, disclaimer, non-endorsement conditions, cJSON and other component terms. Upstream archives, binaries and container layers are external. [Compose](../monitoring/compose.yaml) references separately distributed software including Grafana, Prometheus and exporters. Their licenses continue to apply independently.

## KI:connect and academic evidence

The controller reviewed the KI:connect Terms of Use and Privacy Policy, both version 2.0 dated 30 June 2025. On 29 December 2026 the controller confirmed the authoritative German wording of section 3 (Nutzungszweck). The non-binding English translation agrees with it.

> Sie bzw. er ist aber berechtigt, Links zu und Vervielfältigungen von Eingaben und Ausgaben des Dienstes an Dritte zu übermitteln, sofern diese Übermittlung rechtskonform erfolgt und zulässig ist.

This provides a favorable contractual basis for sharing links and copies of academic prompts and model outputs with third parties where lawful and permissible. Applicable service and provider conditions, privacy obligations and third-party rights still apply. The clause neither establishes copyright ownership nor authorizes sublicensing third-party material. Model reports and generated portions of mixed records remain outside CC BY 4.0, including in the local Explorer and supplements. The private hosted Explorer requires separate approval.

## CML and access details

Static review of [TOP-01, TOP-02, TOP-03 and VoIP-QoS-Analysis-v2](../topologies/README.md) found configuration text and image references only. All 21 nodes have empty pyATS login fields. No credentials, Cisco images, license files or other restricted software were identified. TOP-01's existing Cisco restrictions and EULA banners are retained as vendor notices outside the project grants. All four exports, including their scientific settings, are unchanged. Obtain licensed Cisco Modeling Labs and compatible device images separately under the applicable [Cisco terms](https://developer.cisco.com/docs/modeling-labs/cml-free/).

The author confirmed that the original credentials are generic and dedicated to the virtual lab. Public [examples](../monitoring/config-examples/) require private local values for SIP, SNMPv3, AMI and guest access. No running credentials were changed.

### VoIP image assignments

**Closed on 29 December 2026.** A read-only check reached the original CML controller. It reported the lab STARTED and all six nodes BOOTED. The image catalog contained all three intended definitions. Configured and operational values matched on all four affected nodes.

| Node | Image definition |
|---|---|
| R1-IOL and R2-IOL | `iol-xe-17-18-02` |
| SIP-C | `alpine-base-3-23-3-SIP-C` |
| desktop-0 | `alpine-desktop-3-23-3-desktop-0` |

The author reported that refreshing CML restored the icons. The earlier image warnings and DISCONNECTED-state modification errors are consistent with a transient interface or controller inconsistency. Their cause is unconfirmed. No current assignment problem was found. This check says nothing about protocol health or booting the public exports.

The [four implementation screenshots](../topologies/README.md) are author-supplied illustrations, including the refreshed VoIP view. Third-party graphical elements remain outside the project licenses.

## Audiovisual approval

The author completed repeated picture and audio privacy and rights reviews, confirmed the publication checklist and approved publication of the [supplementary demonstration](../demonstration/README.md). The original MP4 and its recorded digest are preserved. No additional automated audiovisual review or recording was performed. Approval covers publication of this recording only.
