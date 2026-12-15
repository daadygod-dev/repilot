"""Device-specific configuration intents.

Intents are provider-independent descriptions of a configuration change.
They are not emitted until the capability gate approves them.
"""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from ..topology.model import Device


@dataclass(frozen=True)
class ConfigIntent:
    key: str
    capability: str
    lines: tuple[str, ...]
    source_object: str
    kind: str = "cli"  # cli | setting | plan
    disclosure: str | None = None


def _netmask(prefix_length: int) -> str:
    return str(ipaddress.IPv4Network((0, prefix_length)).netmask)


def _vlan_name(ir: dict, vlan_id: int) -> str:
    for segment in ir.get("segments") or []:
        if segment.get("vlan_id") == vlan_id:
            return segment.get("name") or f"vlan-{vlan_id}"
    return f"vlan-{vlan_id}"


def device_intents(device: Device, ir: dict) -> list[ConfigIntent]:
    intents: list[ConfigIntent] = []
    intents.append(
        ConfigIntent(
            key="base.hostname",
            capability="base.hostname",
            lines=(f"hostname {device.display_name}",),
            source_object=f"device:{device.id}",
        )
    )

    vlans_used = sorted({interface.vlan_id for interface in device.interfaces.values() if interface.vlan_id is not None})
    for vlan_id in vlans_used:
        intents.append(
            ConfigIntent(
                key="switching.vlan",
                capability="switching.vlan",
                lines=(f"vlan {vlan_id}", f" name {_vlan_name(ir, vlan_id)}"),
                source_object=f"vlan:{vlan_id}",
            )
        )

    for interface in device.interfaces.values():
        intents.append(
            ConfigIntent(
                key="interface.base",
                capability="interface.base",
                lines=(f"interface {interface.name}",),
                source_object=f"interface:{interface.id}",
            )
        )
        if interface.ipv4:
            intents.append(
                ConfigIntent(
                    key="interface.ipv4",
                    capability="interface.ipv4",
                    lines=(
                        f"ip address {interface.ipv4['address']} {_netmask(interface.ipv4['prefix_length'])}",
                    ),
                    source_object=f"interface:{interface.id}",
                )
            )
        if interface.mode == "access" and interface.vlan_id is not None:
            intents.append(
                ConfigIntent(
                    key="switching.access_vlan",
                    capability="switching.vlan",
                    lines=("switchport mode access", f"switchport access vlan {interface.vlan_id}"),
                    source_object=f"interface:{interface.id}",
                )
            )
        if interface.mode == "trunk":
            intents.append(
                ConfigIntent(
                    key="switching.trunk",
                    capability="switching.trunk",
                    lines=("switchport mode trunk",),
                    source_object=f"interface:{interface.id}",
                    disclosure="Allowed/native VLAN policy is not present in the IR and was not generated.",
                )
            )

    services = ir.get("services") or {}
    routing = services.get("routing") or {}

    for route in routing.get("static_routes") or []:
        if route.get("device_id") != device.id:
            continue
        try:
            network = ipaddress.ip_network(route["destination"], strict=True)
            mask = str(network.netmask)
        except (ValueError, TypeError):
            mask = "255.255.255.255"
        intents.append(
            ConfigIntent(
                key="routing.static",
                capability="routing.static",
                lines=(f"ip route {route['destination']} {mask} {route['next_hop']}",),
                source_object=f"route:{route['route_id']}",
            )
        )

    for process in routing.get("ospf_processes") or []:
        if process.get("device_id") != device.id:
            continue
        lines = [f"router ospf {process['process_id']}", f" router-id {process['router_id']}"]
        for interface_id in process.get("passive_interface_ids") or []:
            interface = device.interface(interface_id)
            if interface:
                lines.append(f" passive-interface {interface.name}")
        intents.append(
            ConfigIntent(
                key="routing.ospf",
                capability="routing.ospf",
                lines=tuple(lines),
                source_object=f"ospf:{device.id}:{process['process_id']}",
                disclosure="OSPF network statements require an interface-to-area mapping that the IR does not yet carry.",
            )
        )

    for pool in services.get("dhcp_pools") or []:
        if pool.get("server_device_id") != device.id:
            continue
        lines = [
            f"ip dhcp pool {pool['pool_id']}",
            f" network {pool['network']} {pool['mask']}",
            f" default-router {pool['gateway']}",
        ]
        if pool.get("dns_servers"):
            lines.append(f" dns-server {' '.join(pool['dns_servers'])}")
        for exclusion in pool.get("exclusions") or []:
            lines.append(f"ip dhcp excluded-address {exclusion}")
        intents.append(
            ConfigIntent(
                key="services.dhcp",
                capability="services.dhcp",
                lines=tuple(lines),
                source_object=f"dhcp:{pool['pool_id']}",
            )
        )

    for rule in services.get("nat_rules") or []:
        if rule.get("device_id") != device.id:
            continue
        inside = device.interface(rule["inside_interface_id"])
        outside = device.interface(rule["outside_interface_id"])
        if inside and outside:
            lines = [
                f"interface {inside.name}",
                " ip nat inside",
                f"interface {outside.name}",
                " ip nat outside",
            ]
            if rule.get("type") == "overload" and rule.get("match_acl_id"):
                lines.append(f"ip nat inside source list {rule['match_acl_id']} interface {outside.name} overload")
            intents.append(
                ConfigIntent(
                    key="services.nat",
                    capability="services.nat",
                    lines=tuple(lines),
                    source_object=f"nat:{rule['rule_id']}",
                )
            )

    for acl in services.get("acls") or []:
        if acl.get("device_id") != device.id:
            continue
        lines = [f"access-list {acl['acl_id']} {rule}" for rule in acl.get("rules") or []]
        if acl.get("application_interface_id"):
            interface = device.interface(acl["application_interface_id"])
            if interface:
                direction = acl.get("direction", "in")
                lines.append(f"interface {interface.name}")
                lines.append(f" ip access-group {acl['acl_id']} {direction}")
        intents.append(
            ConfigIntent(
                key="security.acl",
                capability="security.acl",
                lines=tuple(lines),
                source_object=f"acl:{acl['acl_id']}",
            )
        )

    for ssid in services.get("wireless") or []:
        if ssid.get("access_point_id") != device.id:
            continue
        intents.append(
            ConfigIntent(
                key="wireless.ssid",
                capability="wireless.ssid",
                kind="setting",
                lines=(f"ssid.set {ssid['ssid']}", f"ssid.security {ssid['security']}", f"ssid.vlan {ssid.get('vlan_id')}"),
                source_object=f"ssid:{ssid['ssid_id']}",
            )
        )

    if device.role in ("pc", "laptop", "server"):
        for interface in device.interfaces.values():
            if interface.ipv4:
                intents.append(
                    ConfigIntent(
                        key="host.ipv4",
                        capability="host.ipv4",
                        kind="setting",
                        lines=(
                            f"ipv4.address {interface.ipv4['address']}",
                            f"ipv4.mask {_netmask(interface.ipv4['prefix_length'])}",
                        ),
                        source_object=f"interface:{interface.id}",
                    )
                )
    return intents
