"""Controller-side TOP-03 topology and essential integrity observations."""

import re

from diagnostic_policy import LAB_ID
from top02.profile import audit, checked, projection as top02_projection


TITLE = "TOP-03-Dual-Stack-IPv4/IPv6-Enterprise-WAN"
SCENARIO = "TOP-03-Dual-Stack-WAN"
NODES = {"R1": "iol-xe", "R2": "iol-xe", "R3": "iol-xe", "HOST-HQ": "alpine", "HOST-BR": "alpine"}
LINKS = {frozenset(((a, x), (b, y))) for a, x, b, y in (
    ("R1", "Ethernet0/0", "HOST-HQ", "eth0"), ("R2", "Ethernet0/0", "HOST-BR", "eth0"),
    ("R1", "Ethernet0/1", "R2", "Ethernet0/1"), ("R1", "Ethernet0/2", "R3", "Ethernet0/1"),
    ("R2", "Ethernet0/2", "R3", "Ethernet0/2"),
)}
PROBES = {
    "R1": {"show running-config": "config", "show ipv6 ospf neighbor": "neighbors"},
    "R2": {"show running-config": "config", "show ipv6 ospf neighbor": "neighbors"},
    "R3": {"show running-config": "config"},
    **{host: {"ip addr show dev eth0": "address", "ip route show default": "gateway4",
              "ip -6 route show default": "gateway6"} for host in ("HOST-HQ", "HOST-BR")},
}


def projection(kind, output):
    if kind == "config":
        return top02_projection(kind, output)
    checked(output, isinstance(output, str) and not re.search(
        r"--More--|%\s*(?:Invalid|Incomplete|Ambiguous|Unrecognized)|Permission denied|not found", output, re.I),
        "rejected or incomplete CLI output")
    if kind == "neighbors":
        checked(output, "Neighbor ID" in output and "Interface ID" in output, "OSPFv3 header missing")
        return sorted(re.findall(r"^\s*([\d.]+)\s+\d+\s+(\w+)/\S+\s+\S+\s+\d+\s+(Ethernet\S+)", output, re.M))
    if kind == "address":
        rows = re.findall(r"^\s*(inet6?)\s+(\S+)\s+([^\r\n]*)", output, re.M)
        selected = sorted((family, address.lower()) for family, address, rest in rows
                          if "scope global" in rest and "dynamic" not in rest.split())
        return checked(selected, {family for family, _ in selected} == {"inet", "inet6"}, "static addresses missing")
    gateways = sorted(re.findall(r"^default via (\S+) dev eth0\b", output, re.M))
    return checked(gateways, bool(gateways), "default gateway missing")


def stanza(config, name):
    if name not in config:
        return set()
    body = set()
    for line in config[config.index(name) + 1:]:
        if not line.startswith(" "):
            break
        body.add(line.strip())
    return body


def fault_predicates(values):
    r1, r2 = values["R1:config"], values["R2:config"]
    return all((
        "ipv6 ospf 1 area 0" in stanza(r1, "interface Ethernet0/1"),
        "ipv6 ospf 1 area 1" in stanza(r2, "interface Ethernet0/1"),
        values["R1:neighbors"] == values["R2:neighbors"] == [("3.3.3.3", "FULL", "Ethernet0/2")],
        "ipv6 traffic-filter BRANCH-FILTER out" in stanza(r2, "interface Ethernet0/0"),
        stanza(r2, "ipv6 access-list BRANCH-FILTER") == {
            "sequence 10 deny ipv6 2001:DB8:10::/64 2001:DB8:20::/64", "sequence 20 permit ipv6 any any",
        },
    ))
