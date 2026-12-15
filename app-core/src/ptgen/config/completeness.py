"""Configuration completeness checks.

Completeness means every planned object is accounted for - either emitted or
explicitly blocked. It does not mean every object was successfully configured.
"""
from __future__ import annotations

from ..errors import Finding, Severity
from ..topology.model import Topology


def planned_source_objects(ir: dict) -> list[str]:
    sources: list[str] = []
    for device in ir.get("devices") or []:
        sources.append(f"device:{device.get('id')}")
        for interface in device.get("interfaces") or []:
            sources.append(f"interface:{interface.get('id')}")
    services = ir.get("services") or {}
    for pool in services.get("dhcp_pools") or []:
        sources.append(f"dhcp:{pool.get('pool_id')}")
    for rule in services.get("nat_rules") or []:
        sources.append(f"nat:{rule.get('rule_id')}")
    for acl in services.get("acls") or []:
        sources.append(f"acl:{acl.get('acl_id')}")
    routing = services.get("routing") or {}
    for route in routing.get("static_routes") or []:
        sources.append(f"route:{route.get('route_id')}")
    for process in routing.get("ospf_processes") or []:
        sources.append(f"ospf:{process.get('device_id')}:{process.get('process_id')}")
    for ssid in services.get("wireless") or []:
        sources.append(f"ssid:{ssid.get('ssid_id')}")
    for segment in ir.get("segments") or []:
        if segment.get("vlan_id") is not None:
            sources.append(f"vlan:{segment.get('vlan_id')}")
    return sorted(set(sources))


def check_completeness(ir: dict, plan) -> list[Finding]:
    findings: list[Finding] = []
    topology = Topology.from_ir(ir)
    section_ids = [section.section_id for section in plan.sections]
    if len(section_ids) != len(set(section_ids)):
        findings.append(Finding("CONFIG_DUPLICATE_SECTION", Severity.ERROR, "Duplicate configuration section IDs"))

    for device_id in topology.devices:
        section = plan.section(device_id)
        if section is None:
            findings.append(Finding("CONFIG_DEVICE_MISSING", Severity.ERROR, f"No configuration section for device {device_id}"))
        elif not section.lines and not any(f.severity is Severity.ERROR for f in section.findings):
            findings.append(Finding("CONFIG_DEVICE_EMPTY", Severity.ERROR, f"Configuration section for {device_id} is empty without a blocker"))

    for source in planned_source_objects(ir):
        status = plan.source_status.get(source)
        if status is None:
            findings.append(Finding("CONFIG_SOURCE_UNACCOUNTED", Severity.ERROR, f"Planned object {source} is not represented in the configuration plan"))
        elif status == "blocked":
            findings.append(Finding("CONFIG_SOURCE_BLOCKED", Severity.WARNING, f"Planned object {source} is blocked by capability evidence"))
    return findings
