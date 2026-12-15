"""ACL rule validation, wildcard handling, and flow evaluation."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from ..errors import EngineeringError, Finding, Severity


@dataclass(frozen=True)
class AclRule:
    sequence: int
    action: str
    protocol: str = "ip"
    source: str = "any"
    destination: str = "any"
    port: int | None = None


@dataclass(frozen=True)
class Acl:
    acl_id: str
    device_id: str
    acl_type: str  # standard | extended | named
    rules: tuple[AclRule, ...] = ()
    direction: str | None = None
    application_interface_id: str | None = None


def parse_address(expr: str) -> tuple[int, int]:
    """Return (base, wildcard) for 'any', 'host A', 'A', 'A W'."""
    parts = expr.split()
    try:
        if expr == "any":
            return 0, 0xFFFFFFFF
        if len(parts) == 2 and parts[0] == "host":
            return int(ipaddress.IPv4Address(parts[1])), 0
        if len(parts) == 1:
            return int(ipaddress.IPv4Address(parts[0])), 0
        if len(parts) == 2:
            return int(ipaddress.IPv4Address(parts[0])), int(ipaddress.IPv4Address(parts[1]))
    except ValueError as exc:
        raise EngineeringError("ACL_INVALID_ADDRESS", f"Invalid ACL address expression {expr!r}: {exc}") from exc
    raise EngineeringError("ACL_INVALID_ADDRESS", f"Invalid ACL address expression {expr!r}")


def wildcard_findings(expr: str, path: str = "") -> list[Finding]:
    findings: list[Finding] = []
    try:
        base, wildcard = parse_address(expr)
    except EngineeringError as exc:
        return [Finding(exc.code, Severity.ERROR, str(exc), path)]
    bits = bin(wildcard)[2:].zfill(32)
    # A subnet mask has contiguous leading ones followed by zeros.
    if "0" in bits and "1" in bits and bits.rstrip("0").count("1") == len(bits.rstrip("0")):
        findings.append(
            Finding(
                "ACL_WILDCARD_LOOKS_LIKE_MASK",
                Severity.WARNING,
                f"{expr!r} looks like a subnet mask; ACL wildcards are inverted (e.g. 0.0.0.255 for /24)",
                path,
            )
        )
    if wildcard == 0 and base == 0:
        findings.append(Finding("ACL_ZERO_ADDRESS", Severity.INFO, "0.0.0.0 with wildcard 0.0.0.0 matches only address 0.0.0.0", path))
    return findings


def _range_covers(a_base: int, a_wild: int, b_base: int, b_wild: int) -> bool:
    return (b_wild & ~a_wild) == 0 and ((a_base ^ b_base) & ~b_wild & ~a_wild) == 0


def rule_covers(a: AclRule, b: AclRule) -> bool:
    """True when every packet matched by b is also matched by a."""
    if a.protocol not in ("ip", "any") and a.protocol != b.protocol:
        return False
    if a.port is not None and a.port != b.port:
        return False
    try:
        a_src, a_src_w = parse_address(a.source)
        b_src, b_src_w = parse_address(b.source)
        a_dst, a_dst_w = parse_address(a.destination)
        b_dst, b_dst_w = parse_address(b.destination)
    except EngineeringError:
        return False
    return _range_covers(a_src, a_src_w, b_src, b_src_w) and _range_covers(a_dst, a_dst_w, b_dst, b_dst_w)


def validate_acl(acl: Acl) -> list[Finding]:
    findings: list[Finding] = []
    if acl.acl_type not in ("standard", "extended", "named"):
        findings.append(Finding("ACL_INVALID_TYPE", Severity.ERROR, f"{acl.acl_id}: invalid ACL type {acl.acl_type!r}"))
    if acl.direction not in ("in", "out"):
        findings.append(Finding("ACL_DIRECTION_MISSING", Severity.ERROR, f"{acl.acl_id}: ACL direction must be 'in' or 'out'"))
    if acl.direction and not acl.application_interface_id:
        findings.append(Finding("ACL_APPLICATION_MISSING", Severity.ERROR, f"{acl.acl_id}: ACL has a direction but no application interface"))
    sequences: set[int] = set()
    permits = 0
    for rule in acl.rules:
        if rule.sequence in sequences:
            findings.append(Finding("ACL_DUPLICATE_SEQUENCE", Severity.ERROR, f"{acl.acl_id}: duplicate sequence {rule.sequence}"))
        sequences.add(rule.sequence)
        if rule.action not in ("permit", "deny"):
            findings.append(Finding("ACL_INVALID_ACTION", Severity.ERROR, f"{acl.acl_id}/{rule.sequence}: invalid action {rule.action!r}"))
        if rule.action == "permit":
            permits += 1
        if acl.acl_type == "standard" and rule.destination != "any":
            findings.append(Finding("ACL_STANDARD_WITH_DESTINATION", Severity.WARNING, f"{acl.acl_id}/{rule.sequence}: standard ACLs match source only"))
        if rule.port is not None and rule.protocol not in ("tcp", "udp"):
            findings.append(Finding("ACL_PORT_ON_NON_TCP", Severity.WARNING, f"{acl.acl_id}/{rule.sequence}: port filter on protocol {rule.protocol!r}"))
        for field_name in ("source", "destination"):
            findings.extend(wildcard_findings(getattr(rule, field_name), f"/{acl.acl_id}/{rule.sequence}/{field_name}"))
        if " " not in rule.source and rule.source != "any":
            findings.append(Finding("ACL_BARE_ADDRESS", Severity.INFO, f"{acl.acl_id}/{rule.sequence}: bare source address treated as a host"))
    ordered = sorted(acl.rules, key=lambda rule: rule.sequence)
    for index, earlier in enumerate(ordered):
        for later in ordered[index + 1:]:
            if rule_covers(earlier, later):
                if earlier.action == later.action:
                    findings.append(
                        Finding("ACL_RULE_UNREACHABLE", Severity.INFO, f"{acl.acl_id}/{later.sequence}: fully covered by earlier rule {earlier.sequence}")
                    )
                else:
                    findings.append(
                        Finding("ACL_RULE_SHADOWED", Severity.WARNING, f"{acl.acl_id}/{later.sequence}: shadowed by earlier rule {earlier.sequence} ({earlier.action})")
                    )
                break
    if permits == 0:
        findings.append(Finding("ACL_NO_PERMIT", Severity.WARNING, f"{acl.acl_id}: no permit rules; implicit deny blocks all traffic"))
    findings.append(Finding("ACL_IMPLICIT_DENY", Severity.INFO, f"{acl.acl_id}: implicit deny at the end"))
    return findings


def _matches_address(expr: str, address: int) -> bool:
    base, wildcard = parse_address(expr)
    return (address & ~wildcard) == (base & ~wildcard)


def evaluate_flow(acl: Acl, flow: dict) -> str:
    """Return 'permit' or 'deny' for a flow {protocol, source, destination, port}."""
    try:
        source = int(ipaddress.IPv4Address(flow["source"]))
        destination = int(ipaddress.IPv4Address(flow["destination"]))
    except (ValueError, KeyError) as exc:
        raise EngineeringError("ACL_FLOW_INVALID", f"Invalid flow: {exc}") from exc
    protocol = flow.get("protocol", "ip")
    port = flow.get("port")
    for rule in sorted(acl.rules, key=lambda rule: rule.sequence):
        if rule.protocol not in ("ip", "any") and rule.protocol != protocol:
            continue
        if rule.port is not None and rule.port != port:
            continue
        if _matches_address(rule.source, source) and _matches_address(rule.destination, destination):
            return rule.action
    return "deny"


def parse_acl_rule(text: str, sequence: int) -> AclRule:
    """Parse a common Cisco-style ACL line: 'permit tcp 10.0.0.0 0.0.0.255 any eq 80'."""
    tokens = text.split()
    if len(tokens) < 2:
        raise EngineeringError("ACL_RULE_INVALID", f"ACL rule too short: {text!r}")
    action = tokens[0]
    index = 1
    protocol = "ip"
    try:
        ipaddress.IPv4Address(tokens[1])
        is_address = True
    except ValueError:
        is_address = tokens[1] in ("any", "host")
    if not is_address:
        protocol = tokens[1]
        index = 2

    def consume(tokens: list[str], index: int) -> tuple[str, int]:
        if index >= len(tokens):
            raise EngineeringError("ACL_RULE_INVALID", f"Missing address in rule: {text!r}")
        token = tokens[index]
        if token == "any":
            return "any", index + 1
        if token == "host":
            if index + 1 >= len(tokens):
                raise EngineeringError("ACL_RULE_INVALID", f"Missing host address in rule: {text!r}")
            return f"host {tokens[index + 1]}", index + 2
        if index + 1 < len(tokens):
            try:
                ipaddress.IPv4Address(tokens[index + 1])
                return f"{token} {tokens[index + 1]}", index + 2
            except ValueError:
                pass
        return token, index + 1

    source, index = consume(tokens, index)
    destination = "any"
    if index < len(tokens) and tokens[index] not in ("eq", "gt", "lt", "neq", "range"):
        destination, index = consume(tokens, index)
    port = None
    if index < len(tokens) and tokens[index] == "eq":
        if index + 1 >= len(tokens):
            raise EngineeringError("ACL_RULE_INVALID", f"Missing port in rule: {text!r}")
        port = int(tokens[index + 1])
    return AclRule(sequence=sequence, action=action, protocol=protocol, source=source, destination=destination, port=port)
