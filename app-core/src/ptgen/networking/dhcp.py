"""DHCP scope planning and validation."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field

from ..errors import EngineeringError, Finding, Severity
from .addressing import AddressPolicy, plan_addresses
from .ipv4 import IPv4Network, netmask_to_prefix, parse_network


@dataclass(frozen=True)
class DhcpPool:
    pool_id: str
    network: str
    mask: str
    gateway: str
    range_start: str
    range_end: str
    dns_servers: tuple[str, ...] = ()
    exclusions: tuple[str, ...] = ()
    server_device_id: str = ""
    segment_id: str = ""

    @property
    def prefix(self) -> IPv4Network:
        return ipaddress.ip_network(f"{self.network}/{self.mask}", strict=True)


def validate_pools(pools: list[DhcpPool]) -> list[Finding]:
    findings: list[Finding] = []
    seen_ids: set[str] = set()
    parsed: list[tuple[DhcpPool, IPv4Network]] = []
    for pool in pools:
        if pool.pool_id in seen_ids:
            findings.append(Finding("DHCP_DUPLICATE_POOL", Severity.ERROR, f"Duplicate pool ID {pool.pool_id}"))
        seen_ids.add(pool.pool_id)
        try:
            network = pool.prefix
        except (ValueError, TypeError) as exc:
            findings.append(Finding("DHCP_INVALID_NETWORK", Severity.ERROR, f"{pool.pool_id}: invalid network/mask: {exc}"))
            continue
        parsed.append((pool, network))
        try:
            gateway = ipaddress.ip_address(pool.gateway)
        except ValueError:
            findings.append(Finding("DHCP_INVALID_GATEWAY", Severity.ERROR, f"{pool.pool_id}: invalid gateway {pool.gateway!r}"))
            gateway = None
        if gateway is not None:
            if gateway not in network:
                findings.append(Finding("DHCP_GATEWAY_OUTSIDE", Severity.ERROR, f"{pool.pool_id}: gateway {gateway} is outside {network}"))
            elif gateway in (network.network_address, network.broadcast_address):
                findings.append(Finding("DHCP_GATEWAY_UNUSABLE", Severity.ERROR, f"{pool.pool_id}: gateway {gateway} is network/broadcast"))
        try:
            start = ipaddress.ip_address(pool.range_start)
            end = ipaddress.ip_address(pool.range_end)
        except ValueError:
            findings.append(Finding("DHCP_INVALID_RANGE", Severity.ERROR, f"{pool.pool_id}: invalid range {pool.range_start}-{pool.range_end}"))
            continue
        if int(start) > int(end):
            findings.append(Finding("DHCP_RANGE_REVERSED", Severity.ERROR, f"{pool.pool_id}: range start is after range end"))
        for address in (start, end):
            if address not in network:
                findings.append(Finding("DHCP_RANGE_OUTSIDE", Severity.ERROR, f"{pool.pool_id}: {address} is outside {network}"))
        if gateway is not None and int(start) <= int(gateway) <= int(end):
            findings.append(Finding("DHCP_GATEWAY_IN_RANGE", Severity.ERROR, f"{pool.pool_id}: gateway {gateway} is inside the dynamic range"))
        for exclusion in pool.exclusions:
            try:
                address = ipaddress.ip_address(exclusion)
            except ValueError:
                findings.append(Finding("DHCP_INVALID_EXCLUSION", Severity.ERROR, f"{pool.pool_id}: invalid exclusion {exclusion!r}"))
                continue
            if address not in network:
                findings.append(Finding("DHCP_EXCLUSION_OUTSIDE", Severity.ERROR, f"{pool.pool_id}: exclusion {address} is outside {network}"))
        for dns in pool.dns_servers:
            try:
                ipaddress.ip_address(dns)
            except ValueError:
                findings.append(Finding("DHCP_INVALID_DNS", Severity.ERROR, f"{pool.pool_id}: invalid DNS server {dns!r}"))

    for index, (pool_a, net_a) in enumerate(parsed):
        for pool_b, net_b in parsed[index + 1:]:
            if net_a.overlaps(net_b):
                findings.append(
                    Finding("DHCP_POOL_OVERLAP", Severity.ERROR, f"Pools {pool_a.pool_id} ({net_a}) and {pool_b.pool_id} ({net_b}) overlap")
                )
    return findings


def plan_pool(
    prefix: str,
    pool_id: str,
    *,
    gateway: str | None = None,
    dhcp_hosts: int = 10,
    dns_servers: tuple[str, ...] = (),
    server_device_id: str = "",
    segment_id: str = "",
) -> DhcpPool:
    policy = AddressPolicy(gateway="first", dhcp_hosts=dhcp_hosts)
    plan = plan_addresses(prefix, policy)
    if plan.gateway is None or plan.dhcp_range is None:
        raise EngineeringError(
            "DHCP_POOL_UNPLANNABLE",
            f"Cannot plan a DHCP pool on {prefix}: {[str(f) for f in plan.findings]}",
            details={"prefix": prefix},
        )
    network = parse_network(prefix)
    chosen_gateway = gateway or plan.gateway
    if gateway is not None:
        try:
            gateway_address = ipaddress.ip_address(gateway)
        except ValueError as exc:
            raise EngineeringError("DHCP_GATEWAY_INVALID", f"Invalid gateway {gateway!r}") from exc
        if gateway_address not in network:
            raise EngineeringError("DHCP_GATEWAY_OUTSIDE", f"Gateway {gateway} is outside {prefix}")
    return DhcpPool(
        pool_id=pool_id,
        network=str(network.network_address),
        mask=str(network.netmask),
        gateway=chosen_gateway,
        range_start=plan.dhcp_range[0],
        range_end=plan.dhcp_range[1],
        dns_servers=tuple(dns_servers),
        exclusions=tuple(plan.exclusions),
        server_device_id=server_device_id,
        segment_id=segment_id,
    )


def relay_required(server_segment_id: str | None, target_segment_id: str | None) -> bool:
    return server_segment_id is not None and target_segment_id is not None and server_segment_id != target_segment_id
