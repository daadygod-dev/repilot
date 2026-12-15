"""Static routing planning and reachability checks."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from ..errors import Finding, Severity


@dataclass(frozen=True)
class StaticRoute:
    route_id: str
    device_id: str
    destination: str
    next_hop: str
    admin_distance: int = 1


def _parse_networks(device_networks: dict[str, list[str]]) -> dict[str, list[ipaddress.IPv4Network]]:
    parsed: dict[str, list[ipaddress.IPv4Network]] = {}
    for device_id, prefixes in device_networks.items():
        parsed[device_id] = []
        for prefix in prefixes:
            try:
                parsed[device_id].append(ipaddress.ip_network(prefix, strict=False))
            except (ValueError, TypeError):
                continue
    return parsed


def validate_static_routes(
    routes: list[StaticRoute],
    device_networks: dict[str, list[str]],
    device_addresses: dict[str, set[str]] | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    networks = _parse_networks(device_networks)
    addresses = device_addresses or {}
    seen_ids: set[str] = set()
    for route in routes:
        if route.route_id in seen_ids:
            findings.append(Finding("ROUTE_DUPLICATE_ID", Severity.ERROR, f"Duplicate route ID {route.route_id}"))
        seen_ids.add(route.route_id)
        try:
            ipaddress.ip_network(route.destination, strict=True)
        except (ValueError, TypeError) as exc:
            findings.append(Finding("ROUTE_INVALID_DESTINATION", Severity.ERROR, f"{route.route_id}: invalid destination {route.destination!r}: {exc}"))
            continue
        try:
            next_hop = ipaddress.ip_address(route.next_hop)
        except ValueError:
            findings.append(Finding("ROUTE_INVALID_NEXT_HOP", Severity.ERROR, f"{route.route_id}: invalid next hop {route.next_hop!r}"))
            continue
        if route.next_hop in addresses.get(route.device_id, set()):
            findings.append(Finding("ROUTE_SELF_NEXT_HOP", Severity.ERROR, f"{route.route_id}: next hop {route.next_hop} is a local address"))
            continue
        if not any(next_hop in network for network in networks.get(route.device_id, [])):
            findings.append(
                Finding(
                    "ROUTE_NEXT_HOP_UNREACHABLE",
                    Severity.ERROR,
                    f"{route.route_id}: next hop {route.next_hop} is not in any connected subnet of {route.device_id}",
                )
            )
        if route.admin_distance < 1:
            findings.append(Finding("ROUTE_INVALID_ADMIN_DISTANCE", Severity.ERROR, f"{route.route_id}: admin distance must be >= 1"))

    grouped: dict[tuple[str, str], list[StaticRoute]] = {}
    for route in routes:
        grouped.setdefault((route.device_id, route.destination), []).append(route)
    for (device_id, destination), group in grouped.items():
        distances = {route.admin_distance for route in group}
        next_hops = {route.next_hop for route in group}
        if len(next_hops) > 1 and len(distances) == 1:
            findings.append(
                Finding(
                    "ROUTE_CONFLICT",
                    Severity.WARNING,
                    f"{device_id}: multiple equal-cost routes to {destination} with different next hops",
                )
            )
    return findings


def detect_static_loops(routes: list[StaticRoute], next_hop_owner: dict[str, str]) -> list[Finding]:
    """Detect forwarding cycles per destination using an address->device map."""
    findings: list[Finding] = []
    by_device: dict[tuple[str, str], StaticRoute] = {}
    for route in routes:
        key = (route.device_id, route.destination)
        current = by_device.get(key)
        if current is None or route.admin_distance < current.admin_distance:
            by_device[key] = route

    for (device_id, destination), route in sorted(by_device.items()):
        path: list[str] = [device_id]
        current = route
        while True:
            owner = next_hop_owner.get(current.next_hop)
            if owner is None:
                break
            if owner in path:
                cycle = path[path.index(owner):] + [owner]
                findings.append(
                    Finding(
                        "ROUTE_LOOP",
                        Severity.ERROR,
                        f"Static routing loop for {destination}: {' -> '.join(cycle)}",
                        details={"destination": destination, "cycle": cycle},
                    )
                )
                break
            path.append(owner)
            next_route = by_device.get((owner, destination))
            if next_route is None:
                break
            current = next_route
    return findings


def reachability(routes: list[StaticRoute], device_networks: dict[str, list[str]]) -> dict[str, list[str]]:
    """Best-effort reachable destination list per device (connected + static)."""
    result: dict[str, list[str]] = {}
    for device_id, prefixes in device_networks.items():
        result.setdefault(device_id, []).extend(prefixes)
    for route in routes:
        result.setdefault(route.device_id, []).append(route.destination)
    return {device: sorted(set(entries)) for device, entries in sorted(result.items())}
