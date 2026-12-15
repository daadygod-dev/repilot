"""Shared test helpers."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from ptgen.catalogue import DeviceCatalogue, DeviceCatalogueRecord
from ptgen.ir.loader import IrLoader
from ptgen.validation.context import ValidationContext
from ptgen.validation.engine import validate

REPO_ROOT = Path(__file__).resolve().parents[2]
KB_ROOT = REPO_ROOT / "knowledge-base"
IR_FIXTURE = KB_ROOT / "tests" / "fixtures" / "ir-minimal-valid.json"
SCHEMA_DIR = KB_ROOT / "schemas"


def base_ir() -> dict:
    return json.loads(IR_FIXTURE.read_text(encoding="utf-8"))


def load_ir(data: dict) -> dict:
    return IrLoader().load_object(data).require()


def ctx(ir: dict | None = None, **overrides) -> ValidationContext:
    return ValidationContext.from_ir(ir or base_ir(), **overrides)


def rule_status(context: ValidationContext, rule_id: str) -> str:
    return validate(context, [rule_id]).results[rule_id].status


def rule_findings(context: ValidationContext, rule_id: str):
    return validate(context, [rule_id]).results[rule_id].findings


def make_catalogue(
    status: str = "documented",
    interfaces: tuple[str, ...] = ("Fa0", "Fa0/1"),
    with_test_ids: bool = False,
) -> DeviceCatalogue:
    features = ({"feature_id": "sample", "status": "verified", "test_ids": ["T-1"]},) if with_test_ids else ()
    records = {}
    for device_id, category in (("PT-PC-DESKTOP-GENERIC", "pc"), ("PT-SWITCH-GENERIC", "switch")):
        records[device_id] = DeviceCatalogueRecord(
            device_id=device_id,
            display_name=device_id,
            category=category,
            compatibility_status=status,
            interfaces=tuple({"name": name, "media": "copper"} for name in interfaces),
            modules=(),
            features=features,
            source_ids=("SRC-TEST-001",),
        )
    return DeviceCatalogue(records)


def triangle_ir() -> dict:
    ir = base_ir()
    second_link = {1: "L3", 2: "L2", 3: "L1"}
    devices = []
    for number in (1, 2, 3):
        devices.append(
            {
                "id": f"S{number}",
                "site_id": None,
                "catalogue_id": "PT-SWITCH-GENERIC",
                "display_name": f"SW{number}",
                "role": "switch",
                "model_name": None,
                "interfaces": [
                    {"id": f"S{number}-Fa0/1", "name": "Fa0/1", "media": "copper", "mode": "access", "ipv4": None, "vlan_id": 10, "connected_link_id": f"L{number}", "module_id": None, "compatibility_status": "unknown"},
                    {"id": f"S{number}-Fa0/2", "name": "Fa0/2", "media": "copper", "mode": "access", "ipv4": None, "vlan_id": 10, "connected_link_id": second_link[number], "module_id": None, "compatibility_status": "unknown"},
                ],
            }
        )
    links = [
        {"id": "L1", "a_device": "S1", "a_interface": "S1-Fa0/1", "b_device": "S2", "b_interface": "S2-Fa0/1", "media": "copper", "link_type": "ethernet"},
        {"id": "L2", "a_device": "S2", "a_interface": "S2-Fa0/2", "b_device": "S3", "b_interface": "S3-Fa0/1", "media": "copper", "link_type": "ethernet"},
        {"id": "L3", "a_device": "S3", "a_interface": "S3-Fa0/2", "b_device": "S1", "b_interface": "S1-Fa0/2", "media": "copper", "link_type": "ethernet"},
    ]
    ir["devices"] = devices
    ir["links"] = links
    ir["segments"] = [{"id": "S1", "name": "vlan10", "kind": "vlan", "vlan_id": 10, "ipv4_prefix": "192.0.2.0/24", "ipv4_gateway": None}]
    ir["addressing"] = {"ipv4_networks": [{"segment_id": "S1", "prefix": "192.0.2.0/24", "gateway": None, "dhcp_range": None, "exclusions": []}]}
    return ir


def clone(value):
    return copy.deepcopy(value)


def make_interface(interface_id: str, name: str, *, mode: str = "routed", address: str | None = None, prefix: int | None = None, vlan_id: int | None = None, link_id: str | None = None, media: str = "copper") -> dict:
    return {
        "id": interface_id,
        "name": name,
        "media": media,
        "mode": mode,
        "ipv4": {"address": address, "prefix_length": prefix} if address else None,
        "vlan_id": vlan_id,
        "connected_link_id": link_id,
        "module_id": None,
        "compatibility_status": "unknown",
    }


def make_device(device_id: str, role: str, catalogue_id: str, interfaces: list[dict]) -> dict:
    return {
        "id": device_id,
        "site_id": None,
        "catalogue_id": catalogue_id,
        "display_name": device_id,
        "role": role,
        "model_name": None,
        "interfaces": interfaces,
    }


def make_link(link_id: str, a_device: str, a_interface: str, b_device: str, b_interface: str, media: str = "copper", link_type: str = "ethernet") -> dict:
    return {
        "id": link_id,
        "a_device": a_device,
        "a_interface": a_interface,
        "b_device": b_device,
        "b_interface": b_interface,
        "media": media,
        "link_type": link_type,
    }


def make_design(devices: list[dict], links: list[dict] | None = None, segments: list[dict] | None = None, addressing: list[dict] | None = None, services: dict | None = None) -> dict:
    return {
        "devices": devices,
        "links": links or [],
        "segments": segments or [],
        "addressing": addressing or [],
        "services": services or {},
    }


def documented_capabilities():
    from ptgen.config.capabilities import StaticCapabilities

    keys = (
        "base.hostname",
        "interface.base",
        "interface.ipv4",
        "switching.vlan",
        "switching.access_vlan",
        "switching.trunk",
        "routing.static",
        "routing.ospf",
        "services.dhcp",
        "services.nat",
        "security.acl",
        "wireless.ssid",
        "host.ipv4",
    )
    return StaticCapabilities({key: "documented" for key in keys}, ("SRC-TEST-001",))


def catalogue_for(design: dict, status: str = "documented"):
    from collections import defaultdict

    from ptgen.catalogue import DeviceCatalogue, DeviceCatalogueRecord

    names_by_catalogue: dict[str, set[str]] = defaultdict(set)
    for device in design.get("devices", []):
        for interface in device.get("interfaces", []):
            names_by_catalogue[device["catalogue_id"]].add(interface["name"])
    records = {}
    for catalogue_id, names in names_by_catalogue.items():
        records[catalogue_id] = DeviceCatalogueRecord(
            device_id=catalogue_id,
            display_name=catalogue_id,
            category="other",
            compatibility_status=status,
            interfaces=tuple({"name": name, "media": "copper"} for name in sorted(names)),
            modules=(),
            features=(),
            source_ids=("SRC-TEST-001",),
        )
    return DeviceCatalogue(records)
