"""The 24 validation rules from the knowledge base.

Each function takes a ValidationContext and returns findings. A rule that
lacks required evidence returns a SKIP finding, never a silent pass.
"""
from __future__ import annotations

import ipaddress
import re
from collections import Counter

from ..errors import Finding, Severity
from ..networking import addressing, dhcp, nat, ospf, routing, vlan
from .context import ValidationContext


def _skip(code: str, message: str) -> list[Finding]:
    return [Finding(code, Severity.SKIP, message)]


def _interfaces(context: ValidationContext):
    for device in context.topology.devices.values():
        for interface in device.interfaces.values():
            yield device, interface


def _segments(context: ValidationContext) -> list[dict]:
    return [segment.__dict__ for segment in context.topology.segments.values()]


def _addressing(context: ValidationContext) -> list[dict]:
    return list((context.ir.get("addressing") or {}).get("ipv4_networks") or [])


def _declared_vlan_ids(context: ValidationContext) -> set[int]:
    return {segment.vlan_id for segment in context.topology.segments.values() if segment.vlan_id is not None}


def _dhcp_pools(context: ValidationContext) -> list[dhcp.DhcpPool]:
    pools = []
    for pool in (context.ir.get("services") or {}).get("dhcp_pools") or []:
        pools.append(
            dhcp.DhcpPool(
                pool_id=pool["pool_id"],
                network=pool["network"],
                mask=pool["mask"],
                gateway=pool["gateway"],
                range_start=pool["range_start"],
                range_end=pool["range_end"],
                dns_servers=tuple(pool.get("dns_servers") or ()),
                exclusions=tuple(pool.get("exclusions") or ()),
                server_device_id=pool.get("server_device_id", ""),
                segment_id=pool.get("segment_id", ""),
            )
        )
    return pools


# -- addressing ----------------------------------------------------------

def ip_001(context: ValidationContext) -> list[Finding]:
    entries = [(device.id, interface.id, interface.ipv4_address) for device, interface in _interfaces(context)]
    return addressing.detect_duplicates(entries)


def ip_002(context: ValidationContext) -> list[Finding]:
    entries = [
        (device.id, interface.id, interface.ipv4_address, interface.prefix_length)
        for device, interface in _interfaces(context)
    ]
    findings = addressing.validate_interface_addresses(entries)
    networks = []
    for index, network in enumerate(_addressing(context)):
        try:
            networks.append((network.get("segment_id", str(index)), ipaddress.ip_network(network["prefix"], strict=False)))
        except (ValueError, KeyError, TypeError) as exc:
            findings.append(Finding("IP_INVALID_PREFIX", Severity.ERROR, f"Invalid addressing prefix: {exc}"))
    if not networks:
        return findings + _skip("IP_NO_ADDRESSING", "No addressing plan supplied; subnet membership not evaluated")

    vlan_prefixes: dict[int, list[ipaddress.IPv4Network]] = {}
    for segment in _segments(context):
        if segment.get("vlan_id") is not None and segment.get("ipv4_prefix"):
            try:
                vlan_prefixes.setdefault(int(segment["vlan_id"]), []).append(ipaddress.ip_network(segment["ipv4_prefix"], strict=False))
            except ValueError:
                continue

    for device, interface in _interfaces(context):
        if not interface.ipv4_address:
            continue
        try:
            address = ipaddress.ip_address(interface.ipv4_address)
        except ValueError:
            continue
        candidates = vlan_prefixes.get(interface.vlan_id) if interface.vlan_id is not None else None
        if not candidates:
            candidates = [network for _, network in networks]
        matches = [network for network in candidates if address in network]
        if not matches:
            findings.append(
                Finding(
                    "IP_SUBNET_MEMBERSHIP",
                    Severity.ERROR,
                    f"{device.id}/{interface.id}: {address} is outside its intended subnet",
                    f"/devices/{device.id}/interfaces/{interface.id}",
                )
            )
        elif len(matches) > 1:
            findings.append(
                Finding(
                    "IP_SUBNET_AMBIGUOUS",
                    Severity.WARNING,
                    f"{device.id}/{interface.id}: {address} matches {len(matches)} overlapping subnets",
                    f"/devices/{device.id}/interfaces/{interface.id}",
                )
            )
    return findings


def ip_003(context: ValidationContext) -> list[Finding]:
    networks = [(entry.get("segment_id", str(index)), entry.get("prefix")) for index, entry in enumerate(_addressing(context))]
    if not networks:
        networks = [(segment.get("id"), segment.get("ipv4_prefix")) for segment in _segments(context) if segment.get("ipv4_prefix")]
    if not networks:
        return _skip("IP_NO_PREFIXES", "No IPv4 prefixes to compare")
    return addressing.detect_overlaps([(str(a), str(b)) for a, b in networks])


def ip_004(context: ValidationContext) -> list[Finding]:
    findings: list[Finding] = []
    checked = 0
    for index, entry in enumerate(_addressing(context)):
        gateway = entry.get("gateway")
        if gateway is None:
            continue
        checked += 1
        try:
            network = ipaddress.ip_network(entry["prefix"], strict=True)
        except (ValueError, KeyError, TypeError) as exc:
            findings.append(Finding("IP_INVALID_PREFIX", Severity.ERROR, f"Invalid prefix for gateway check: {exc}"))
            continue
        try:
            address = ipaddress.ip_address(gateway)
        except ValueError:
            findings.append(Finding("IP_GATEWAY_INVALID", Severity.ERROR, f"Invalid gateway {gateway!r}", f"/addressing/ipv4_networks/{index}/gateway"))
            continue
        if address not in network:
            findings.append(Finding("IP_GATEWAY_OUTSIDE", Severity.ERROR, f"Gateway {address} is outside {network}", f"/addressing/ipv4_networks/{index}/gateway"))
        elif network.prefixlen < 31 and address in (network.network_address, network.broadcast_address):
            findings.append(Finding("IP_GATEWAY_UNUSABLE", Severity.ERROR, f"Gateway {address} is the network/broadcast address of {network}", f"/addressing/ipv4_networks/{index}/gateway"))
    if checked == 0:
        return _skip("IP_NO_GATEWAYS", "No gateways declared")
    return findings


# -- topology -------------------------------------------------------------

def top_001(context: ValidationContext) -> list[Finding]:
    findings: list[Finding] = []
    for link in context.topology.links.values():
        for side in ("a", "b"):
            device_id = getattr(link, f"{side}_device")
            interface_id = getattr(link, f"{side}_interface")
            device = context.topology.devices.get(device_id)
            if device is None:
                findings.append(Finding("TOP_UNKNOWN_DEVICE", Severity.ERROR, f"Link {link.id} references unknown device {device_id}", f"/links/{link.id}"))
            elif interface_id not in device.interfaces:
                findings.append(Finding("TOP_UNKNOWN_INTERFACE", Severity.ERROR, f"Link {link.id} references unknown interface {interface_id} on {device_id}", f"/links/{link.id}"))
    return findings


def top_002(context: ValidationContext) -> list[Finding]:
    if context.interface_capacities is None:
        return _skip("TOP_CAPACITY_UNKNOWN", "Interface capacity evidence not supplied")
    counts = Counter()
    for link in context.topology.links.values():
        counts[link.a_interface] += 1
        counts[link.b_interface] += 1
    if not counts:
        return _skip("TOP_NO_LINKS", "No links to check")
    findings: list[Finding] = []
    for interface_id, count in sorted(counts.items()):
        capacity = context.interface_capacities.get(interface_id)
        if capacity is None:
            findings.append(Finding("TOP_CAPACITY_UNKNOWN", Severity.SKIP, f"Capacity of {interface_id} is unknown"))
        elif count > capacity:
            findings.append(Finding("TOP_CAPACITY_EXCEEDED", Severity.ERROR, f"{interface_id} has {count} links; capacity is {capacity}"))
    return findings


def top_003(context: ValidationContext) -> list[Finding]:
    findings: list[Finding] = []
    ir = context.ir
    device_ids = [device.get("id") for device in ir.get("devices") or []]
    interface_ids = [interface.get("id") for device in ir.get("devices") or [] for interface in device.get("interfaces") or []]
    link_ids = [link.get("id") for link in ir.get("links") or []]
    segment_ids = [segment.get("id") for segment in ir.get("segments") or []]
    for label, values in (("device", device_ids), ("interface", interface_ids), ("link", link_ids), ("segment", segment_ids)):
        duplicates = sorted({value for value, count in Counter(values).items() if count > 1})
        for value in duplicates:
            findings.append(Finding("TOP_DUPLICATE_ID", Severity.ERROR, f"Duplicate {label} ID {value}"))
    return findings


def top_004(context: ValidationContext) -> list[Finding]:
    declared = _declared_vlan_ids(context)
    findings: list[Finding] = []
    for segment in context.topology.segments.values():
        if segment.kind == "vlan" and segment.vlan_id is None:
            findings.append(Finding("TOP_VLAN_SEGMENT_MISSING_ID", Severity.ERROR, f"VLAN segment {segment.id} has no VLAN ID", f"/segments/{segment.id}"))
    for device, interface in _interfaces(context):
        if interface.vlan_id is not None and interface.vlan_id not in declared:
            findings.append(
                Finding(
                    "TOP_UNDECLARED_VLAN",
                    Severity.ERROR,
                    f"{device.id}/{interface.id} references undeclared VLAN {interface.vlan_id}",
                    f"/devices/{device.id}/interfaces/{interface.id}/vlan_id",
                )
            )
    return findings


# -- switching -------------------------------------------------------------

def sw_001(context: ValidationContext) -> list[Finding]:
    declared = _declared_vlan_ids(context)
    findings: list[Finding] = []
    for device, interface in _interfaces(context):
        if interface.mode != "access":
            continue
        if interface.vlan_id is None:
            findings.append(Finding("SW_ACCESS_VLAN_MISSING", Severity.ERROR, f"{device.id}/{interface.id}: access port has no VLAN"))
        elif interface.vlan_id not in declared:
            findings.append(Finding("SW_ACCESS_VLAN_UNKNOWN", Severity.ERROR, f"{device.id}/{interface.id}: VLAN {interface.vlan_id} is not declared"))
    return findings


def sw_002(context: ValidationContext) -> list[Finding]:
    if context.trunk_policies is None:
        return _skip("SW_TRUNK_POLICY_UNKNOWN", "Trunk policies not supplied")
    if not context.trunk_policies:
        return _skip("SW_NO_TRUNKS", "No trunks supplied")
    findings = vlan.validate_trunk_policies(context.trunk_policies, _declared_vlan_ids(context))
    relevant = {"TRUNK_ENCAP_MISMATCH", "TRUNK_ENCAP_UNSUPPORTED", "TRUNK_SAME_INTERFACE"}
    return [finding for finding in findings if finding.code in relevant]


def sw_003(context: ValidationContext) -> list[Finding]:
    if context.trunk_policies is None:
        return _skip("SW_TRUNK_POLICY_UNKNOWN", "Trunk policies not supplied")
    if not context.trunk_policies:
        return _skip("SW_NO_TRUNKS", "No trunks supplied")
    findings = vlan.validate_trunk_policies(context.trunk_policies, _declared_vlan_ids(context))
    relevant = {"TRUNK_NATIVE_MISMATCH", "TRUNK_NATIVE_NOT_ALLOWED"}
    return [finding for finding in findings if finding.code in relevant]


def sw_004(context: ValidationContext) -> list[Finding]:
    engine = context.engine
    targets: list[int | None] = sorted(_declared_vlan_ids(context)) or [None]
    findings: list[Finding] = []
    cycles_found = 0
    for target in targets:
        for cycle in engine.layer2_cycles(target):
            cycles_found += 1
            path = " -> ".join(cycle)
            if context.stp_evidence:
                findings.append(Finding("SW_LOOP_RISK", Severity.WARNING, f"Layer 2 cycle in VLAN {target}: {path}; STP evidence exists but behavior is unverified"))
            else:
                findings.append(Finding("SW_LOOP_NO_STP", Severity.ERROR, f"Layer 2 cycle in VLAN {target} without loop-prevention evidence: {path}"))
    if cycles_found == 0:
        findings.append(Finding("SW_NO_LOOP", Severity.INFO, "No Layer 2 cycle detected in the supplied graph"))
    return findings


# -- routing ---------------------------------------------------------------

def _connected_networks(context: ValidationContext) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for device in context.topology.devices.values():
        result[device.id] = [
            f"{interface.ipv4_address}/{interface.prefix_length}"
            for interface in device.interfaces.values()
            if interface.ipv4_address and interface.prefix_length is not None
        ]
    return result


def _device_addresses(context: ValidationContext) -> dict[str, set[str]]:
    return {
        device.id: {interface.ipv4_address for interface in device.interfaces.values() if interface.ipv4_address}
        for device in context.topology.devices.values()
    }


def _static_routes(context: ValidationContext) -> list[routing.StaticRoute]:
    routes = []
    for route in (context.ir.get("services") or {}).get("routing", {}).get("static_routes") or []:
        routes.append(
            routing.StaticRoute(
                route_id=route["route_id"],
                device_id=route["device_id"],
                destination=route["destination"],
                next_hop=route["next_hop"],
                admin_distance=route.get("admin_distance", 1),
            )
        )
    return routes


def rt_001(context: ValidationContext) -> list[Finding]:
    routes = _static_routes(context)
    if not routes:
        return _skip("RT_NO_STATIC_ROUTES", "No static routes supplied")
    return routing.validate_static_routes(routes, _connected_networks(context), _device_addresses(context))


def _ospf_processes(context: ValidationContext) -> list[ospf.OspfProcess]:
    processes = []
    for process in (context.ir.get("services") or {}).get("routing", {}).get("ospf_processes") or []:
        processes.append(
            ospf.OspfProcess(
                process_id=process["process_id"],
                device_id=process["device_id"],
                router_id=process["router_id"],
                areas=tuple(process.get("areas") or ()),
                passive_interface_ids=tuple(process.get("passive_interface_ids") or ()),
            )
        )
    return processes


def rt_002(context: ValidationContext) -> list[Finding]:
    processes = _ospf_processes(context)
    if not processes:
        return _skip("RT_NO_OSPF", "No OSPF processes supplied")
    return ospf.validate_router_ids(processes)


def rt_003(context: ValidationContext) -> list[Finding]:
    processes = _ospf_processes(context)
    if not processes:
        return _skip("RT_NO_OSPF", "No OSPF processes supplied")
    if context.interface_areas is None:
        return _skip("RT_OSPF_AREA_UNKNOWN", "Interface-to-area mapping not supplied")
    findings: list[Finding] = []
    interfaces = []
    for device, interface in _interfaces(context):
        area = context.interface_areas.get(interface.id)
        if area is None:
            continue
        interfaces.append(ospf.OspfInterface(interface.id, device.id, area, interface.ipv4_address, interface.prefix_length))
    for interface_id in context.interface_areas:
        if interface_id not in {interface.id for _, interface in _interfaces(context)}:
            findings.append(Finding("RT_OSPF_UNKNOWN_INTERFACE", Severity.ERROR, f"Area mapping references unknown interface {interface_id}"))
    findings.extend(ospf.validate_area_consistency(processes, interfaces, context.ospf_adjacencies))
    return findings


# -- services --------------------------------------------------------------

def svc_001(context: ValidationContext) -> list[Finding]:
    pools = _dhcp_pools(context)
    if not pools:
        return _skip("SVC_NO_DHCP", "No DHCP pools supplied")
    findings = dhcp.validate_pools(pools)
    return [finding for finding in findings if finding.code in ("DHCP_POOL_OVERLAP", "DHCP_DUPLICATE_POOL")]


def svc_002(context: ValidationContext) -> list[Finding]:
    pools = _dhcp_pools(context)
    if not pools:
        return _skip("SVC_NO_DHCP", "No DHCP pools supplied")
    findings = dhcp.validate_pools(pools)
    relevant = {"DHCP_GATEWAY_OUTSIDE", "DHCP_GATEWAY_UNUSABLE", "DHCP_GATEWAY_IN_RANGE"}
    return [finding for finding in findings if finding.code in relevant]


def svc_003(context: ValidationContext) -> list[Finding]:
    rules = []
    interfaces_by_device: dict[str, set[str]] = {}
    inside_prefixes: list[str] = []
    outside_prefixes: list[str] = []
    for device in context.topology.devices.values():
        interfaces_by_device[device.id] = set(device.interfaces)
    for rule in (context.ir.get("services") or {}).get("nat_rules") or []:
        rules.append(
            nat.NatRule(
                rule_id=rule["rule_id"],
                device_id=rule["device_id"],
                type=rule["type"],
                inside_interface_id=rule["inside_interface_id"],
                outside_interface_id=rule["outside_interface_id"],
                match_acl_id=rule.get("match_acl_id"),
                public_pool=tuple(rule.get("public_pool") or ()),
            )
        )
        device = context.topology.devices.get(rule["device_id"])
        if device:
            for key, bucket in (("inside_interface_id", inside_prefixes), ("outside_interface_id", outside_prefixes)):
                interface = device.interfaces.get(rule[key])
                if interface and interface.ipv4_address and interface.prefix_length is not None:
                    bucket.append(f"{interface.ipv4_address}/{interface.prefix_length}")
    if not rules:
        return _skip("SVC_NO_NAT", "No NAT rules supplied")
    acl_ids = {acl["acl_id"] for acl in (context.ir.get("services") or {}).get("acls") or []}
    return nat.validate_nat_rules(rules, interfaces_by_device, acl_ids, tuple(inside_prefixes), tuple(outside_prefixes))


# -- device, interface, configuration --------------------------------------

def dev_001(context: ValidationContext) -> list[Finding]:
    if context.catalogue is None:
        return _skip("DEV_CATALOGUE_UNKNOWN", "Device catalogue not supplied")
    findings: list[Finding] = []
    for device in context.topology.devices.values():
        record = context.catalogue.get(device.catalogue_id)
        if record is None:
            findings.append(Finding("DEV_NOT_IN_CATALOGUE", Severity.ERROR, f"Device {device.id} ({device.catalogue_id}) is not in the catalogue"))
            continue
        status = record.compatibility_status
        if status == "verified":
            has_tests = any(feature.get("test_ids") for feature in record.features)
            if not has_tests:
                findings.append(Finding("DEV_VERIFIED_NO_TEST", Severity.ERROR, f"Device {device.id} is marked verified but has no test evidence"))
        elif status == "documented":
            findings.append(Finding("DEV_DOCUMENTED_ONLY", Severity.WARNING, f"Device {device.id} is documented but not verified in Packet Tracer"))
        elif status == "unsupported":
            findings.append(Finding("DEV_UNSUPPORTED", Severity.ERROR, f"Device {device.id} is unsupported"))
        else:
            findings.append(Finding("DEV_STATUS_UNKNOWN", Severity.ERROR, f"Device {device.id} has status {status!r}; automatic generation is blocked"))
    return findings


def if_001(context: ValidationContext) -> list[Finding]:
    if context.catalogue is None:
        return _skip("IF_CATALOGUE_UNKNOWN", "Device catalogue not supplied")
    findings: list[Finding] = []
    unknown_devices: set[str] = set()
    checked = 0
    for device, interface in _interfaces(context):
        record = context.catalogue.get(device.catalogue_id)
        if record is None:
            continue
        names = record.interface_names()
        if names is None:
            unknown_devices.add(device.id)
            continue
        checked += 1
        if interface.name not in names:
            findings.append(
                Finding(
                    "IF_INTERFACE_NOT_IN_CATALOGUE",
                    Severity.ERROR,
                    f"{device.id}/{interface.id}: interface {interface.name} is not in the catalogue record",
                    f"/devices/{device.id}/interfaces/{interface.id}",
                )
            )
    for device_id in sorted(unknown_devices):
        findings.append(Finding("IF_INVENTORY_UNKNOWN", Severity.SKIP, f"Interface inventory for {device_id} is unknown"))
    if checked == 0 and not unknown_devices:
        findings.append(Finding("IF_NO_INTERFACES", Severity.SKIP, "No interfaces to check"))
    return findings


def cfg_001(context: ValidationContext) -> list[Finding]:
    if context.configuration_plan is None:
        return _skip("CFG_PLAN_UNKNOWN", "Configuration plan not supplied")
    plan = context.configuration_plan
    findings: list[Finding] = []
    device_ids = set(context.topology.devices)
    section_ids: set[str] = set()
    for section in plan.sections:
        if section.section_id in section_ids:
            findings.append(Finding("CFG_DUPLICATE_SECTION", Severity.ERROR, f"Duplicate section {section.section_id}"))
        section_ids.add(section.section_id)
        if section.device_id not in device_ids:
            findings.append(Finding("CFG_UNKNOWN_DEVICE", Severity.ERROR, f"Section {section.section_id} references unknown device {section.device_id}"))
        for line in section.lines:
            if not line.capability:
                findings.append(Finding("CFG_LINE_NO_CAPABILITY", Severity.ERROR, f"Line {line.text!r} has no capability reference"))
    for source, status in plan.source_status.items():
        if status not in ("emitted", "blocked"):
            findings.append(Finding("CFG_SOURCE_INVALID_STATUS", Severity.ERROR, f"Source {source} has status {status!r}"))
    findings.extend(finding for finding in plan.findings if finding.code == "CONFIG_SOURCE_UNACCOUNTED")
    return findings


# -- output ----------------------------------------------------------------

def out_001(context: ValidationContext) -> list[Finding]:
    outputs = (context.ir.get("target") or {}).get("output_formats") or []
    if "pkt" not in outputs:
        return _skip("OUT_PKT_NOT_REQUESTED", "PKT output not requested")
    if context.entitlements is None:
        return _skip("OUT_ENTITLEMENT_UNKNOWN", "Account entitlements not supplied")
    if "pkt_generation" not in context.entitlements:
        return [Finding("OUT_PKT_NOT_ENTITLED", Severity.ERROR, "Account lacks the pkt_generation entitlement")]
    return []


def out_002(context: ValidationContext) -> list[Finding]:
    outputs = (context.ir.get("target") or {}).get("output_formats") or []
    if "pka" not in outputs:
        return _skip("OUT_PKA_NOT_REQUESTED", "PKA output not requested")
    if context.entitlements is None:
        return _skip("OUT_ENTITLEMENT_UNKNOWN", "Account entitlements not supplied")
    if "pka_generation" not in context.entitlements:
        return [Finding("OUT_PKA_NOT_ENTITLED", Severity.ERROR, "PKA generation requires an upgraded plan (pka_generation entitlement)")]
    return []


def out_003(context: ValidationContext) -> list[Finding]:
    version = (context.ir.get("target") or {}).get("packet_tracer_version")
    if not version or not re.fullmatch(r"\d+\.\d+\.\d+", str(version)):
        return [Finding("OUT_VERSION_INVALID", Severity.ERROR, f"Exact Packet Tracer version required, got {version!r}")]
    if context.target_versions is None:
        return [Finding("OUT_VERSION_UNCHECKED", Severity.WARNING, "Version was not checked against the compatibility matrix")]
    if version not in context.target_versions:
        return [Finding("OUT_VERSION_UNKNOWN", Severity.ERROR, f"Packet Tracer {version} is not a recorded target version")]
    return []


RULES = {
    "IP-001": ip_001,
    "IP-002": ip_002,
    "IP-003": ip_003,
    "IP-004": ip_004,
    "TOP-001": top_001,
    "TOP-002": top_002,
    "TOP-003": top_003,
    "TOP-004": top_004,
    "SW-001": sw_001,
    "SW-002": sw_002,
    "SW-003": sw_003,
    "SW-004": sw_004,
    "RT-001": rt_001,
    "RT-002": rt_002,
    "RT-003": rt_003,
    "SVC-001": svc_001,
    "SVC-002": svc_002,
    "SVC-003": svc_003,
    "DEV-001": dev_001,
    "IF-001": if_001,
    "CFG-001": cfg_001,
    "OUT-001": out_001,
    "OUT-002": out_002,
    "OUT-003": out_003,
}
