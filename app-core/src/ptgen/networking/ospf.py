"""OSPF planning and consistency checks."""
from __future__ import annotations

import ipaddress
from collections import defaultdict, deque
from dataclasses import dataclass

from ..errors import Finding, Severity


@dataclass(frozen=True)
class OspfProcess:
    process_id: int
    device_id: str
    router_id: str
    areas: tuple[str, ...] = ()
    passive_interface_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class OspfInterface:
    interface_id: str
    device_id: str
    area: str
    ipv4_address: str | None = None
    prefix_length: int | None = None


def validate_router_ids(processes: list[OspfProcess]) -> list[Finding]:
    findings: list[Finding] = []
    owners: dict[str, str] = {}
    for process in processes:
        try:
            address = ipaddress.ip_address(process.router_id)
            if address.version != 4:
                raise ValueError("not IPv4")
        except ValueError:
            findings.append(
                Finding("OSPF_ROUTER_ID_INVALID", Severity.ERROR, f"{process.device_id}: invalid router ID {process.router_id!r}")
            )
            continue
        if process.router_id == "0.0.0.0":
            findings.append(Finding("OSPF_ROUTER_ID_INVALID", Severity.ERROR, f"{process.device_id}: router ID cannot be 0.0.0.0"))
        if process.router_id in owners:
            findings.append(
                Finding(
                    "OSPF_ROUTER_ID_DUPLICATE",
                    Severity.ERROR,
                    f"Router ID {process.router_id} is used by {owners[process.router_id]} and {process.device_id}",
                )
            )
        else:
            owners[process.router_id] = process.device_id
    return findings


def _abr_path_exists(area: str, backbone: str, area_devices: dict[str, set[str]], device_areas: dict[str, set[str]]) -> bool:
    if area == backbone:
        return True
    queue = deque([area])
    seen = {area}
    while queue:
        current = queue.popleft()
        for device in area_devices.get(current, set()):
            for neighbor_area in device_areas.get(device, set()):
                if neighbor_area == backbone:
                    return True
                if neighbor_area not in seen:
                    seen.add(neighbor_area)
                    queue.append(neighbor_area)
    return False


def validate_area_consistency(
    processes: list[OspfProcess],
    interfaces: list[OspfInterface] | None,
    adjacencies: tuple[tuple[str, str], ...] = (),
) -> list[Finding]:
    findings: list[Finding] = []
    for process in processes:
        if len(set(process.areas)) != len(process.areas):
            findings.append(Finding("OSPF_AREA_DUPLICATE", Severity.WARNING, f"{process.device_id}: duplicate area entries {process.areas}"))
    if interfaces is None:
        findings.append(
            Finding("OSPF_AREA_UNCHECKED", Severity.SKIP, "Interface-to-area mapping was not supplied; area consistency not evaluated")
        )
        return findings

    area_by_interface = {interface.interface_id: interface.area for interface in interfaces}
    device_by_interface = {interface.interface_id: interface.device_id for interface in interfaces}
    for first, second in adjacencies:
        area_a = area_by_interface.get(first)
        area_b = area_by_interface.get(second)
        if area_a is None or area_b is None:
            findings.append(Finding("OSPF_ADJACENCY_UNKNOWN", Severity.WARNING, f"Adjacency {first}-{second} references an interface without an area"))
        elif area_a != area_b:
            findings.append(
                Finding("OSPF_AREA_MISMATCH", Severity.ERROR, f"Adjacency {first}-{second} has mismatched areas {area_a} vs {area_b}")
            )

    area_devices: dict[str, set[str]] = defaultdict(set)
    device_areas: dict[str, set[str]] = defaultdict(set)
    for interface in interfaces:
        area_devices[interface.area].add(interface.device_id)
        device_areas[interface.device_id].add(interface.area)
    backbone = "0"
    for area in sorted(area_devices):
        if area == backbone:
            continue
        if not _abr_path_exists(area, backbone, area_devices, device_areas):
            findings.append(
                Finding("OSPF_AREA_NO_BACKBONE_PATH", Severity.ERROR, f"Area {area} has no ABR path to area 0")
            )
    return findings


def plan_network_statements(interfaces: list[OspfInterface]) -> list[dict]:
    statements = []
    for interface in interfaces:
        if not interface.ipv4_address or interface.prefix_length is None:
            continue
        try:
            network = ipaddress.ip_interface(f"{interface.ipv4_address}/{interface.prefix_length}").network
        except ValueError:
            continue
        statements.append(
            {
                "interface_id": interface.interface_id,
                "area": interface.area,
                "network": str(network.network_address),
                "wildcard": str(network.hostmask),
                "command": f"network {network.network_address} {network.hostmask} area {interface.area}",
            }
        )
    return statements
