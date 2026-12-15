"""Address allocation and duplicate/overlap detection."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field

from ..errors import Finding, Severity
from .ipv4 import IPv4Address, IPv4Network, host_range, parse_network, usable_host_count


@dataclass(frozen=True)
class AddressPolicy:
    gateway: str = "first"  # first | last
    infrastructure: int = 0
    dhcp_hosts: int = 0
    static_hosts: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.gateway not in ("first", "last"):
            raise ValueError("gateway must be 'first' or 'last'")
        if self.infrastructure < 0 or self.dhcp_hosts < 0:
            raise ValueError("counts must be non-negative")


@dataclass
class AddressPlan:
    prefix: str
    network_address: str
    broadcast_address: str
    usable_first: str | None
    usable_last: str | None
    usable_hosts: int
    gateway: str | None
    infrastructure: list[str]
    static_hosts: list[str]
    dhcp_range: tuple[str, str] | None
    exclusions: list[str]
    findings: list[Finding] = field(default_factory=list)

    @property
    def errors(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity is Severity.ERROR]

    @property
    def ok(self) -> bool:
        return not self.errors


def _free_offsets(network: IPv4Network, reserved: set[int], start_offset: int, count: int) -> list[int] | None:
    if count == 0:
        return []
    total = network.num_addresses
    last_offset = total - 2  # exclude broadcast
    offset = start_offset
    collected: list[int] = []
    while offset <= last_offset and len(collected) < count:
        if offset not in reserved:
            collected.append(offset)
        offset += 1
    return collected if len(collected) == count else None


def plan_addresses(prefix: str, policy: AddressPolicy) -> AddressPlan:
    network = parse_network(prefix)
    findings: list[Finding] = []
    hosts = usable_host_count(network)
    plan = AddressPlan(
        prefix=str(network),
        network_address=str(network.network_address),
        broadcast_address=str(network.broadcast_address),
        usable_first=None,
        usable_last=None,
        usable_hosts=hosts,
        gateway=None,
        infrastructure=[],
        static_hosts=[],
        dhcp_range=None,
        exclusions=[],
        findings=findings,
    )
    span = host_range(network)
    if span is None:
        findings.append(
            Finding("ADDR_NO_USABLE_HOSTS", Severity.WARNING, f"{network} has no usable host addresses", details={"prefix": str(network)})
        )
        return plan
    first, last = span
    plan.usable_first, plan.usable_last = str(first), str(last)

    base = int(network.network_address)
    reserved: set[int] = set()

    gateway_offset = 1 if policy.gateway == "first" else network.num_addresses - 2
    gateway = IPv4Address(base + gateway_offset)
    reserved.add(gateway_offset)
    plan.gateway = str(gateway)

    infra_offsets = _free_offsets(network, reserved, 1, policy.infrastructure)
    if infra_offsets is None:
        findings.append(
            Finding("ADDR_INSUFFICIENT_INFRA", Severity.ERROR, f"Not enough space for {policy.infrastructure} infrastructure addresses in {network}")
        )
    else:
        for offset in infra_offsets:
            reserved.add(offset)
            plan.infrastructure.append(str(IPv4Address(base + offset)))

    seen_static: set[str] = set()
    for text in policy.static_hosts:
        try:
            address = IPv4Address(text)
        except ValueError:
            findings.append(Finding("ADDR_INVALID_STATIC", Severity.ERROR, f"Invalid static address {text!r}"))
            continue
        if text in seen_static:
            findings.append(Finding("ADDR_DUPLICATE_STATIC", Severity.ERROR, f"Duplicate static address {text}"))
            continue
        seen_static.add(text)
        if address not in network or address in (network.network_address, network.broadcast_address):
            findings.append(Finding("ADDR_STATIC_OUTSIDE", Severity.ERROR, f"Static address {text} is not a usable host in {network}"))
            continue
        offset = int(address) - base
        if offset in reserved:
            findings.append(Finding("ADDR_STATIC_CONFLICT", Severity.ERROR, f"Static address {text} conflicts with a reserved address"))
            continue
        reserved.add(offset)
        plan.static_hosts.append(text)

    if policy.dhcp_hosts:
        start_offset = 1
        if reserved:
            start_offset = max(reserved) + 1
        offsets = _free_offsets(network, reserved, start_offset, policy.dhcp_hosts)
        if offsets is None:
            findings.append(
                Finding("ADDR_INSUFFICIENT_DHCP", Severity.ERROR, f"Not enough free addresses for {policy.dhcp_hosts} DHCP hosts in {network}")
            )
        else:
            plan.dhcp_range = (str(IPv4Address(base + offsets[0])), str(IPv4Address(base + offsets[-1])))
            reserved.update(offsets)

    plan.exclusions = [str(IPv4Address(base + offset)) for offset in sorted(reserved)]
    return plan


def detect_duplicates(entries: list[tuple[str, str, str | None]]) -> list[Finding]:
    """entries: (device_id, interface_id, address)."""
    findings: list[Finding] = []
    seen: dict[str, tuple[str, str]] = {}
    for device_id, interface_id, address in entries:
        if not address:
            continue
        if address in seen:
            other = seen[address]
            findings.append(
                Finding(
                    "ADDR_DUPLICATE",
                    Severity.ERROR,
                    f"Address {address} is used by {other[0]}/{other[1]} and {device_id}/{interface_id}",
                    details={"address": address, "first": other, "second": (device_id, interface_id)},
                )
            )
        else:
            seen[address] = (device_id, interface_id)
    return findings


def detect_overlaps(prefixes: list[tuple[str, str]]) -> list[Finding]:
    """prefixes: (object_id, prefix)."""
    findings: list[Finding] = []
    parsed: list[tuple[str, IPv4Network]] = []
    for object_id, prefix in prefixes:
        try:
            parsed.append((object_id, ipaddress.ip_network(prefix, strict=True)))
        except (ValueError, TypeError) as exc:
            findings.append(Finding("ADDR_INVALID_PREFIX", Severity.ERROR, f"{object_id}: invalid prefix {prefix!r}: {exc}"))
    for index, (id_a, net_a) in enumerate(parsed):
        for id_b, net_b in parsed[index + 1:]:
            if net_a.overlaps(net_b):
                findings.append(
                    Finding(
                        "ADDR_OVERLAP",
                        Severity.ERROR,
                        f"{id_a} ({net_a}) overlaps {id_b} ({net_b})",
                        details={"a": id_a, "b": id_b},
                    )
                )
    return findings


def validate_interface_addresses(entries: list[tuple[str, str, str | None, int | None]]) -> list[Finding]:
    """entries: (device_id, interface_id, address, prefix_length)."""
    findings: list[Finding] = []
    for device_id, interface_id, address, prefix_length in entries:
        if address is None:
            continue
        if prefix_length is None:
            findings.append(Finding("ADDR_PREFIX_MISSING", Severity.ERROR, f"{device_id}/{interface_id} has an address but no prefix length"))
            continue
        try:
            interface = ipaddress.ip_interface(f"{address}/{prefix_length}")
        except ValueError as exc:
            findings.append(Finding("ADDR_INVALID_INTERFACE", Severity.ERROR, f"{device_id}/{interface_id}: {exc}"))
            continue
        network = interface.network
        if interface.ip in (network.network_address, network.broadcast_address):
            findings.append(
                Finding("ADDR_NETWORK_OR_BROADCAST", Severity.ERROR, f"{device_id}/{interface_id} uses {interface.ip} which is the network/broadcast address of {network}")
            )
    return findings
