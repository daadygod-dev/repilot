"""VLAN and trunk planning."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..errors import Finding, Severity


@dataclass(frozen=True)
class Vlan:
    vlan_id: int
    name: str
    purpose: str = ""
    segment_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class TrunkEnd:
    interface_id: str
    encapsulation: str = "dot1q"
    native_vlan: int | None = None
    allowed_vlans: tuple[int, ...] = ()


@dataclass(frozen=True)
class TrunkPolicy:
    link_id: str
    a: TrunkEnd
    b: TrunkEnd


@dataclass
class VlanPlan:
    vlans: dict[int, Vlan] = field(default_factory=dict)
    access_assignments: list[tuple[str, str, int]] = field(default_factory=list)
    trunk_interfaces: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    @property
    def vlan_ids(self) -> set[int]:
        return set(self.vlans)


def build_vlan_plan(segments: list[dict], interfaces: list[dict]) -> VlanPlan:
    plan = VlanPlan()
    for segment in segments:
        vlan_id = segment.get("vlan_id")
        if vlan_id is None:
            continue
        if not 1 <= int(vlan_id) <= 4094:
            plan.findings.append(
                Finding("VLAN_ID_INVALID", Severity.ERROR, f"VLAN ID {vlan_id} is outside 1-4094", details={"segment": segment.get("id")})
            )
            continue
        name = segment.get("name") or f"vlan-{vlan_id}"
        existing = plan.vlans.get(int(vlan_id))
        if existing and existing.name != name:
            plan.findings.append(
                Finding(
                    "VLAN_NAME_CONFLICT",
                    Severity.WARNING,
                    f"VLAN {vlan_id} has conflicting names {existing.name!r} and {name!r}",
                    details={"vlan_id": vlan_id},
                )
            )
            plan.vlans[int(vlan_id)] = Vlan(int(vlan_id), existing.name, existing.purpose, existing.segment_ids + (segment.get("id"),))
        elif existing:
            plan.vlans[int(vlan_id)] = Vlan(int(vlan_id), existing.name, existing.purpose, existing.segment_ids + (segment.get("id"),))
        else:
            plan.vlans[int(vlan_id)] = Vlan(int(vlan_id), name, segment.get("kind", ""), (segment.get("id"),))

    for interface in interfaces:
        mode = interface.get("mode")
        if mode == "access":
            vlan_id = interface.get("vlan_id")
            if vlan_id is None:
                plan.findings.append(
                    Finding("VLAN_ACCESS_MISSING", Severity.ERROR, f"Access interface {interface.get('id')} has no VLAN")
                )
            elif int(vlan_id) not in plan.vlans:
                plan.findings.append(
                    Finding(
                        "VLAN_ACCESS_UNKNOWN",
                        Severity.ERROR,
                        f"Access interface {interface.get('id')} references undeclared VLAN {vlan_id}",
                    )
                )
            else:
                plan.access_assignments.append((interface.get("device_id", ""), interface.get("id", ""), int(vlan_id)))
        elif mode == "trunk":
            plan.trunk_interfaces.append(interface.get("id", ""))
    return plan


def validate_trunk_policies(trunks: list[TrunkPolicy], vlan_ids: set[int], supported_encapsulations: tuple[str, ...] = ("dot1q",)) -> list[Finding]:
    findings: list[Finding] = []
    for trunk in trunks:
        if trunk.a.interface_id == trunk.b.interface_id:
            findings.append(Finding("TRUNK_SAME_INTERFACE", Severity.ERROR, f"Trunk {trunk.link_id} uses the same interface at both ends"))
        for end in (trunk.a, trunk.b):
            if end.encapsulation not in supported_encapsulations:
                findings.append(
                    Finding("TRUNK_ENCAP_UNSUPPORTED", Severity.ERROR, f"Trunk {trunk.link_id}: encapsulation {end.encapsulation!r} is not supported", details={"interface": end.interface_id})
                )
            if not end.allowed_vlans:
                findings.append(
                    Finding("TRUNK_ALLOWED_EMPTY", Severity.WARNING, f"Trunk {trunk.link_id}: {end.interface_id} allows all VLANs implicitly")
                )
            for vlan_id in end.allowed_vlans:
                if vlan_id not in vlan_ids:
                    findings.append(
                        Finding("TRUNK_UNKNOWN_VLAN", Severity.ERROR, f"Trunk {trunk.link_id}: allowed VLAN {vlan_id} is not declared")
                    )
            if end.native_vlan is not None and end.allowed_vlans and end.native_vlan not in end.allowed_vlans:
                findings.append(
                    Finding("TRUNK_NATIVE_NOT_ALLOWED", Severity.ERROR, f"Trunk {trunk.link_id}: native VLAN {end.native_vlan} is not allowed on {end.interface_id}")
                )
        if trunk.a.encapsulation != trunk.b.encapsulation:
            findings.append(
                Finding("TRUNK_ENCAP_MISMATCH", Severity.ERROR, f"Trunk {trunk.link_id}: encapsulation mismatch {trunk.a.encapsulation} vs {trunk.b.encapsulation}")
            )
        if trunk.a.native_vlan != trunk.b.native_vlan:
            findings.append(
                Finding("TRUNK_NATIVE_MISMATCH", Severity.ERROR, f"Trunk {trunk.link_id}: native VLAN mismatch {trunk.a.native_vlan} vs {trunk.b.native_vlan}")
            )
    return findings
