"""Device, interface, link, and segment objects built from IR."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..errors import Finding, Severity, TopologyError

SUPPORTED_ROLES = {
    "router",
    "switch",
    "multilayer_switch",
    "pc",
    "laptop",
    "server",
    "access_point",
    "wireless_router",
}


@dataclass
class Interface:
    id: str
    name: str
    media: str
    mode: str
    ipv4: dict[str, Any] | None
    vlan_id: int | None
    connected_link_id: str | None
    module_id: str | None
    compatibility_status: str
    device_id: str

    @property
    def ipv4_address(self) -> str | None:
        return (self.ipv4 or {}).get("address")

    @property
    def prefix_length(self) -> int | None:
        return (self.ipv4 or {}).get("prefix_length")

    def is_connected(self) -> bool:
        return self.connected_link_id is not None


@dataclass
class Device:
    id: str
    site_id: str | None
    catalogue_id: str
    display_name: str
    role: str
    model_name: str | None
    interfaces: dict[str, Interface] = field(default_factory=dict)

    def interface(self, interface_id: str) -> Interface | None:
        return self.interfaces.get(interface_id)

    def interface_by_name(self, name: str) -> Interface | None:
        for interface in self.interfaces.values():
            if interface.name == name:
                return interface
        return None


@dataclass(frozen=True)
class Link:
    id: str
    a_device: str
    a_interface: str
    b_device: str
    b_interface: str
    media: str
    link_type: str

    def other(self, device_id: str) -> "tuple[str, str] | None":
        if device_id == self.a_device:
            return self.b_device, self.b_interface
        if device_id == self.b_device:
            return self.a_device, self.a_interface
        return None

    def interface_for(self, device_id: str) -> str | None:
        if device_id == self.a_device:
            return self.a_interface
        if device_id == self.b_device:
            return self.b_interface
        return None


@dataclass(frozen=True)
class Segment:
    id: str
    name: str
    kind: str
    vlan_id: int | None
    ipv4_prefix: str | None
    ipv4_gateway: str | None


@dataclass
class Topology:
    generation_id: str
    target_packet_tracer_version: str
    devices: dict[str, Device] = field(default_factory=dict)
    links: dict[str, Link] = field(default_factory=dict)
    segments: dict[str, Segment] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    @classmethod
    def from_ir(cls, ir: dict[str, Any]) -> "Topology":
        topology = cls(
            generation_id=str(ir.get("generation_id", "")),
            target_packet_tracer_version=str((ir.get("target") or {}).get("packet_tracer_version", "")),
        )
        for raw in ir.get("devices") or []:
            device = Device(
                id=raw["id"],
                site_id=raw.get("site_id"),
                catalogue_id=raw.get("catalogue_id", ""),
                display_name=raw.get("display_name", raw["id"]),
                role=raw.get("role", "other"),
                model_name=raw.get("model_name"),
            )
            for item in raw.get("interfaces") or []:
                interface = Interface(
                    id=item["id"],
                    name=item["name"],
                    media=item.get("media", ""),
                    mode=item.get("mode", "unused"),
                    ipv4=item.get("ipv4"),
                    vlan_id=item.get("vlan_id"),
                    connected_link_id=item.get("connected_link_id"),
                    module_id=item.get("module_id"),
                    compatibility_status=item.get("compatibility_status", "unknown"),
                    device_id=device.id,
                )
                if interface.id in device.interfaces:
                    topology.findings.append(
                        Finding("TOPO_DUPLICATE_INTERFACE", Severity.ERROR, f"Duplicate interface {interface.id}", f"/devices/{device.id}")
                    )
                device.interfaces[interface.id] = interface
            if device.id in topology.devices:
                topology.findings.append(
                    Finding("TOPO_DUPLICATE_DEVICE", Severity.ERROR, f"Duplicate device {device.id}", "/devices")
                )
            topology.devices[device.id] = device
        for raw in ir.get("links") or []:
            link = Link(
                id=raw["id"],
                a_device=raw["a_device"],
                a_interface=raw["a_interface"],
                b_device=raw["b_device"],
                b_interface=raw["b_interface"],
                media=raw.get("media", ""),
                link_type=raw.get("link_type", "other"),
            )
            if link.id in topology.links:
                topology.findings.append(
                    Finding("TOPO_DUPLICATE_LINK", Severity.ERROR, f"Duplicate link {link.id}", "/links")
                )
            topology.links[link.id] = link
        for raw in ir.get("segments") or []:
            segment = Segment(
                id=raw["id"],
                name=raw.get("name", raw["id"]),
                kind=raw.get("kind", "other"),
                vlan_id=raw.get("vlan_id"),
                ipv4_prefix=raw.get("ipv4_prefix"),
                ipv4_gateway=raw.get("ipv4_gateway"),
            )
            topology.segments[segment.id] = segment
        return topology

    def require_device(self, device_id: str) -> Device:
        device = self.devices.get(device_id)
        if device is None:
            raise TopologyError("TOPO_UNKNOWN_DEVICE", f"Unknown device {device_id}", f"/devices/{device_id}")
        return device

    def require_interface(self, device_id: str, interface_id: str) -> Interface:
        device = self.require_device(device_id)
        interface = device.interface(interface_id)
        if interface is None:
            raise TopologyError(
                "TOPO_UNKNOWN_INTERFACE",
                f"Device {device_id} has no interface {interface_id}",
                f"/devices/{device_id}/interfaces/{interface_id}",
            )
        return interface
