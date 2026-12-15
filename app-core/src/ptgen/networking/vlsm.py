"""CIDR / VLSM allocation."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from ..errors import EngineeringError
from .ipv4 import IPv4Network, parse_network


@dataclass(frozen=True)
class SubnetRequest:
    name: str
    host_count: int


@dataclass(frozen=True)
class SubnetAllocation:
    name: str
    network: IPv4Network
    usable_hosts: int
    first_host: str | None
    last_host: str | None
    broadcast: str

    @property
    def prefix(self) -> str:
        return str(self.network)

    @property
    def prefix_length(self) -> int:
        return self.network.prefixlen


def required_prefix_length(host_count: int) -> int:
    """Smallest prefix that fits host_count usable addresses (network+broadcast reserved)."""
    if host_count < 1:
        raise EngineeringError("VLSM_INVALID_HOST_COUNT", f"Host count must be at least 1, got {host_count}")
    needed = host_count + 2
    if needed > 2**32:
        raise EngineeringError("VLSM_INSUFFICIENT_SPACE", f"Cannot fit {host_count} hosts in IPv4")
    for prefix_length in range(32, -1, -1):
        if 2 ** (32 - prefix_length) >= needed:
            return prefix_length
    raise EngineeringError("VLSM_INSUFFICIENT_SPACE", f"Cannot fit {host_count} hosts in IPv4")


def allocate_vlsm(base: str | IPv4Network, requests: list[SubnetRequest]) -> list[SubnetAllocation]:
    """Allocate deterministic, largest-first VLSM subnets from base."""
    network = parse_network(str(base)) if isinstance(base, str) else base
    if not requests:
        return []
    names = [request.name for request in requests]
    if len(names) != len(set(names)):
        raise EngineeringError("VLSM_DUPLICATE_NAME", "Subnet request names must be unique")

    ordered = sorted(requests, key=lambda request: (-request.host_count, request.name))
    cursor = int(network.network_address)
    last = int(network.broadcast_address)
    allocations: list[SubnetAllocation] = []
    for request in ordered:
        prefix_length = required_prefix_length(request.host_count)
        size = 2 ** (32 - prefix_length)
        start = ((cursor + size - 1) // size) * size
        if start + size - 1 > last:
            raise EngineeringError(
                "VLSM_INSUFFICIENT_SPACE",
                f"Base {network} cannot fit request {request.name} ({request.host_count} hosts)",
                details={"base": str(network), "request": request.name},
            )
        subnet = IPv4Network((start, prefix_length))
        if not subnet.subnet_of(network):
            raise EngineeringError(
                "VLSM_INSUFFICIENT_SPACE",
                f"Allocated {subnet} is outside {network}",
            )
        hosts = subnet.num_addresses - 2
        allocations.append(
            SubnetAllocation(
                name=request.name,
                network=subnet,
                usable_hosts=hosts,
                first_host=str(subnet.network_address + 1),
                last_host=str(subnet.broadcast_address - 1),
                broadcast=str(subnet.broadcast_address),
            )
        )
        cursor = start + size
    return allocations


def allocation_by_name(allocations: list[SubnetAllocation]) -> dict[str, SubnetAllocation]:
    return {allocation.name: allocation for allocation in allocations}
