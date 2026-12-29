# Experimental tools and dependencies

The [manifest](../publication-manifest.csv) records original and public digests. Source names in the manifest can identify archival inputs even when the file itself is unavailable here. Only the [offline entry point](../reproduce.py) is needed to reproduce the published numbers.

## Final3 Unified v2.0

| Function | Available here | Requirements for independent execution |
|---|---|---|
| Scheduling and acceptance | [Public schedule reconstruction](../workstream-a/tools/schedule.py) orders each block from the seed and reconciles accepted slot IDs, postflight completeness and recorded scope anomalies. | A controller must maintain dispatch state, retry ordinals and holds, isolate sessions and reconcile preflight and postflight evidence. See [the design](../workstream-a/methodology/README.md). |
| Diagnostic session | [Original prompt and substitution procedure](../workstream-a/prompt-and-scoring/README.md) and [offline evidence verifier](../workstream-a/prompt-and-scoring/verify.py). | OpenCode 1.19.3, a qualified deployment and CML MCP 0.40.0 with pyATS and Genie. Enforce assigned-lab scope, read-only inspection, bounded commands, tool audit and a separate control workspace. Prompt instructions alone cannot enforce these controls. |
| Integrity | [Static exports and baseline metadata](../topologies/README.md) and [dispatch observations](../workstream-a/results/dispatches.csv). | Establish new lab identities, wiring, fault predicates, readiness and capture checks. Archive prompts, session exports and tool evidence. The public records cannot repeat the original live probes. |
| Analysis | [Public calculation script](../scripts/reproduce.py) and [published decisions](../workstream-a/prompt-and-scoring/adjudications.csv). | Frozen decisions are specific to the accepted reports. |

### Source implementation

[Final3](../automation/unified_v2/final3.py) binds the three-model design to [campaign state and retries](../automation/unified_v2/final_campaign.py), service supervision and progress accounting. [The runner](../automation/unified_v2/run.py) stages the OpenCode sandbox and joins session evidence. [Controller](../automation/unified_v2/controller.py) and [guard](../automation/unified_v2/session_guard.py) use the inherited [Unified](../automation/unified/), [TOP-02](../automation/top02/) and [TOP-03](../automation/top03/) modules, IOL plan, legacy shell restrictions, CLI audit and [execution guard](../automation/cml_exec_guard.py). The old Unified prompt is an input to the inherited source hash. The actual diagnostic prompt comes from the [verified supplement](../workstream-a/prompt-and-scoring/diagnostic-v2.0.md).

The three qualification files retain only the sandbox functions. The Sol module supplies the IOL lifecycle and atomic writes. Only the historical source projection remains from IOSv. Other platform branches in shared modules are unsupported. The archive IDs marked `ARCHIVE_` are pseudonyms. Source and baseline pins document the original execution. Changes to paths, IDs and code invalidate them for a new campaign.

In a **separate private replica** on Linux, provide user systemd, Bubblewrap, Bash, GNU utilities, OpenCode 1.19.3 and a prepared uv cache with CML MCP 0.40.0, pyATS, Genie, virl2-client, PyYAML and compatible MCP/FastMCP packages. The worker uses offline uvx. Keep the model workspace isolated from scoring, controller files and unrelated credentials.

1. Supply [CML settings](../automation/cml.env.example) in a private, mode 0600 Bash file at `~/.config/cml-mcp/credentials`. Require local pyATS login values, an appropriate enable password and trusted TLS. Replace the literal tokens `@AMC_TOP01@`, `@AMC_TOP02@` and `@AMC_TOP03@` throughout the replica automation tree with locally assigned lab UUIDs before creating any pins. Static bindings also work inside the isolated guard.
2. Materialize [the project MCP template](../automation/opencode.json.example) as root `opencode.json`, expanding `@HOME@` to the local absolute home. The runner checks the launcher path and substitutes its guarded command. Supply a private global OpenCode profile and a qualified [provider profile](../automation/providers.json.example) under `automation/unified_v2/providers-january-iol-final3/opencode/opencode.json`. The template is illustrative and requires a local compatible adapter and endpoint.
3. For the controller schedule, use the [published block order](../workstream-a/methodology/schedule.json) with the full deployment mapping from `final3.MODELS` in place of display names. The controller expects `analysis/final_campaign/randomized-schedule-final3.json`. The inherited qualification comparison also references prior profiles, a four-model schedule and private controls. Those records do not extend the final population.
4. Before independent execution, qualify the replica and bind fresh baselines, schedules, model receipts, service identity, journal paths and approval gates. The original controller explicitly verifies earlier qualification and incident records. Those checks cannot pass on this release alone. Historical exception approvals never apply to new attempts.

## Multimedia Diagnosis v1.0

* **Acquisition.** The [monitoring runner and seven guest helpers](../monitoring/README.md) cover calls, traffic and console access. [Telemetry](../monitoring/telemetry.py) handles media and UDP observations. The runner presents a demonstration. The formal [RC1 acquisition](../workstream-b/methodology/acquisition.md) used 15 s idle, 30 s voice, 30 s competition and 120 s recovery at each of 20, 60 and 100 kbps in order. Retain the [SNMP thresholds](../workstream-b/methodology/SNMP.md), timing, workload exits and completeness gates for a replica.
* **Instrumented iperf3.** The [prefix20 directory](../workstream-b/tools/iperf3191-prefix20/) preserves the original patch, pinned tarball digest, license, build scripts, C fixture and validation scripts. In a separate writable copy with the matching upstream archive and the [recorded Linux toolchain](reconstruction.md), the optional sequence is below. Use fresh output directories. These commands compile programs and exercise fixtures. They are outside the offline numerical test.

```bash
sha256sum -c SOURCE.sha256
bash build.sh
bash fixtures.sh
bash check.sh
bash build.sh second
bash fixtures.sh second
python3 -B verify-builds.py artifacts second
```

* **Telemetry and accounting.** The original [readback parser](../workstream-b/tools/reference/readback.py) and [measurement code](../workstream-b/tools/reference/measure.py) process the visible records. The publication [input checker](../workstream-b/tools/inputs.py) compares native intervals with visible intervals and reconciles 300-byte payload totals, sender count N, receiver sequence high-water mark H, received count R, gaps L and terminal positions T. Here H = R + L and N = H + T. The counts cannot establish duplicate or late arrivals independently. UDP gaps and RTCP voice loss are separate measures.
* **Evaluation.** The input checker joins the [schedule](../workstream-b/methodology/schedule.csv) to report slots and concatenates the exact prompt and evidence bytes. The numerical analysis compares the published reader and controller cells with the Explorer tables and regenerates the reference calculations. For new reports follow the [single-message protocol](../workstream-b/methodology/README.md) and conduct new readings.

### Formal acquisition and evaluation source

* [RC1](../workstream-b/tools/formal-rc1/) includes the acquisition wrapper, guest staging, passive listener check, bounded supervisor, export and analysis, completeness and technical gates, native accounting and final decision overlay. The wrapper uses the existing seven [guest controls](../monitoring/guest-control/). Configure the [monitoring environment](../monitoring/README.md) with the replica lab and WAN IDs and guest console login. RC1 now reads local guest settings instead of extracting passwords from node configurations. Both guests need a compatible login. Keep `AMC_RC1_PREFLIGHT` set to the absolute path of an independently approved setup JSON with tx_hash, rx_hash, config, condition and nodes. Preserve the controller lock and local Prometheus endpoint.
* In the replica RC1 working directory, populate `freeze/` with the qualified iperf3-prefix20 executable, [prompt](../workstream-b/inputs/prompt.txt) and [schedule](../workstream-b/methodology/schedule.csv). Create a separate protocol checksum list for the replica. [Evidence preparation](../workstream-b/tools/formal-rc1/scripts/reproduce.py) needs new private capture logs and cleanup receipts. Its module search path must include the RC1 working directory and sibling `../reference` for the shared parser and calculations. The visible-record verifier and independent crosscheck also require raw records.
* [Evaluation v2](../workstream-b/tools/evaluation-v2/) preserves catalogue, preparation, request, acceptance, audit, blind ordering and packet logic. Its working directory is adjacent to RC1. Supply separate release, proxy, configuration and input checksum lists, a local catalogue and authorized readiness evidence. `AMC_QUALIFICATION_DIR` identifies the private probe directory with HOLD.sha256 and private/readiness. The original hold digest and receipt checks remain in place. A new protocol must establish its own pins before use. The prior evaluation campaign and private review packets are excluded.

### Provider and offline tests

The shared [THKI proxy](../transport/thki_proxy.py) uses Requests and listens on loopback port 8765. Supply [provider settings](../transport/provider.env.example) externally. Use a trusted HTTPS hostname without scheme or path, the catalogue owner and a locally issued key. The adapter assumes the original API paths under `/api/v1`. The Final3 service reads `~/.config/thki-proxy/environment`. Keep credentials outside the checkout. The evaluation client sends M directly and S, L and O through the loopback proxy. No live service is needed to run tests.

On Linux with Python 3.11+ and Requests installed, run the following from the root with temporary storage in a private directory. The [tests](../tests/) exercise policies, fixture projections, quota handling, diagnostic disposition, mock proxy payloads and synthetic UDP accounting. The standard-library numerical workflow has no Requests dependency.

```bash
python3 -I -B -m unittest discover -s tests
```

All campaign scripts are supplied for inspection and reconstruction. The [reviewer command](../REPRODUCIBILITY.md) never starts them. Use a separate controlled workspace for new data. No launch, boot, provider qualification or complete guest installation was validated during packaging.
