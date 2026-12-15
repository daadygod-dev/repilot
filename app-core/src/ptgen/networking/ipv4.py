"""IPv4 arithmetic helpers built on the standard library."""
from __future__ import annotations

import ipaddress
from typing import Iterable

from ..errors import EngineeringError

IPv4Network = ipaddress.IPv4Network
IPv4Address = ipaddress.IPv4Address
IPv4Interface = ipaddress.IPv4Interface


def parse_network(prefix: str, strict: bool = True) -> IPv4Network:
    try:
        return ipaddress.ip_network(prefix, strict=strict)
    except (ValueError, TypeError) as exc:
        raise EngineeringError(
            "IPV4_INVALID_PREFIX",
            f"Invalid IPv4 prefix {prefix!r}: {exc}",
            details={"prefix": str(prefix)},
        ) from exc


def parse_interface(address: str, prefix_length: int | None = None) -> IPv4Interface:
    try:
        if prefix_length is None:
            return ipaddress.ip_interface(address)
        return ipaddress.ip_interface(f"{address}/{prefix_length}")
    except (ValueError, TypeError) as exc:
        raise EngineeringError(
            "IPV4_INVALID_ADDRESS",
            f"Invalid IPv4 address {address!r}/{prefix_length!r}: {exc}",
        ) from exc


def host_range(network: IPv4Network) -> tuple[IPv4Address, IPv4Address] | None:
    if network.prefixlen >= 31:
        return None
    return network.network_address + 1, network.broadcast_address - 1


def usable_host_count(network: IPv4Network) -> int:
    if network.prefixlen >= 31:
        return 0
    return max(0, network.num_addresses - 2)


def contains(network: IPv4Network, address: str | IPv4Address) -> bool:
    try:
        return ipaddress.ip_address(str(address)) in network
    except ValueError:
        return False


def is_usable_host(network: IPv4Network, address: str | IPv4Address) -> bool:
    try:
        candidate = ipaddress.ip_address(str(address))
    except ValueError:
        return False
    if candidate not in network:
        return False
    if network.prefixlen >= 31:
        return False
    return candidate not in (network.network_address, network.broadcast_address)


def overlaps(a: IPv4Network, b: IPv4Network) -> bool:
    return a.overlaps(b)


def prefix_to_netmask(prefix_length: int) -> str:
    if not 0 <= prefix_length <= 32:
        raise EngineeringError("IPV4_INVALID_PREFIX_LENGTH", f"Prefix length must be 0-32, got {prefix_length}")
    return str(IPv4Network((0, prefix_length)).netmask)


def netmask_to_prefix(mask: str) -> int:
    try:
        network = ipaddress.ip_network(f"0.0.0.0/{mask}")
    except (ValueError, TypeError) as exc:
        raise EngineeringError("IPV4_INVALID_NETMASK", f"Invalid netmask {mask!r}: {exc}") from exc
    return network.prefixlen


def wildcard_mask(prefix_length: int) -> str:
    return str(IPv4Address(int(IPv4Address("255.255.255.255")) ^ int(IPv4Network((0, prefix_length)).netmask)))


def summarize(prefixes: Iterable[str]) -> list[IPv4Network]:
    networks = [parse_network(prefix) for prefix in prefixes]
    return list(ipaddress.collapse_addresses(networks))


def network_summary(network: IPv4Network) -> dict:
    hosts = host_range(network)
    return {
        "prefix": str(network),
        "network_address": str(network.network_address),
        "broadcast_address": str(network.broadcast_address),
        "netmask": str(network.netmask),
        "wildcard": str(network.hostmask),
        "prefix_length": network.prefixlen,
        "total_addresses": network.num_addresses,
        "usable_hosts": usable_host_count(network),
        "first_host": str(hosts[0]) if hosts else None,
        "last_host": str(hosts[1]) if hosts else None,
    }
