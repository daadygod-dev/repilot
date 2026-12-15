"""Requirements extraction and IR compilation.

This is a deterministic subset parser, not an LLM. It demonstrates that a
constrained natural-language request can become structured requirements and a
schema-valid IR without depending on any model provider. Anything it cannot
derive becomes an explicit open question rather than an invented fact.
"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..canonical import sha256_text
from ..errors import EngineeringError
from ..limits import DEFAULT_LIMITS, Limits
from ..security import redact_secrets

ROLE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bmultilayer\s+switch(?:es)?\b", re.I), "multilayer_switch"),
    (re.compile(r"\bwireless\s+routers?\b", re.I), "wireless_router"),
    (re.compile(r"\baccess\s+points?\b", re.I), "access_point"),
    (re.compile(r"\brouters?\b", re.I), "router"),
    (re.compile(r"\bswitch(?:es)?\b", re.I), "switch"),
    (re.compile(r"\blaptops?\b", re.I), "laptop"),
    (re.compile(r"\bpcs?\b|\bdesktops?\b|\bcomputers?\b", re.I), "pc"),
    (re.compile(r"\bservers?\b", re.I), "server"),
]

CATALOGUE_BY_ROLE = {
    "router": "PT-ROUTER-GENERIC",
    "switch": "PT-SWITCH-GENERIC",
    "multilayer_switch": "PT-MULTILAYER-SWITCH-GENERIC",
    "pc": "PT-PC-DESKTOP-GENERIC",
    "laptop": "PT-LAPTOP-GENERIC",
    "server": "PT-SERVER-GENERIC",
    "access_point": "PT-ACCESS-POINT-GENERIC",
    "wireless_router": "PT-WIRELESS-ROUTER-GENERIC",
}

ROLE_ABBREV = {
    "router": "R",
    "switch": "SW",
    "multilayer_switch": "MSW",
    "pc": "PC",
    "laptop": "LT",
    "server": "SRV",
    "access_point": "AP",
    "wireless_router": "WRT",
}

SUBNET_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3}/\d{1,2})\b")
VLAN_RE = re.compile(r"\bvlan\s+(\d{1,4})(?:\s+(?:named|name)\s+([A-Za-z0-9_-]+))?", re.I)
OSPF_RE = re.compile(r"\bospf(?:\s+(?:in\s+)?area\s+(\d+))?", re.I)
OUTPUT_RE = re.compile(r"\boutput\s+(?:a\s+|an\s+)?(pkt|pka|both)\b", re.I)
FORMAT_RE = re.compile(r"\.(pkt|pka)\b", re.I)
VERSION_RE = re.compile(r"packet\s*tracer\s*(?:version\s*)?(\d+\.\d+\.\d+)", re.I)
DHCP_RE = re.compile(r"\bdhcp\b", re.I)
FILLER = re.compile(r"^(please|build|create|design|make|set up|setup|configure|use|with)\b", re.I)


@dataclass
class Requirements:
    raw_text: str
    device_counts: dict[str, int] = field(default_factory=dict)
    subnets: list[str] = field(default_factory=list)
    vlans: list[tuple[int, str | None]] = field(default_factory=list)
    ospf_areas: list[int] = field(default_factory=list)
    dhcp: bool = False
    output_formats: list[str] = field(default_factory=list)
    packet_tracer_version: str | None = None
    assumptions: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    unrecognized: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    unsupported_requests: list[str] = field(default_factory=list)
    requested_interfaces: list[str] = field(default_factory=list)

    @property
    def device_total(self) -> int:
        return sum(self.device_counts.values())

    @property
    def has_blocking_issues(self) -> bool:
        return bool(self.contradictions)


def parse_requirements(text: str, limits: Limits = DEFAULT_LIMITS) -> Requirements:
    if not isinstance(text, str):
        raise EngineeringError("REQ_INVALID_INPUT", f"Requirements must be text, got {type(text).__name__}")
    if len(text) > limits.max_request_chars:
        raise EngineeringError(
            "REQ_TEXT_TOO_LARGE",
            f"Request is {len(text)} characters; limit is {limits.max_request_chars}",
            details={"limit": limits.max_request_chars, "actual": len(text)},
        )
    result = Requirements(raw_text=text)
    working = text

    for pattern, role in ROLE_PATTERNS:
        for match in list(pattern.finditer(working)):
            prefix = working[max(0, match.start() - 8):match.start()]
            number = re.search(r"(\d+)\s*(?:x\s*)?$", prefix)
            if not number:
                continue
            count = int(number.group(1))
            if count < 1:
                continue
            result.device_counts[role] = result.device_counts.get(role, 0) + count
        working = pattern.sub(" ", working)

    if result.device_total > limits.max_requested_devices:
        raise EngineeringError(
            "REQ_TOO_MANY_DEVICES",
            f"Request asks for {result.device_total} devices; limit is {limits.max_requested_devices}",
            details={"limit": limits.max_requested_devices, "actual": result.device_total},
        )

    for subnet in dict.fromkeys(SUBNET_RE.findall(text)):
        result.subnets.append(subnet)
    for vlan_id, name in VLAN_RE.findall(text):
        entry = (int(vlan_id), name or None)
        if entry not in result.vlans:
            result.vlans.append(entry)
    for area in OSPF_RE.findall(text):
        if area:
            if int(area) not in result.ospf_areas:
                result.ospf_areas.append(int(area))
        elif not result.ospf_areas and "OSPF requested without an area; area assignment is required." not in result.open_questions:
            result.open_questions.append("OSPF requested without an area; area assignment is required.")
    result.dhcp = bool(DHCP_RE.search(text))

    outputs: list[str] = []
    output_match = OUTPUT_RE.search(text)
    if output_match:
        value = output_match.group(1).lower()
        outputs = ["pkt", "pka"] if value == "both" else [value]
    else:
        outputs = sorted({match.lower() for match in FORMAT_RE.findall(text)})
    if not outputs:
        outputs = ["pkt"]
        result.assumptions.append("Default output is .pkt because it is the format included in the free plan.")
    result.output_formats = outputs

    version_match = VERSION_RE.search(text)
    if version_match:
        result.packet_tracer_version = version_match.group(1)
    else:
        result.open_questions.append("Exact Packet Tracer target version is required before compatibility checks.")

    if result.ospf_areas and result.device_counts.get("router", 0) == 0 and result.device_counts.get("multilayer_switch", 0) == 0:
        result.open_questions.append("OSPF requires a router or multilayer switch; none was requested.")
    if result.dhcp and not result.subnets:
        result.open_questions.append("DHCP requires at least one IPv4 subnet.")
    if result.dhcp:
        result.open_questions.append("DHCP server device, gateway, and address ranges are not derived automatically.")

    for sentence in re.split(r"(?<=[.!?;])\s+|\n+", text):
        sentence = sentence.strip()
        if len(sentence) < 8:
            continue
        if any(
            pattern.search(sentence)
            for pattern in (SUBNET_RE, VLAN_RE, OSPF_RE, DHCP_RE, OUTPUT_RE, FORMAT_RE, VERSION_RE)
        ) or any(pattern.search(sentence) for pattern, _ in ROLE_PATTERNS):
            continue
        if FILLER.match(sentence):
            continue
        result.unrecognized.append(redact_secrets(sentence))
    for sentence in result.unrecognized:
        result.open_questions.append(f"Unrecognized requirement: {sentence}")
    _detect_design_issues(text, result)
    return result


_ROLE_WORDS = {
    "pc": "pc", "pcs": "pc",
    "router": "router", "routers": "router",
    "switch": "switch", "switches": "switch",
    "server": "server", "servers": "server",
    "laptop": "laptop", "laptops": "laptop",
}

_UNSUPPORTED_DEVICE_WORDS = (
    "hub", "bridge", "cloud", "modem", "printer", "phone", "asa", "firewall", "plc", "iot",
)

_UNSUPPORTED_FEATURES = (
    ("NAT/PAT", r"\b(?:nat|pat)\b"),
    ("ACL", r"\b(?:acl|access[- ]list)\b"),
    ("IPv6", r"\bipv6\b"),
    ("EIGRP", r"\beigrp\b"),
    ("BGP", r"\bbgp\b"),
    ("RIP", r"\brip\b"),
    ("HSRP", r"\bhsrp\b"),
    ("STP", r"\b(?:stp|spanning[- ]tree)\b"),
    ("VPN", r"\bvpn\b"),
    ("firewall policy", r"\bfirewall\b"),
    ("static routing request", r"\bstatic route\b"),
)

_INTERFACE_RE = re.compile(r"\b(?:Fa|Gi|Gig|G|Se|Serial)\d+(?:/\d+)+\b", re.I)


def _detect_design_issues(text: str, result: Requirements) -> None:
    networks: list[tuple[str, ipaddress.IPv4Network]] = []
    for subnet in result.subnets:
        try:
            networks.append((subnet, ipaddress.ip_network(subnet, strict=True)))
        except ValueError:
            result.contradictions.append(f"Subnet {subnet} is not a valid network prefix (host bits set or malformed).")
    for index, (name_a, net_a) in enumerate(networks):
        for name_b, net_b in networks[index + 1:]:
            if net_a.overlaps(net_b):
                result.contradictions.append(f"Subnets {name_a} and {name_b} overlap.")

    names: dict[int, str] = {}
    for vlan_id, name in result.vlans:
        if name and vlan_id in names and names[vlan_id] != name:
            result.contradictions.append(f"VLAN {vlan_id} is named both {names[vlan_id]!r} and {name!r}.")
        if name:
            names[vlan_id] = name

    for match in re.finditer(r"\bno\s+(pcs?|routers?|switches?|servers?|laptops?)\b", text, re.I):
        role = _ROLE_WORDS.get(match.group(1).lower())
        if role and result.device_counts.get(role, 0) > 0:
            result.contradictions.append(f"Request says no {match.group(1)} but also requests {result.device_counts[role]}.")

    if result.packet_tracer_version:
        major = int(result.packet_tracer_version.split(".")[0])
        if major not in (8, 9):
            result.contradictions.append(f"Packet Tracer {result.packet_tracer_version} is outside the supported 8.x/9.x families.")

    if networks:
        capacity = sum(net.num_addresses - 2 for _, net in networks if net.prefixlen < 31)
        host_devices = sum(result.device_counts.get(role, 0) for role in ("pc", "laptop", "server", "access_point", "wireless_router"))
        if host_devices > capacity:
            result.contradictions.append(f"{host_devices} host devices exceed {capacity} usable addresses across the requested subnets.")

    for word in _UNSUPPORTED_DEVICE_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", text, re.I):
            message = f"Device type {word!r} is not supported by the deterministic design compiler."
            result.unsupported_requests.append(message)
            result.open_questions.append(message + " Provide a structured design.")

    for label, pattern in _UNSUPPORTED_FEATURES:
        if re.search(pattern, text, re.I):
            message = f"Feature {label!r} is not derived automatically; provide a structured design."
            result.unsupported_requests.append(message)
            result.open_questions.append(message)

    for match in _INTERFACE_RE.finditer(text):
        value = match.group(0)
        result.requested_interfaces.append(value)
        message = f"Interface {value!r} was requested but no evidenced device interface record assigns it."
        result.unsupported_requests.append(message)
        result.open_questions.append(message)


def _default_design(requirements: Requirements) -> dict:
    devices = []
    index = 0
    for role, count in sorted(requirements.device_counts.items()):
        for _ in range(count):
            index += 1
            devices.append(
                {
                    "id": f"D{index}",
                    "site_id": None,
                    "catalogue_id": CATALOGUE_BY_ROLE[role],
                    "display_name": f"{ROLE_ABBREV[role]}{index}",
                    "role": role,
                    "model_name": None,
                    "interfaces": [],
                }
            )
    return {"devices": devices, "links": [], "segments": []}


def compile_ir(
    requirements: Requirements,
    design: dict | None = None,
    generation_id: str = "GEN-REQ-001",
    created_at: str | None = None,
    knowledge_base_version: str | None = None,
) -> dict:
    if requirements.contradictions:
        raise EngineeringError(
            "REQ_CONTRADICTIONS",
            "Requirements contain contradictions: " + " ".join(requirements.contradictions),
            details={"contradictions": list(requirements.contradictions)},
        )
    if requirements.device_total == 0:
        raise EngineeringError("REQ_NO_DEVICES", "No device counts were recognized; describe at least one device.")

    chosen = design or _default_design(requirements)
    devices = chosen.get("devices", [])
    links = chosen.get("links", [])
    segments = list(chosen.get("segments", []))
    raw_addressing = chosen.get("addressing", [])
    if isinstance(raw_addressing, dict):
        addressing = list(raw_addressing.get("ipv4_networks", []))
    else:
        addressing = list(raw_addressing)

    for index, subnet in enumerate(requirements.subnets):
        segment_id = f"NET{index + 1}"
        if not any(segment.get("id") == segment_id for segment in segments):
            segments.append(
                {
                    "id": segment_id,
                    "name": f"net-{index + 1}",
                    "kind": "subnet",
                    "vlan_id": None,
                    "ipv4_prefix": subnet,
                    "ipv4_gateway": None,
                }
            )
            addressing.append({"segment_id": segment_id, "prefix": subnet, "gateway": None, "dhcp_range": None, "exclusions": []})
    for vlan_id, name in requirements.vlans:
        segment_id = f"VLAN{vlan_id}"
        if not any(segment.get("id") == segment_id for segment in segments):
            segments.append(
                {
                    "id": segment_id,
                    "name": name or f"vlan-{vlan_id}",
                    "kind": "vlan",
                    "vlan_id": vlan_id,
                    "ipv4_prefix": None,
                    "ipv4_gateway": None,
                }
            )

    open_questions = list(dict.fromkeys(requirements.open_questions))
    assumptions = list(dict.fromkeys(requirements.assumptions))
    if any(not device.get("interfaces") for device in devices):
        assumptions.append("Interface inventory is not assigned by the requirements compiler; it must come from an evidenced device record.")

    ir = {
        "ir_version": "1.0",
        "generation_id": generation_id,
        "target": {
            "packet_tracer_version": requirements.packet_tracer_version or "0.0.0",
            "output_formats": requirements.output_formats,
            "compatibility_profile_id": "PENDING",
        },
        "request": {
            "request_id": f"REQ-{generation_id}",
            "requirements_ref": f"REQ-OBJ-{generation_id}",
            "assumptions": assumptions,
            "open_questions": open_questions,
        },
        "sites": list(chosen.get("sites", [])),
        "devices": devices,
        "links": links,
        "segments": segments,
        "addressing": {"ipv4_networks": addressing},
        "services": {
            "dhcp_pools": list(chosen.get("services", {}).get("dhcp_pools", [])),
            "nat_rules": list(chosen.get("services", {}).get("nat_rules", [])),
            "acls": list(chosen.get("services", {}).get("acls", [])),
            "routing": {
                "static_routes": list(chosen.get("services", {}).get("routing", {}).get("static_routes", [])),
                "ospf_processes": list(chosen.get("services", {}).get("routing", {}).get("ospf_processes", [])),
            },
            "wireless": list(chosen.get("services", {}).get("wireless", [])),
        },
        "validation": {"report_id": "PENDING", "status": "fail", "blocking_rule_ids": [], "findings_count": 0},
        "commercial": {"entitlement_decision_id": "PENDING", "credit_reservation_id": None},
        "provenance": {
            "created_at": created_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "generator": "ptgen-requirements-compiler/0.1.0",
            "source_llm_provider": None,
            "notes": [
                "Deterministic subset parser; no LLM was used.",
                f"request-sha256:{sha256_text(requirements.raw_text)}",
                *([f"knowledge-base-version:{knowledge_base_version}"] if knowledge_base_version else []),
            ],
        },
    }

    from ..validation.context import ValidationContext
    from ..validation.engine import validate as run_validation

    report = run_validation(ValidationContext.from_ir(ir))
    status = report.overall_status
    if open_questions and status == "pass":
        status = "pass_with_warnings"
    blocking = sorted({finding.details.get("rule_id", "") for finding in report.errors} - {""})
    ir["validation"] = {
        "report_id": f"VAL-{generation_id}",
        "status": status,
        "blocking_rule_ids": blocking,
        "findings_count": len(report.findings),
    }
    return ir
