"""Semantic checks for the generation IR.

Schema validation answers "is the shape valid". These checks answer
"does the content make sense" and "what is still missing or assumed".
"""
from __future__ import annotations

import ipaddress
import bisect
import re
from typing import Any

from ..errors import Finding, Severity

RISKY_ASSUMPTION_WORDS = ("assume", "assumed", "guess", "probably", "default", "compatible", "supported")


def _devices(ir: dict) -> list[dict]:
    return list(ir.get("devices") or [])


def _interfaces(ir: dict):
    for device in _devices(ir):
        for interface in device.get("interfaces") or []:
            yield device, interface


def assumptions(ir: dict) -> list[str]:
    return list((ir.get("request") or {}).get("assumptions") or [])


def open_questions(ir: dict) -> list[str]:
    return list((ir.get("request") or {}).get("open_questions") or [])


def track_assumptions(ir: dict) -> list[Finding]:
    """Surface every assumption; escalate risky ones to warnings."""
    findings: list[Finding] = []
    for index, assumption in enumerate(assumptions(ir)):
        lowered = assumption.lower()
        risky = [word for word in RISKY_ASSUMPTION_WORDS if word in lowered]
        if risky:
            findings.append(
                Finding(
                    "IR_RISKY_ASSUMPTION",
                    Severity.WARNING,
                    f"Assumption needs confirmation ({', '.join(risky)}): {assumption}",
                    f"/request/assumptions/{index}",
                )
            )
        else:
            findings.append(
                Finding("IR_ASSUMPTION", Severity.INFO, assumption, f"/request/assumptions/{index}")
            )
    for index, question in enumerate(open_questions(ir)):
        findings.append(
            Finding(
                "IR_OPEN_QUESTION",
                Severity.WARNING,
                f"Unresolved requirement: {question}",
                f"/request/open_questions/{index}",
            )
        )
    return findings


def check_invariants(ir: dict) -> list[Finding]:
    findings: list[Finding] = []
    device_ids: set[str] = set()
    interface_owner: dict[str, str] = {}
    for device_index, device in enumerate(_devices(ir)):
        device_id = device.get("id")
        if device_id in device_ids:
            findings.append(
                Finding("IR_DUPLICATE_ID", Severity.ERROR, f"Duplicate device ID {device_id}", f"/devices/{device_index}/id")
            )
        device_ids.add(device_id)
        for interface_index, interface in enumerate(device.get("interfaces") or []):
            interface_id = interface.get("id")
            if interface_id in interface_owner:
                findings.append(
                    Finding(
                        "IR_DUPLICATE_ID",
                        Severity.ERROR,
                        f"Duplicate interface ID {interface_id}",
                        f"/devices/{device_index}/interfaces/{interface_index}/id",
                    )
                )
            interface_owner[interface_id] = device_id

    link_ids: set[str] = set()
    for link_index, link in enumerate(ir.get("links") or []):
        link_id = link.get("id")
        if link_id in link_ids:
            findings.append(
                Finding("IR_DUPLICATE_ID", Severity.ERROR, f"Duplicate link ID {link_id}", f"/links/{link_index}/id")
            )
        link_ids.add(link_id)
        for side in ("a", "b"):
            owner = link.get(f"{side}_device")
            interface_id = link.get(f"{side}_interface")
            if owner not in device_ids:
                findings.append(
                    Finding(
                        "IR_DANGLING_REFERENCE",
                        Severity.ERROR,
                        f"Link {link_id} references unknown device {owner}",
                        f"/links/{link_index}/{side}_device",
                    )
                )
            elif interface_owner.get(interface_id) != owner:
                findings.append(
                    Finding(
                        "IR_DANGLING_REFERENCE",
                        Severity.ERROR,
                        f"Link {link_id} references interface {interface_id} not owned by {owner}",
                        f"/links/{link_index}/{side}_interface",
                    )
                )

    for device, interface in _interfaces(ir):
        linked = interface.get("connected_link_id")
        if linked is not None and linked not in link_ids:
            findings.append(
                Finding(
                    "IR_DANGLING_REFERENCE",
                    Severity.ERROR,
                    f"Interface {interface.get('id')} references unknown link {linked}",
                    f"/devices/{device.get('id')}/interfaces/{interface.get('id')}/connected_link_id",
                )
            )

    segment_ids = {segment.get("id") for segment in ir.get("segments") or []}
    for index, network in enumerate((ir.get("addressing") or {}).get("ipv4_networks") or []):
        if network.get("segment_id") not in segment_ids:
            findings.append(
                Finding(
                    "IR_DANGLING_REFERENCE",
                    Severity.ERROR,
                    f"Addressing references unknown segment {network.get('segment_id')}",
                    f"/addressing/ipv4_networks/{index}/segment_id",
                )
            )
        try:
            ipaddress.ip_network(network.get("prefix"), strict=True)
        except (ValueError, TypeError) as exc:
            findings.append(
                Finding(
                    "IR_INVALID_PREFIX",
                    Severity.ERROR,
                    f"Invalid IPv4 prefix {network.get('prefix')!r}: {exc}",
                    f"/addressing/ipv4_networks/{index}/prefix",
                )
            )

    services = ir.get("services") or {}
    acl_ids = {acl.get("acl_id") for acl in services.get("acls") or []}
    device_by_id = {device.get("id"): device for device in _devices(ir)}
    interface_ids = set(interface_owner)
    for index, pool in enumerate(services.get("dhcp_pools") or []):
        if pool.get("segment_id") not in segment_ids:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"DHCP pool {pool.get('pool_id')} references unknown segment", f"/services/dhcp_pools/{index}/segment_id")
            )
        if pool.get("server_device_id") not in device_by_id:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"DHCP pool {pool.get('pool_id')} references unknown server", f"/services/dhcp_pools/{index}/server_device_id")
            )
    for index, rule in enumerate(services.get("nat_rules") or []):
        if rule.get("device_id") not in device_by_id:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"NAT rule {rule.get('rule_id')} references unknown device", f"/services/nat_rules/{index}/device_id")
            )
        for key in ("inside_interface_id", "outside_interface_id"):
            if rule.get(key) not in interface_ids:
                findings.append(
                    Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"NAT rule {rule.get('rule_id')} references unknown interface {rule.get(key)}", f"/services/nat_rules/{index}/{key}")
                )
        if rule.get("match_acl_id") is not None and rule.get("match_acl_id") not in acl_ids:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"NAT rule {rule.get('rule_id')} references unknown ACL", f"/services/nat_rules/{index}/match_acl_id")
            )
    for index, acl in enumerate(services.get("acls") or []):
        if acl.get("device_id") not in device_by_id:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"ACL {acl.get('acl_id')} references unknown device", f"/services/acls/{index}/device_id")
            )
        if acl.get("application_interface_id") not in interface_ids:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"ACL {acl.get('acl_id')} references unknown interface", f"/services/acls/{index}/application_interface_id")
            )
    routing = services.get("routing") or {}
    for index, route in enumerate(routing.get("static_routes") or []):
        if route.get("device_id") not in device_by_id:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"Static route {route.get('route_id')} references unknown device", f"/services/routing/static_routes/{index}/device_id")
            )
    for index, process in enumerate(routing.get("ospf_processes") or []):
        if process.get("device_id") not in device_by_id:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"OSPF process references unknown device", f"/services/routing/ospf_processes/{index}/device_id")
            )
        for passive_index, interface_id in enumerate(process.get("passive_interface_ids") or []):
            if interface_id not in interface_ids:
                findings.append(
                    Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"OSPF passive interface {interface_id} does not exist", f"/services/routing/ospf_processes/{index}/passive_interface_ids/{passive_index}")
                )
    for index, ssid in enumerate(services.get("wireless") or []):
        if ssid.get("access_point_id") not in device_by_id:
            findings.append(
                Finding("IR_DANGLING_REFERENCE", Severity.ERROR, f"SSID {ssid.get('ssid_id')} references unknown access point", f"/services/wireless/{index}/access_point_id")
            )

    version = (ir.get("target") or {}).get("packet_tracer_version", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(version)):
        findings.append(
            Finding("IR_VERSION_NOT_EXACT", Severity.ERROR, f"Target Packet Tracer version must be exact, got {version!r}", "/target/packet_tracer_version")
        )
    if (ir.get("provenance") or {}).get("source_llm_provider") is not None:
        findings.append(
            Finding("IR_PROVIDER_DEPENDENCY", Severity.ERROR, "IR provenance must not name an LLM provider", "/provenance/source_llm_provider")
        )
    validation = ir.get("validation") or {}
    if validation.get("status") in ("pass", "pass_with_warnings") and validation.get("blocking_rule_ids"):
        findings.append(
            Finding("IR_VALIDATION_INCONSISTENT", Severity.ERROR, "Validation status passes with blocking rule IDs", "/validation")
        )
    if not (ir.get("commercial") or {}).get("entitlement_decision_id"):
        findings.append(
            Finding("IR_ENTITLEMENT_MISSING", Severity.WARNING, "No entitlement decision reference", "/commercial/entitlement_decision_id")
        )
    return findings


def _merged_intervals(prefixes: list[str]) -> list[tuple[int, int]]:
    intervals: list[tuple[int, int]] = []
    for prefix in prefixes:
        try:
            network = ipaddress.ip_network(prefix, strict=False)
        except (ValueError, TypeError):
            continue
        intervals.append((int(network.network_address), int(network.broadcast_address)))
    intervals.sort()
    merged: list[tuple[int, int]] = []
    for start, end in intervals:
        if merged and start <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _covered(intervals: list[tuple[int, int]], starts: list[int], address: int) -> bool:
    index = bisect.bisect_right(starts, address) - 1
    return index >= 0 and address <= intervals[index][1]


def detect_missing_requirements(ir: dict) -> list[Finding]:
    findings: list[Finding] = []
    target = ir.get("target") or {}
    if not target.get("packet_tracer_version"):
        findings.append(Finding("IR_MISSING_TARGET_VERSION", Severity.ERROR, "Target Packet Tracer version is missing", "/target/packet_tracer_version"))
    if not target.get("output_formats"):
        findings.append(Finding("IR_MISSING_OUTPUT", Severity.ERROR, "No output format requested", "/target/output_formats"))

    segment_prefixes = []
    for segment in ir.get("segments") or []:
        if segment.get("ipv4_prefix"):
            segment_prefixes.append(segment["ipv4_prefix"])
    addressing_prefixes = [n.get("prefix") for n in (ir.get("addressing") or {}).get("ipv4_networks") or []]
    intervals = _merged_intervals([prefix for prefix in addressing_prefixes if prefix])
    interval_starts = [start for start, _ in intervals]

    for device in _devices(ir):
        if not device.get("interfaces"):
            findings.append(
                Finding(
                    "IR_INTERFACES_MISSING",
                    Severity.WARNING,
                    f"Device {device.get('id')} has no interfaces; links and configuration cannot be generated",
                    f"/devices/{device.get('id')}/interfaces",
                )
            )
        for interface in device.get("interfaces") or []:
            if interface.get("mode") == "access" and interface.get("vlan_id") is None:
                findings.append(
                    Finding(
                        "IR_ACCESS_VLAN_MISSING",
                        Severity.ERROR,
                        f"Access interface {interface.get('id')} has no VLAN",
                        f"/devices/{device.get('id')}/interfaces/{interface.get('id')}/vlan_id",
                    )
                )
            ipv4 = interface.get("ipv4")
            if ipv4 and intervals:
                address = ipv4.get("address")
                try:
                    address_int = int(ipaddress.ip_address(address))
                except (ValueError, TypeError):
                    address_int = None
                if address_int is not None and not _covered(intervals, interval_starts, address_int):
                    findings.append(
                        Finding(
                            "IR_ADDRESS_UNASSIGNED",
                            Severity.ERROR,
                            f"Interface address {address} belongs to no configured subnet",
                            f"/devices/{device.get('id')}/interfaces/{interface.get('id')}/ipv4",
                        )
                    )
    for segment in ir.get("segments") or []:
        prefix = segment.get("ipv4_prefix")
        if prefix and addressing_prefixes and prefix not in addressing_prefixes:
            findings.append(
                Finding(
                    "IR_SEGMENT_NOT_IN_ADDRESSING",
                    Severity.WARNING,
                    f"Segment {segment.get('id')} prefix {prefix} is absent from the addressing plan",
                    f"/segments/{segment.get('id')}",
                )
            )
    for index, network in enumerate((ir.get("addressing") or {}).get("ipv4_networks") or []):
        if network.get("gateway") is None and network.get("prefix"):
            findings.append(
                Finding(
                    "IR_GATEWAY_MISSING",
                    Severity.INFO,
                    f"No gateway set for {network.get('prefix')}",
                    f"/addressing/ipv4_networks/{index}/gateway",
                )
            )
    return findings


def semantic_findings(ir: dict) -> list[Finding]:
    findings = []
    findings.extend(check_invariants(ir))
    findings.extend(detect_missing_requirements(ir))
    findings.extend(track_assumptions(ir))
    return findings
