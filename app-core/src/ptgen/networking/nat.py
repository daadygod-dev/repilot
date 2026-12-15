"""NAT/PAT planning and interface-role validation."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from ..errors import Finding, Severity


@dataclass(frozen=True)
class NatRule:
    rule_id: str
    device_id: str
    type: str  # static | dynamic | overload
    inside_interface_id: str
    outside_interface_id: str
    match_acl_id: str | None = None
    public_pool: tuple[str, ...] = ()


def validate_nat_rules(
    rules: list[NatRule],
    interfaces_by_device: dict[str, set[str]],
    acl_ids: set[str],
    inside_prefixes: tuple[str, ...] = (),
    outside_prefixes: tuple[str, ...] = (),
) -> list[Finding]:
    findings: list[Finding] = []
    seen_ids: set[str] = set()
    for rule in rules:
        if rule.rule_id in seen_ids:
            findings.append(Finding("NAT_DUPLICATE_RULE", Severity.ERROR, f"Duplicate NAT rule ID {rule.rule_id}"))
        seen_ids.add(rule.rule_id)
        if rule.type not in ("static", "dynamic", "overload"):
            findings.append(Finding("NAT_INVALID_TYPE", Severity.ERROR, f"{rule.rule_id}: invalid type {rule.type!r}"))
        known = interfaces_by_device.get(rule.device_id)
        if known is None:
            findings.append(Finding("NAT_UNKNOWN_DEVICE", Severity.ERROR, f"{rule.rule_id}: unknown device {rule.device_id}"))
        else:
            for interface_id in (rule.inside_interface_id, rule.outside_interface_id):
                if interface_id not in known:
                    findings.append(Finding("NAT_UNKNOWN_INTERFACE", Severity.ERROR, f"{rule.rule_id}: interface {interface_id} not on {rule.device_id}"))
        if rule.inside_interface_id == rule.outside_interface_id:
            findings.append(Finding("NAT_SAME_INTERFACE", Severity.ERROR, f"{rule.rule_id}: an interface cannot be both inside and outside"))
        if rule.match_acl_id is not None and rule.match_acl_id not in acl_ids:
            findings.append(Finding("NAT_UNKNOWN_ACL", Severity.ERROR, f"{rule.rule_id}: unknown ACL {rule.match_acl_id}"))
        if rule.type in ("dynamic", "overload") and rule.match_acl_id is None:
            findings.append(Finding("NAT_MATCH_ACL_MISSING", Severity.WARNING, f"{rule.rule_id}: dynamic/overload NAT usually needs a match ACL"))
        if rule.type == "dynamic" and not rule.public_pool:
            findings.append(Finding("NAT_POOL_EMPTY", Severity.ERROR, f"{rule.rule_id}: dynamic NAT requires a public pool"))
        if rule.type == "static" and len(rule.public_pool) != 1:
            findings.append(Finding("NAT_STATIC_POOL", Severity.WARNING, f"{rule.rule_id}: static NAT expects exactly one public address"))
        for address in rule.public_pool:
            try:
                ipaddress.ip_address(address)
            except ValueError:
                findings.append(Finding("NAT_INVALID_POOL_ADDRESS", Severity.ERROR, f"{rule.rule_id}: invalid pool address {address!r}"))

    inside = []
    outside = []
    for prefix in inside_prefixes:
        try:
            inside.append(ipaddress.ip_network(prefix, strict=False))
        except ValueError:
            continue
    for prefix in outside_prefixes:
        try:
            outside.append(ipaddress.ip_network(prefix, strict=False))
        except ValueError:
            continue
    for net_a in inside:
        for net_b in outside:
            if net_a.overlaps(net_b):
                findings.append(
                    Finding("NAT_PREFIX_OVERLAP", Severity.ERROR, f"Inside {net_a} overlaps outside {net_b}; translations would be ambiguous")
                )
    return findings
