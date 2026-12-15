"""Realistic end-to-end scenarios.

Interface names in these fixtures are synthetic engineering placeholders used to
exercise the engine. They are NOT claims about any Packet Tracer device model.
Device capability still comes from the catalogue and remains unknown in
production.
"""
from __future__ import annotations

import unittest

from ptgen.errors import Severity
from ptgen.exporter.base import ExportStatus
from ptgen.ir.loader import IrLoader
from ptgen.pipeline import run_generation_pipeline
from ptgen.topology.engine import TopologyEngine
from ptgen.topology.model import Topology
from tests.support import (
    catalogue_for,
    documented_capabilities,
    make_design,
    make_device,
    make_interface,
    make_link,
)


def run_scn(text: str, design: dict, **overrides):
    options = dict(
        generation_id="GEN-SCN-001",
        created_at="2026-12-15T00:00:00Z",
        entitlements={"pkt_generation"},
        catalogue=catalogue_for(design),
        capabilities=documented_capabilities(),
        target_versions={"9.0.1"},
    )
    options.update(overrides)
    return run_generation_pipeline(text, design=design, **options)


def segment(segment_id: str, vlan_id: int, prefix: str, name: str | None = None) -> dict:
    return {
        "id": segment_id,
        "name": name or f"vlan{vlan_id}",
        "kind": "vlan",
        "vlan_id": vlan_id,
        "ipv4_prefix": prefix,
        "ipv4_gateway": None,
    }


def network(segment_id: str, prefix: str, gateway: str | None = None) -> dict:
    return {"segment_id": segment_id, "prefix": prefix, "gateway": gateway, "dhcp_range": None, "exclusions": []}


class TestScenarios(unittest.TestCase):
    def assert_design_ok(self, result, *, rules: dict | None = None, overall: str = "pass_with_warnings"):
        self.assertEqual(result.status, "blocked")
        self.assertFalse(result.ready_for_export)
        self.assertIsNotNone(result.ir)
        self.assertTrue(IrLoader().load_object(result.ir).ok)
        topology = Topology.from_ir(result.ir)
        self.assertEqual([f for f in TopologyEngine(topology).assignment_findings() if f.severity is Severity.ERROR], [])
        self.assertIsNotNone(result.validation)
        self.assertEqual(result.validation.overall_status, overall)
        for rule, expected in (rules or {}).items():
            self.assertEqual(result.validation.results[rule].status, expected, rule)
        self.assertTrue(result.configuration.ok, [str(f) for f in result.configuration.errors])
        self.assertTrue(any(section.lines for section in result.configuration.sections))
        self.assertEqual(result.export.status, ExportStatus.NOT_AUTHORIZED)

    # 1 -----------------------------------------------------------------
    def test_small_office_network(self):
        design = make_design(
            devices=[
                make_device("R1", "router", "PT-ROUTER-GENERIC", [make_interface("R1-G0/0", "G0/0", address="192.0.2.1", prefix=24, link_id="L1")]),
                make_device("SW1", "switch", "PT-SWITCH-GENERIC", [
                    make_interface("SW1-Fa0/1", "Fa0/1", mode="trunk", link_id="L1"),
                    make_interface("SW1-Fa0/2", "Fa0/2", mode="access", vlan_id=10, link_id="L2"),
                    make_interface("SW1-Fa0/3", "Fa0/3", mode="access", vlan_id=10, link_id="L3"),
                ]),
                make_device("PC1", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC1-Fa0", "Fa0", mode="access", address="192.0.2.10", prefix=24, vlan_id=10, link_id="L2")]),
                make_device("PC2", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC2-Fa0", "Fa0", mode="access", address="192.0.2.11", prefix=24, vlan_id=10, link_id="L3")]),
            ],
            links=[
                make_link("L1", "R1", "R1-G0/0", "SW1", "SW1-Fa0/1"),
                make_link("L2", "SW1", "SW1-Fa0/2", "PC1", "PC1-Fa0"),
                make_link("L3", "SW1", "SW1-Fa0/3", "PC2", "PC2-Fa0"),
            ],
            segments=[segment("VLAN10", 10, "192.0.2.0/24")],
            addressing=[network("VLAN10", "192.0.2.0/24", "192.0.2.1")],
        )
        result = run_scn("1 router, 1 switch, 2 PCs, VLAN 10, output pkt, Packet Tracer 9.0.1", design)
        self.assertEqual(result.requirements.device_total, 4)
        self.assert_design_ok(result, rules={"IP-001": "pass", "IP-002": "pass", "IP-003": "pass", "IP-004": "pass", "TOP-001": "pass", "TOP-003": "pass", "TOP-004": "pass", "SW-001": "pass"})

    # 2 -----------------------------------------------------------------
    def test_two_department_vlan_network(self):
        design = make_design(
            devices=[
                make_device("SW1", "switch", "PT-SWITCH-GENERIC", [
                    make_interface("SW1-Fa0/1", "Fa0/1", mode="access", vlan_id=10, link_id="L1"),
                    make_interface("SW1-Fa0/2", "Fa0/2", mode="access", vlan_id=10, link_id="L2"),
                    make_interface("SW1-Fa0/3", "Fa0/3", mode="access", vlan_id=20, link_id="L3"),
                    make_interface("SW1-Fa0/4", "Fa0/4", mode="access", vlan_id=20, link_id="L4"),
                ]),
                make_device("PC1", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC1-Fa0", "Fa0", mode="access", address="192.0.2.10", prefix=24, vlan_id=10, link_id="L1")]),
                make_device("PC2", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC2-Fa0", "Fa0", mode="access", address="192.0.2.11", prefix=24, vlan_id=10, link_id="L2")]),
                make_device("PC3", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC3-Fa0", "Fa0", mode="access", address="198.51.100.10", prefix=24, vlan_id=20, link_id="L3")]),
                make_device("PC4", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC4-Fa0", "Fa0", mode="access", address="198.51.100.11", prefix=24, vlan_id=20, link_id="L4")]),
            ],
            links=[
                make_link("L1", "SW1", "SW1-Fa0/1", "PC1", "PC1-Fa0"),
                make_link("L2", "SW1", "SW1-Fa0/2", "PC2", "PC2-Fa0"),
                make_link("L3", "SW1", "SW1-Fa0/3", "PC3", "PC3-Fa0"),
                make_link("L4", "SW1", "SW1-Fa0/4", "PC4", "PC4-Fa0"),
            ],
            segments=[segment("VLAN10", 10, "192.0.2.0/24"), segment("VLAN20", 20, "198.51.100.0/24")],
        )
        result = run_scn("1 switch, 4 PCs, 2 subnets 192.0.2.0/24 and 198.51.100.0/24, VLAN 10, VLAN 20, output pkt, Packet Tracer 9.0.1", design)
        self.assert_design_ok(result, rules={"IP-001": "pass", "IP-002": "pass", "IP-003": "pass", "SW-001": "pass", "TOP-004": "pass"})

    # 3 -----------------------------------------------------------------
    def test_multi_router_static_routing(self):
        design = make_design(
            devices=[
                make_device("R1", "router", "PT-ROUTER-GENERIC", [
                    make_interface("R1-G0/0", "G0/0", address="10.0.0.1", prefix=30, link_id="L1"),
                    make_interface("R1-G0/1", "G0/1", address="192.0.2.1", prefix=24),
                ]),
                make_device("R2", "router", "PT-ROUTER-GENERIC", [
                    make_interface("R2-G0/0", "G0/0", address="10.0.0.2", prefix=30, link_id="L1"),
                    make_interface("R2-G0/1", "G0/1", address="198.51.100.1", prefix=24),
                ]),
            ],
            links=[make_link("L1", "R1", "R1-G0/0", "R2", "R2-G0/0")],
            services={
                "routing": {
                    "static_routes": [
                        {"route_id": "RT1", "device_id": "R1", "destination": "198.51.100.0/24", "next_hop": "10.0.0.2", "admin_distance": 1},
                        {"route_id": "RT2", "device_id": "R2", "destination": "192.0.2.0/24", "next_hop": "10.0.0.1", "admin_distance": 1},
                    ],
                    "ospf_processes": [],
                }
            },
        )
        result = run_scn("2 routers, 3 subnets 10.0.0.0/30, 192.0.2.0/24, 198.51.100.0/24, output pkt, Packet Tracer 9.0.1", design)
        self.assert_design_ok(result, rules={"RT-001": "pass", "IP-002": "pass", "TOP-001": "pass"})

    # 4 -----------------------------------------------------------------
    def test_ospf_network(self):
        design = make_design(
            devices=[
                make_device("R1", "router", "PT-ROUTER-GENERIC", [make_interface("R1-G0/0", "G0/0", address="10.0.0.1", prefix=30, link_id="L1")]),
                make_device("R2", "router", "PT-ROUTER-GENERIC", [make_interface("R2-G0/0", "G0/0", address="10.0.0.2", prefix=30, link_id="L1")]),
            ],
            links=[make_link("L1", "R1", "R1-G0/0", "R2", "R2-G0/0")],
            services={
                "routing": {
                    "static_routes": [],
                    "ospf_processes": [
                        {"process_id": 1, "device_id": "R1", "router_id": "1.1.1.1", "areas": ["0"], "passive_interface_ids": []},
                        {"process_id": 1, "device_id": "R2", "router_id": "2.2.2.2", "areas": ["0"], "passive_interface_ids": []},
                    ],
                }
            },
        )
        result = run_scn(
            "2 routers, 1 subnet 10.0.0.0/30, OSPF area 0, output pkt, Packet Tracer 9.0.1",
            design,
            interface_areas={"R1-G0/0": "0", "R2-G0/0": "0"},
            ospf_adjacencies=(("R1-G0/0", "R2-G0/0"),),
        )
        self.assert_design_ok(result, rules={"RT-002": "pass", "RT-003": "pass", "IP-002": "pass"})

    # 5 -----------------------------------------------------------------
    def test_dhcp_network(self):
        design = make_design(
            devices=[
                make_device("R1", "router", "PT-ROUTER-GENERIC", [make_interface("R1-G0/0", "G0/0", address="192.0.2.1", prefix=24, link_id="L1")]),
                make_device("SW1", "switch", "PT-SWITCH-GENERIC", [
                    make_interface("SW1-Fa0/1", "Fa0/1", mode="trunk", link_id="L1"),
                    make_interface("SW1-Fa0/2", "Fa0/2", mode="access", vlan_id=10, link_id="L2"),
                    make_interface("SW1-Fa0/3", "Fa0/3", mode="access", vlan_id=10, link_id="L3"),
                    make_interface("SW1-Fa0/4", "Fa0/4", mode="access", vlan_id=10, link_id="L4"),
                ]),
                make_device("SRV1", "server", "PT-SERVER-GENERIC", [make_interface("SRV1-Fa0", "Fa0", mode="access", address="192.0.2.10", prefix=24, vlan_id=10, link_id="L2")]),
                make_device("PC1", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC1-Fa0", "Fa0", mode="access", vlan_id=10, link_id="L3")]),
                make_device("PC2", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC2-Fa0", "Fa0", mode="access", vlan_id=10, link_id="L4")]),
            ],
            links=[
                make_link("L1", "R1", "R1-G0/0", "SW1", "SW1-Fa0/1"),
                make_link("L2", "SW1", "SW1-Fa0/2", "SRV1", "SRV1-Fa0"),
                make_link("L3", "SW1", "SW1-Fa0/3", "PC1", "PC1-Fa0"),
                make_link("L4", "SW1", "SW1-Fa0/4", "PC2", "PC2-Fa0"),
            ],
            segments=[segment("VLAN10", 10, "192.0.2.0/24")],
            services={
                "dhcp_pools": [
                    {
                        "pool_id": "P1",
                        "segment_id": "VLAN10",
                        "server_device_id": "SRV1",
                        "network": "192.0.2.0",
                        "mask": "255.255.255.0",
                        "gateway": "192.0.2.1",
                        "dns_servers": ["192.0.2.10"],
                        "range_start": "192.0.2.100",
                        "range_end": "192.0.2.150",
                        "lease_seconds": None,
                    }
                ]
            },
        )
        result = run_scn("1 router, 1 switch, 2 PCs, 1 server, subnet 192.0.2.0/24, DHCP, output pkt, Packet Tracer 9.0.1", design)
        self.assert_design_ok(result, rules={"SVC-001": "pass", "SVC-002": "pass", "IP-002": "pass"})

    # 6 -----------------------------------------------------------------
    def test_nat_pat_network(self):
        design = make_design(
            devices=[
                make_device("R1", "router", "PT-ROUTER-GENERIC", [
                    make_interface("R1-G0/0", "G0/0", address="192.0.2.1", prefix=24),
                    make_interface("R1-G0/1", "G0/1", address="198.51.100.1", prefix=24),
                ])
            ],
            services={
                "acls": [
                    {"acl_id": "A1", "device_id": "R1", "type": "extended", "application_interface_id": "R1-G0/0", "direction": "in", "rules": ["permit ip 192.0.2.0 0.0.0.255 any"], "compatibility_status": "documented"}
                ],
                "nat_rules": [
                    {"rule_id": "N1", "device_id": "R1", "type": "overload", "inside_interface_id": "R1-G0/0", "outside_interface_id": "R1-G0/1", "match_acl_id": "A1", "public_pool": [], "compatibility_status": "documented"}
                ],
            },
        )
        result = run_scn("1 router, 2 subnets 192.0.2.0/24 and 198.51.100.0/24, NAT, output pkt, Packet Tracer 9.0.1", design)
        self.assert_design_ok(result, rules={"SVC-003": "pass", "IP-002": "pass"})
        self.assertTrue(any("NAT" in question for question in result.requirements.open_questions))

    # 7 -----------------------------------------------------------------
    def test_acl_controlled_network(self):
        design = make_design(
            devices=[
                make_device("R1", "router", "PT-ROUTER-GENERIC", [make_interface("R1-G0/0", "G0/0", address="192.0.2.1", prefix=24, link_id="L1")]),
                make_device("SW1", "switch", "PT-SWITCH-GENERIC", [
                    make_interface("SW1-Fa0/1", "Fa0/1", mode="trunk", link_id="L1"),
                    make_interface("SW1-Fa0/2", "Fa0/2", mode="access", vlan_id=10, link_id="L2"),
                    make_interface("SW1-Fa0/3", "Fa0/3", mode="access", vlan_id=10, link_id="L3"),
                ]),
                make_device("PC1", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC1-Fa0", "Fa0", mode="access", address="192.0.2.10", prefix=24, vlan_id=10, link_id="L2")]),
                make_device("PC2", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC2-Fa0", "Fa0", mode="access", address="192.0.2.11", prefix=24, vlan_id=10, link_id="L3")]),
            ],
            links=[
                make_link("L1", "R1", "R1-G0/0", "SW1", "SW1-Fa0/1"),
                make_link("L2", "SW1", "SW1-Fa0/2", "PC1", "PC1-Fa0"),
                make_link("L3", "SW1", "SW1-Fa0/3", "PC2", "PC2-Fa0"),
            ],
            segments=[segment("VLAN10", 10, "192.0.2.0/24")],
            services={
                "acls": [
                    {"acl_id": "A1", "device_id": "R1", "type": "extended", "application_interface_id": "R1-G0/0", "direction": "in", "rules": ["permit tcp 192.0.2.0 0.0.0.255 any eq 443", "deny ip any any"], "compatibility_status": "documented"}
                ]
            },
        )
        result = run_scn("1 router, 1 switch, 2 PCs, subnet 192.0.2.0/24, ACL, output pkt, Packet Tracer 9.0.1", design)
        self.assert_design_ok(result, rules={"IP-001": "pass", "IP-002": "pass", "SW-001": "pass"})

    # 8 -----------------------------------------------------------------
    def test_wireless_office_network(self):
        design = make_design(
            devices=[
                make_device("AP1", "access_point", "PT-ACCESS-POINT-GENERIC", [
                    make_interface("AP1-W0", "W0", mode="access", vlan_id=10, link_id="L1", media="wireless"),
                    make_interface("AP1-W1", "W1", mode="access", vlan_id=10, link_id="L2", media="wireless"),
                    make_interface("AP1-G0/0", "G0/0", address="192.0.2.2", prefix=24),
                ]),
                make_device("LT1", "laptop", "PT-LAPTOP-GENERIC", [make_interface("LT1-W0", "W0", mode="access", address="192.0.2.10", prefix=24, vlan_id=10, link_id="L1", media="wireless")]),
                make_device("LT2", "laptop", "PT-LAPTOP-GENERIC", [make_interface("LT2-W0", "W0", mode="access", address="192.0.2.11", prefix=24, vlan_id=10, link_id="L2", media="wireless")]),
            ],
            links=[
                make_link("L1", "AP1", "AP1-W0", "LT1", "LT1-W0", media="wireless", link_type="wireless"),
                make_link("L2", "AP1", "AP1-W1", "LT2", "LT2-W0", media="wireless", link_type="wireless"),
            ],
            segments=[segment("VLAN10", 10, "192.0.2.0/24")],
            addressing=[network("VLAN10", "192.0.2.0/24", "192.0.2.1")],
            services={
                "wireless": [
                    {"ssid_id": "SSID1", "ssid": "CORP-WIFI", "security": "wpa2-psk", "vlan_id": 10, "access_point_id": "AP1", "guest": False}
                ]
            },
        )
        result = run_scn("1 access point, 2 laptops, VLAN 10, output pkt, Packet Tracer 9.0.1", design)
        self.assert_design_ok(result, rules={"IP-002": "pass", "SW-004": "pass", "TOP-001": "pass"})

    # 9 -----------------------------------------------------------------
    def test_multi_subnet_enterprise(self):
        design = make_design(
            devices=[
                make_device("R1", "router", "PT-ROUTER-GENERIC", [
                    make_interface("R1-G0/0", "G0/0", address="10.0.0.1", prefix=30, link_id="L1"),
                    make_interface("R1-G0/1", "G0/1", address="192.0.2.1", prefix=24, link_id="L3"),
                ]),
                make_device("R2", "router", "PT-ROUTER-GENERIC", [
                    make_interface("R2-G0/0", "G0/0", address="10.0.0.2", prefix=30, link_id="L1"),
                    make_interface("R2-G0/1", "G0/1", address="10.0.1.1", prefix=30, link_id="L2"),
                    make_interface("R2-G0/2", "G0/2", address="198.51.100.1", prefix=24, link_id="L4"),
                ]),
                make_device("R3", "router", "PT-ROUTER-GENERIC", [make_interface("R3-G0/0", "G0/0", address="10.0.1.2", prefix=30, link_id="L2")]),
                make_device("SW1", "switch", "PT-SWITCH-GENERIC", [
                    make_interface("SW1-Fa0/1", "Fa0/1", mode="trunk", link_id="L3"),
                    make_interface("SW1-Fa0/2", "Fa0/2", mode="access", vlan_id=10, link_id="L5"),
                    make_interface("SW1-Fa0/3", "Fa0/3", mode="access", vlan_id=10, link_id="L6"),
                ]),
                make_device("SW2", "switch", "PT-SWITCH-GENERIC", [
                    make_interface("SW2-Fa0/1", "Fa0/1", mode="trunk", link_id="L4"),
                    make_interface("SW2-Fa0/2", "Fa0/2", mode="access", vlan_id=20, link_id="L7"),
                    make_interface("SW2-Fa0/3", "Fa0/3", mode="access", vlan_id=20, link_id="L8"),
                ]),
                make_device("PC1", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC1-Fa0", "Fa0", mode="access", address="192.0.2.10", prefix=24, vlan_id=10, link_id="L5")]),
                make_device("PC2", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC2-Fa0", "Fa0", mode="access", address="192.0.2.11", prefix=24, vlan_id=10, link_id="L6")]),
                make_device("PC3", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC3-Fa0", "Fa0", mode="access", address="198.51.100.10", prefix=24, vlan_id=20, link_id="L7")]),
                make_device("PC4", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("PC4-Fa0", "Fa0", mode="access", address="198.51.100.11", prefix=24, vlan_id=20, link_id="L8")]),
            ],
            links=[
                make_link("L1", "R1", "R1-G0/0", "R2", "R2-G0/0"),
                make_link("L2", "R2", "R2-G0/1", "R3", "R3-G0/0"),
                make_link("L3", "R1", "R1-G0/1", "SW1", "SW1-Fa0/1"),
                make_link("L4", "R2", "R2-G0/2", "SW2", "SW2-Fa0/1"),
                make_link("L5", "SW1", "SW1-Fa0/2", "PC1", "PC1-Fa0"),
                make_link("L6", "SW1", "SW1-Fa0/3", "PC2", "PC2-Fa0"),
                make_link("L7", "SW2", "SW2-Fa0/2", "PC3", "PC3-Fa0"),
                make_link("L8", "SW2", "SW2-Fa0/3", "PC4", "PC4-Fa0"),
            ],
            segments=[segment("VLAN10", 10, "192.0.2.0/24"), segment("VLAN20", 20, "198.51.100.0/24")],
            services={
                "routing": {
                    "static_routes": [
                        {"route_id": "RT1", "device_id": "R1", "destination": "198.51.100.0/24", "next_hop": "10.0.0.2", "admin_distance": 1},
                        {"route_id": "RT2", "device_id": "R2", "destination": "192.0.2.0/24", "next_hop": "10.0.0.1", "admin_distance": 1},
                        {"route_id": "RT3", "device_id": "R3", "destination": "0.0.0.0/0", "next_hop": "10.0.1.1", "admin_distance": 1},
                    ],
                    "ospf_processes": [],
                }
            },
        )
        result = run_scn(
            "3 routers, 2 switches, 4 PCs, 4 subnets 10.0.0.0/30, 10.0.1.0/30, 192.0.2.0/24, 198.51.100.0/24, output pkt, Packet Tracer 9.0.1",
            design,
        )
        self.assert_design_ok(result, rules={"RT-001": "pass", "IP-002": "pass", "TOP-001": "pass", "TOP-003": "pass"})

    # 10 ----------------------------------------------------------------
    def test_invalid_and_contradictory_requests(self):
        cases = [
            ("2 PCs on 192.0.2.0/24 and 192.0.2.128/25", "REQ_CONTRADICTIONS"),
            ("2 PCs on 192.0.2.5/24", "REQ_CONTRADICTIONS"),
            ("Hello there", "REQ_NO_DEVICES"),
            ("2 PCs and no PCs", "REQ_CONTRADICTIONS"),
        ]
        for text, code in cases:
            with self.subTest(text=text):
                result = run_generation_pipeline(text)
                self.assertEqual(result.status, "failed")
                self.assertIsNone(result.ir)
                self.assertIsNone(result.configuration)
                self.assertIn(code, {finding.code for finding in result.errors})
                self.assertFalse(result.ready_for_export)


if __name__ == "__main__":
    unittest.main()
