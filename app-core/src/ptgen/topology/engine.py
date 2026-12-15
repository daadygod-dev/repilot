"""Topology operations: relationships, assignment checks, and Layer 2 graph analysis."""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Iterable

from ..errors import Finding, Severity
from .model import Device, Interface, Link, Topology


class TopologyEngine:
    def __init__(self, topology: Topology) -> None:
        self.topology = topology

    # -- queries ---------------------------------------------------------
    def device(self, device_id: str) -> Device:
        return self.topology.require_device(device_id)

    def interface(self, device_id: str, interface_id: str) -> Interface:
        return self.topology.require_interface(device_id, interface_id)

    def links_for_device(self, device_id: str) -> list[Link]:
        return [link for link in self.topology.links.values() if device_id in (link.a_device, link.b_device)]

    def neighbors(self, device_id: str) -> list[tuple[str, str, str]]:
        """Return (neighbor_device, neighbor_interface, link_id) tuples."""
        result = []
        for link in self.links_for_device(device_id):
            other = link.other(device_id)
            if other:
                result.append((other[0], other[1], link.id))
        return sorted(result)

    def relationships(self) -> dict[str, list[str]]:
        graph: dict[str, list[str]] = defaultdict(list)
        for link in self.topology.links.values():
            graph[link.a_device].append(link.b_device)
            graph[link.b_device].append(link.a_device)
        return {key: sorted(set(value)) for key, value in graph.items()}

    def connected_components(self) -> list[set[str]]:
        remaining = set(self.topology.devices)
        components: list[set[str]] = []
        while remaining:
            start = remaining.pop()
            component = {start}
            queue = deque([start])
            while queue:
                current = queue.popleft()
                for neighbor, _, _ in self.neighbors(current):
                    if neighbor not in component:
                        component.add(neighbor)
                        remaining.discard(neighbor)
                        queue.append(neighbor)
            components.append(component)
        return components

    def role_counts(self) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for device in self.topology.devices.values():
            counts[device.role] += 1
        return dict(sorted(counts.items()))

    # -- assignment checks ----------------------------------------------
    def assignment_findings(self) -> list[Finding]:
        findings: list[Finding] = list(self.topology.findings)
        used_interfaces: dict[str, str] = {}
        for link in self.topology.links.values():
            for side in ("a", "b"):
                device_id = getattr(link, f"{side}_device")
                interface_id = getattr(link, f"{side}_interface")
                device = self.topology.devices.get(device_id)
                if device is None:
                    findings.append(
                        Finding("TOPO_UNKNOWN_DEVICE", Severity.ERROR, f"Link {link.id} references unknown device {device_id}", f"/links/{link.id}")
                    )
                    continue
                interface = device.interface(interface_id)
                if interface is None:
                    findings.append(
                        Finding("TOPO_UNKNOWN_INTERFACE", Severity.ERROR, f"Link {link.id} references unknown interface {interface_id} on {device_id}", f"/links/{link.id}")
                    )
                    continue
                if interface.id in used_interfaces:
                    findings.append(
                        Finding(
                            "TOPO_INTERFACE_REUSED",
                            Severity.ERROR,
                            f"Interface {interface.id} is used by links {used_interfaces[interface.id]} and {link.id}",
                            f"/links/{link.id}",
                        )
                    )
                used_interfaces[interface.id] = link.id
                if interface.connected_link_id not in (None, link.id):
                    findings.append(
                        Finding(
                            "TOPO_LINK_MISMATCH",
                            Severity.ERROR,
                            f"Interface {interface.id} declares link {interface.connected_link_id} but is used by {link.id}",
                            f"/links/{link.id}",
                        )
                    )
        for device in self.topology.devices.values():
            for interface in device.interfaces.values():
                if interface.connected_link_id and interface.connected_link_id not in self.topology.links:
                    findings.append(
                        Finding("TOPO_DANGLING_LINK", Severity.ERROR, f"Interface {interface.id} references unknown link {interface.connected_link_id}", f"/devices/{device.id}")
                    )
        return findings

    # -- Layer 2 graph ---------------------------------------------------
    def layer2_adjacency(self, vlan_id: int | None = None) -> dict[str, set[str]]:
        graph: dict[str, set[str]] = defaultdict(set)
        for link in self.topology.links.values():
            if link.link_type not in ("ethernet", "wireless"):
                continue
            if vlan_id is not None:
                a = self.topology.devices[link.a_device].interface(link.a_interface)
                b = self.topology.devices[link.b_device].interface(link.b_interface)
                if vlan_id not in {a.vlan_id if a else None, b.vlan_id if b else None}:
                    continue
            graph[link.a_device].add(link.b_device)
            graph[link.b_device].add(link.a_device)
        return graph

    def layer2_cycles(self, vlan_id: int | None = None) -> list[list[str]]:
        """Return representative cycles using an iterative DFS (stack-safe)."""
        graph = self.layer2_adjacency(vlan_id)
        visited: set[str] = set()
        cycles: list[list[str]] = []

        for start in sorted(graph):
            if start in visited:
                continue
            path: list[str] = [start]
            path_index: dict[str, int] = {start: 0}
            visited.add(start)
            stack: list[tuple[str, str | None, object]] = [(start, None, iter(sorted(graph.get(start, ()))))]
            while stack:
                node, parent, children = stack[-1]
                advanced = False
                for child in children:  # type: ignore[union-attr]
                    if child == parent:
                        continue
                    if child in path_index:
                        cycles.append(path[path_index[child]:] + [child])
                    elif child not in visited:
                        visited.add(child)
                        path.append(child)
                        path_index[child] = len(path) - 1
                        stack.append((child, node, iter(sorted(graph.get(child, ())))))
                        advanced = True
                        break
                if not advanced:
                    stack.pop()
                    removed = path.pop()
                    path_index.pop(removed, None)
        return cycles

    def link_media_summary(self) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for link in self.topology.links.values():
            counts[link.media] += 1
        return dict(sorted(counts.items()))


def interface_ipv4_prefixes(interfaces: Iterable[Interface]) -> list[str]:
    prefixes = []
    for interface in interfaces:
        if interface.ipv4_address and interface.prefix_length is not None:
            prefixes.append(f"{interface.ipv4_address}/{interface.prefix_length}")
    return prefixes
