# VoIP QoS monitoring and demonstration

[Recording and viewing guide](../demonstration/README.md) · [CML configuration](../topologies/VoIP-QoS-Analysis-v2.yaml) · [Dashboard JSON](grafana-dashboard.json)

![VoIP traffic crosses two routers on a 125 kbps WAN. Isolated management links carry observations to Prometheus and Grafana. CML consoles control the demonstration.](architecture.svg)

## Architecture

Asterisk anchors voice between the local 1001 endpoint and SIP-C (1002). The demonstration adds forward UDP traffic from desktop-0 to SIP-C on the same conditioned link. [CML import notes](../topologies/README.md) describe the isolated management connector and WAN settings.

* **Collection.** Prometheus polls the routers through the SNMPv3 exporter and reads Asterisk call state through the AMI exporter. The independent [telemetry adapter](telemetry.py) opens three restricted SSH streams for the desktop sender log, the SIP-C receiver log and TShark fields decoded at SIP-C. It receives header fields without transferring a packet capture.
* **Display.** [Prometheus](prometheus.yml) collects the three measurement jobs every 3 s. The exporter self-check runs every 5 s. [Recording rules](wan.rules.yml) calculate WAN rates every 3 s. Grafana queries the [provisioned data source](grafana-datasource.yml) on the monitoring host.
* **Control.** [The runner](demo.py) checks link conditioning through the CML API, controls the two guests through CML SSH consoles and queries Prometheus for observations. Its [seven guest helpers](guest-control/) supply the environment, interpreter selection, console, workload and call controls plus their metrics and probe imports. Keep both files named `demo.py` in their respective directories. The obsolete Lab 05 collector is unused.

**Reconstruction status.** The recording used the original environment. The public configuration and guest examples have received static checks only. Independent import, boot, guest provisioning and end-to-end operation remain untested. Use an isolated replica with local credentials. The commands below are for that replica.

## Host configuration

1. Use a Linux host with Docker Compose v2, user systemd, OpenSSH, Bash, xdg-utils on graphical hosts and Python 3.11+ at /usr/bin/python3 for the adapter. Use compatible licensed CML images and the [isolated topology](../topologies/README.md). The four images in [compose.yaml](compose.yaml) are digest-pinned. Prometheus, exporters and Grafana use host networking with loopback listeners. Grafana allows anonymous viewing locally. Keep these ports local.
2. Create a private directory `~/.config/amc-voip-qos-v2` (0700). Copy the four host configuration files listed below from [config-examples](config-examples/) there, removing the .example suffix from controller.env.example, ssh_config.example, snmp-auth.yml.example and snmp-targets.json.example. Fill in the local values and protect them with mode 0600. Use [ami.secret.example](config-examples/ami.secret.example) to create a private `ami.secret` there with mode 0600. Replace the placeholder with only the local AMI password matching the PBX account. Create a dedicated SSH keypair there named telemetry_ed25519 and populate `known_hosts` with independently verified host keys. Do not copy any of this back into Git.
3. Set the CML API URL, new lab/link IDs, CML console credentials, verified SSH fingerprint (Paramiko SHA256 format), guest account and AMI address/user in controller.env. Use the WAN link between the two IOL routers. Keep TLS verification enabled. Set AMC_DEMO_PYTHON to the absolute path of a prepared interpreter with Paramiko 5.1.0 and virl2-client 2.11.0. Otherwise the fallback searches prepared uv environments. Use normal Python with assertions enabled.
4. Set the two SNMP targets to router management addresses. Keep the labels and `pilot_v3` auth name. The SNMP and AMI exporters run as your host UID. Prometheus runs as its image user. Verify that it can read the bind-mounted `snmp-targets.json`. If needed, grant that mapped user read access only to the non-secret target file. Keep credentials private.
5. Set both guest SSH aliases to their management hosts. Install the [forced command example](config-examples/guest-telemetry.sh.example) separately on each guest with the role set to `desktop` or `sipc`. Use the dedicated public key and verified host keys. The CML console fingerprint in controller.env is separate from the two guest host keys.

## Guest setup that YAML cannot capture

| Component | Required state in the replica |
|---|---|
| Management | Map the placeholder connector to an isolated local CML network. Allocate management addresses on R1/R2 Et0/2, desktop-0 eth1 and SIP-C eth0. Bring those interfaces up. Keep management traffic off the conditioned path. The stored router startup configuration shuts down Et0/2. Keep the two voice networks routed through the WAN. |
| Routers | Configure read-only SNMPv3 authPriv access restricted to the monitoring host. Match the user, algorithms and credentials in the local auth file. Expose system and IF-MIB including high-capacity octets, interface names and discards. Target labels must remain R1-IOL and R2-IOL. Check Et0/1 on R1 and Et0/0 on R2 against wan.rules.yml. |
| desktop-0 | Alpine desktop with 10.10.10.10/24 on eth0, gateway 10.10.10.1. Install Asterisk with PJSIP, the local PJSUA endpoint 1001, guest Python 3 and the lab call controller. Configure a restricted AMI reporting account on management TCP 5038. Permit only required local Asterisk console operations. |
| SIP-C | Alpine with 10.10.30.10/24 on eth1, gateway 10.10.30.1. Register PJSUA endpoint 1002 with Asterisk. Give the capture process access to eth1. Install TShark and its packet capture support locally. |
| Voice | The earlier build documents Asterisk 20.15.2 and PJSUA 2.16 as reconstruction references. The stopped export cannot verify package versions. Adapt [the SIP authentication example](config-examples/sip-auth.ini.example) privately on the PBX. Set distinct local passwords and configure each PJSUA client with its matching credentials. The extension numbers identify the experimental roles. Configure both PJSIP endpoints, UDP 5060, anchored media (direct_media=no), RTP UDP 10000–10100 on the PBX, PCMU payload 0 at 8 kHz, 20 ms frames, RTCP reports, automatic answer and fixed 440 Hz playback. Confirm about 50 packets/s. |
| Call ownership | The desktop console user must have a working `~/voip-lab/voip.py` accepting `call 1001 1002` and `hangup 1001`. Its profiles, process control, tone file, PBX dialplan and startup services live on guest disks. Check both PJSIP contacts show Avail and zero active channels. The helper confirms the bridge pair before hangup. |
| UDP | Both guests need iperf3 supporting JSON streaming, forced flushing, connection timeout, plus shell utilities including timeout, nohup, netstat, pidof, readlink and tail with -F. Allow TCP and UDP 5203 across the experiment path. The desktop sends 300-byte datagrams to SIP-C. The demo uses guest iperf3. Formal RC1 used the separately verified prefix20 build on both guests. |
| SSH adapter | Use the two aliases in ssh_config.example. Install a restricted forced command for the dedicated key, with no arbitrary shell, forwarding or PTY. The example dispatcher accepts only sender on desktop and receiver or capture on SIP-C. Use the workload owner for private JSONL access, restrict capture privileges and synchronize guest clocks. Start capture before SIP negotiation so TShark can recognize RTP. Verify the 15 decoded fields against telemetry.py. |

The supplied guest script is a reconstruction example derived from the adapter protocol. The adapter accepts live capture timestamps within 5 s of the host clock and workload start timestamps within 10 s. The guest script emits SOURCE_READY and follows rotated logs. Verify actual field delivery and log updates, since the handshake alone cannot prove successful decoding. Current guest disks, installed forced commands, Asterisk configuration and the exact installed voip.py were unavailable from the stopped YAML. Historical backups are not distributed. Recreate and validate these elements in a replica before claiming a live reproduction.

## Start and inspect the stack

From the repository root in a Bash shell, load the reviewed private configuration before invoking Compose. The launcher sets the host UID and GID. It starts the four pinned containers and a separate transient user service for the adapter.

```bash
cd monitoring
set -a
source "$HOME/.config/amc-voip-qos-v2/controller.env"
set +a
bash monitoring.sh start
systemctl --user status amc-v2-telemetry.service
```

Open [Prometheus targets](http://127.0.0.1:19090/targets) and [Grafana](http://127.0.0.1:13000/d/amc-voip-qos-v2?kiosk&from=now-3m&to=now). Check that the dashboard loads through the [file provider](grafana-provider.yml). Keep local anonymous viewing bound to loopback. Allow time for scrapes and rate windows to populate.

| Check before dialing | Expected condition |
|---|---|
| `up{job="pilot-router-snmp"}` | Two healthy targets with the correct interface counters |
| `asterisk_up` and guest state | AMI connected, both endpoints available, zero active channels and no iperf3 process |
| `pilot_rtp_source_up` and `pilot_udp_source_up` | Capture plus both log readers connected. Idle sources can have no samples. Check clock synchronization and field decoding separately. |

## Run the supplementary demonstration

Only on a ready replica, from the same directory and shell, run the top-level launcher once.

```bash
bash demo.sh
```

The runner checks both routers, AMI and the operational **125 kbps** link. It prints a dashboard URL and uses `xdg-open` on graphical hosts. It confirms the call, waits 30 s, sends 60 kbps UDP for 30 s and observes approximately 45 s of recovery. The [viewing guide](../demonstration/README.md) explains the three-minute display and five-second refresh. This demonstration contributes no scientific runs.

Inspect the printed workload summaries, measurement verdict and cleanup status. Exit code 2 indicates incomplete observations. If interrupted or a bridge cannot be identified, inspect Asterisk and both guests before retrying. The controller deliberately leaves an unrecognized bridge alone.

## Stop monitoring

After the call and workload have ended, use the same shell with the controller environment loaded.

```bash
bash monitoring.sh stop
```

This stops the adapter and containers. Compose retains the Grafana and Prometheus volumes. Stopping monitoring does not shut down the CML lab.

## Reading the dashboard

| Panel | Definition and limits |
|---|---|
| WAN load | Eight times the 15 s rate of high-capacity octets. Compare R1 Et0/1 egress with R2 Et0/0 ingress for the forward direction. These rates include other traffic. The 125 kbps line is the configured capacity. |
| Call state | AMI active calls and channels in the up state. Expect one established call and two answered channels during voice. |
| RTP arrivals | Forward PCMU packets observed at SIP-C over the most recent 3 s of arrivals, including duplicates. A 20 ms cadence corresponds to about 50 packets/s. |
| Jitter | Capture jitter smooths the absolute spacing difference between arrival times and RTP timestamps with weight 1/16. Both capture and RTCP jitter use the 8 kHz clock and display milliseconds. |
| Voice loss and sequence | RTCP fraction lost is the receiver’s report interval fraction multiplied by 100. A matching report can be held for 12 s while RTP remains fresh. Capture gaps use a 64-packet reordering horizon. Keep gaps, reordered packets and receiver loss separate. |
| UDP workload | The sender and receiver expose iperf3 payload bits/s from their own intervals. Samples expire after 7 s or clear on completion. The final receiver packet and loss counts can remain visible for 300 s. Compare durations before interpreting a lower rate. |
| Health | A scrape or SSH handshake confirms reachability. Missing samples are unavailable, never evidence of zero loss or instant recovery. |
