"""Only topology bindings and historical baseline pins; keep ground truth out of MCP."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    lab_id: str
    nodes: dict
    baseline: str
    sha256: str


PROFILES = {
    "TOP-03": Profile("@AMC_TOP03@",
                      dict.fromkeys(("R1", "R2", "R3"), "ios") | dict.fromkeys(("HOST-HQ", "HOST-BR"), "linux"),
                      ".private/top03/fault-baseline.json", "7f0e9400ac074b023fdb12a0fbd8a229b18f72e9a7339262a2287b5b67403891"),
    "TOP-02": Profile("@AMC_TOP02@",
                      dict.fromkeys(("R1", "DSW1", "DSW2", "ASW1"), "ios") | {"CLIENT1": "linux"},
                      ".private/top02/fault-baseline.json", "872802abfdac9446fd448756b959db508e14ffddafdfa0ab4be2f08ac1f3083c"),
    "TOP-01": Profile("@AMC_TOP01@",
                      dict.fromkeys(("R1", "R2", "R3", "SW1", "SW2"), "ios"),
                      ".private/automation/ospf-baseline.json", "e67579f7f0e92e110571c03b5d514d95d51a15307138bc267de6d6231c631f86"),
}
