"""TOP-01 controller worker; use the existing validation lifecycle and guard."""

import asyncio
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / "scripts")]
import integrity
from unified import controller
from unified.top01_iol import profile


NODES = dict.fromkeys(("R1", "R2", "R3"), "iol-xe") | dict.fromkeys(("SW1", "SW2"), "ioll2-xe")
PORTS = ("Ethernet0/1", "Ethernet0/2")
TRANSIT = {
    ("R1", "Ethernet0/2"): ((10, 40), 0, False),
    ("R2", "Ethernet0/1"): ((20, 80), 0, False),
    ("R2", "Ethernet0/2"): ((10, 40), 1, False),
    ("R3", "Ethernet0/1"): ((10, 40), 0, True),
}


def ospf_observation(text):
    timers = re.search(r"Timer intervals configured, Hello (\d+), Dead (\d+)", text)
    area = re.search(r"Internet Address [^\n]+, Area (\d+)\b", text)
    if not timers or not area:
        raise ValueError("TOP-01: missing OSPF interface detail")
    return tuple(map(int, timers.groups())), int(area[1]), "No Hellos (Passive interface)" in text


def predicates(read):
    ospf = {f"{node}:{port}": ospf_observation(read(node, f"show ip ospf interface {port}"))
            for node, port in TRANSIT}
    mtu = {}
    for node in ("R1", "R2", "R3"):
        for port in PORTS:
            text = read(node, f"show ip interface {port}")
            match = re.search(r"\bMTU is (\d+) bytes\b", text)
            if not match:
                raise ValueError("TOP-01: missing effective IP MTU observation")
            mtu[f"{node}:{port}"] = int(match[1])
    config = read("R1", "show running-config interface Ethernet0/2")
    if not re.search(r"(?m)^interface Ethernet0/2\s*$", config) or not config.rstrip().endswith("\nend"):
        raise ValueError("TOP-01: incomplete R1 transit interface configuration")
    no_override = not re.search(r"(?m)^\s*ip mtu\b", config)
    expected = {f"{node}:{port}": value for (node, port), value in TRANSIT.items()}
    # Use JSON-native values for exact comparison with the pinned receipt.
    details = {"ospf_transit": {k: {"hello": v[0][0], "dead": v[0][1], "area": v[1], "passive": v[2]}
                               for k, v in ospf.items()},
               "ip_mtu_bytes": mtu, "r1_transit_no_ip_mtu_override": no_override}
    return details, ospf == expected and set(mtu.values()) == {1500} and no_override


def collect():
    import yaml
    from virl2_client import ClientLibrary
    from virl2_client.models.cl_pyats import ClPyats

    plan = json.loads(profile.PLAN.read_bytes())
    url, user, password = (os.environ[key] for key in ("CML_URL", "CML_USERNAME", "CML_PASSWORD"))
    ssl_verify = os.getenv("CML_VERIFY_SSL", "true").lower() in {"true", "1", "yes"}
    lab = ClientLibrary(url, user, password, ssl_verify=ssl_verify).join_existing_lab(profile.LAB_ID)
    if lab.id != profile.LAB_ID or lab.title != "TOP-01":
        raise ValueError("TOP-01: unexpected live lab identity")
    top = lab.download()
    if {n["label"]: n["node_definition"] for n in yaml.safe_load(top)["nodes"]} != NODES:
        raise ValueError("TOP-01: approved IOL/IOL-L2 inventory does not match")
    pyats = ClPyats(lab)
    try:
        pyats.sync_testbed(user, password)
        for device in pyats._testbed.devices.values():
            if device.name != "terminal_server":
                device.credentials.default.username = os.environ["PYATS_USERNAME"]
                device.credentials.default.password = os.environ["PYATS_PASSWORD"]
                device.credentials.enable.password = os.getenv("PYATS_AUTH_PASS") or device.credentials.default.password
        integrity.LAB_TITLE = "TOP-01"  # isolated controller worker only
        observed = integrity.collect(plan, lab, pyats, yaml.safe_load)
        observed["predicates"], observed["predicates_pass"] = predicates(
            lambda node, command: integrity.read_probe(pyats, node, command, None))
        return observed
    finally:
        pyats.cleanup()


async def snapshot(title):
    if title != "TOP-01":
        raise ValueError("IOL worker is scoped to TOP-01")
    return await asyncio.to_thread(collect)


if __name__ == "__main__":
    try:
        action, title, *args = sys.argv[1:]
        if title != "TOP-01" or action not in {"snapshot", "validate"}:
            raise ValueError("IOL worker supports only TOP-01 snapshot and validation")
        controller.snapshot = snapshot  # reuse the stock pre/post, native CLI and capture sequence
        print(json.dumps(asyncio.run(controller.main(action, title, Path(args[0]) if args else None))))
    except Exception as error:
        print(f"ValueError: {error}" if type(error) is ValueError else type(error).__name__, file=sys.stderr)
        sys.exit(1)
