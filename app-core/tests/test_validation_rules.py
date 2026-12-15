"""Positive and negative coverage for all 24 validation rules."""
from __future__ import annotations

import unittest

from ptgen.config.capabilities import StaticCapabilities
from ptgen.config.generator import ConfigurationGenerator
from ptgen.networking.vlan import TrunkEnd, TrunkPolicy
from tests.support import base_ir, clone, ctx, make_catalogue, rule_status, triangle_ir

USED_CAPABILITIES = ("base.hostname", "interface.base", "interface.ipv4", "switching.vlan", "switching.access_vlan", "host.ipv4")

ALL_RULES = [
    "IP-001", "IP-002", "IP-003", "IP-004",
    "TOP-001", "TOP-002", "TOP-003", "TOP-004",
    "SW-001", "SW-002", "SW-003", "SW-004",
    "RT-001", "RT-002", "RT-003",
    "SVC-001", "SVC-002", "SVC-003",
    "DEV-001", "IF-001", "CFG-001",
    "OUT-001", "OUT-002", "OUT-003",
]


def trunk_policy(native_a=99, native_b=99, enc_a="dot1q", enc_b="dot1q"):
    return [TrunkPolicy("L1", TrunkEnd("D1-Fa0", enc_a, native_a, (10, 99)), TrunkEnd("D2-Fa0/1", enc_b, native_b, (10, 99)))]


def dhcp_pool(pool_id="P1", network="192.0.2.0", mask="255.255.255.0", gateway="192.0.2.1", start="192.0.2.100", end="192.0.2.150", segment="S1"):
    return {
        "pool_id": pool_id,
        "segment_id": segment,
        "server_device_id": "D1",
        "network": network,
        "mask": mask,
        "gateway": gateway,
        "dns_servers": [],
        "range_start": start,
        "range_end": end,
        "lease_seconds": None,
    }


def router_ir():
    ir = base_ir()
    ir["devices"] = [
        {
            "id": "R1",
            "site_id": None,
            "catalogue_id": "PT-ROUTER-GENERIC",
            "display_name": "R1",
            "role": "router",
            "model_name": None,
            "interfaces": [
                {"id": "R1-G0/0", "name": "G0/0", "media": "copper", "mode": "routed", "ipv4": {"address": "192.0.2.1", "prefix_length": 24}, "vlan_id": None, "connected_link_id": None, "module_id": None, "compatibility_status": "unknown"},
                {"id": "R1-G0/1", "name": "G0/1", "media": "copper", "mode": "routed", "ipv4": {"address": "198.51.100.1", "prefix_length": 24}, "vlan_id": None, "connected_link_id": None, "module_id": None, "compatibility_status": "unknown"},
            ],
        }
    ]
    ir["links"] = []
    ir["segments"] = []
    ir["addressing"] = {"ipv4_networks": []}
    return ir


class TestRuleCoverage(unittest.TestCase):
    def assertStatus(self, context, rule, expected):
        self.assertEqual(rule_status(context, rule), expected, rule)

    # -- addressing ------------------------------------------------------
    def test_ip_001(self):
        self.assertStatus(ctx(), "IP-001", "pass")
        ir = base_ir()
        ir["devices"][1]["interfaces"][0]["ipv4"] = {"address": "192.0.2.10", "prefix_length": 24}
        self.assertStatus(ctx(ir), "IP-001", "fail")

    def test_ip_002(self):
        self.assertStatus(ctx(), "IP-002", "pass")
        ir = base_ir()
        ir["devices"][0]["interfaces"][0]["ipv4"]["address"] = "198.51.100.5"
        self.assertStatus(ctx(ir), "IP-002", "fail")

    def test_ip_003(self):
        self.assertStatus(ctx(), "IP-003", "pass")
        ir = base_ir()
        ir["addressing"]["ipv4_networks"].append({"segment_id": "S2", "prefix": "192.0.2.128/25", "gateway": None, "dhcp_range": None, "exclusions": []})
        self.assertStatus(ctx(ir), "IP-003", "fail")

    def test_ip_004(self):
        self.assertStatus(ctx(), "IP-004", "skip")
        ir = base_ir()
        ir["addressing"]["ipv4_networks"][0]["gateway"] = "192.0.2.1"
        self.assertStatus(ctx(ir), "IP-004", "pass")
        ir["addressing"]["ipv4_networks"][0]["gateway"] = "198.51.100.1"
        self.assertStatus(ctx(ir), "IP-004", "fail")

    # -- topology --------------------------------------------------------
    def test_top_001(self):
        self.assertStatus(ctx(), "TOP-001", "pass")
        ir = base_ir()
        ir["links"][0]["a_device"] = "D9"
        self.assertStatus(ctx(ir), "TOP-001", "fail")

    def test_top_002(self):
        self.assertStatus(ctx(interface_capacities={"D1-Fa0": 1, "D2-Fa0/1": 1}), "TOP-002", "pass")
        ir = base_ir()
        ir["links"].append({"id": "L2", "a_device": "D1", "a_interface": "D1-Fa0", "b_device": "D2", "b_interface": "D2-Fa0/1", "media": "copper", "link_type": "ethernet"})
        self.assertStatus(ctx(ir, interface_capacities={"D1-Fa0": 1, "D2-Fa0/1": 1}), "TOP-002", "fail")

    def test_top_003(self):
        self.assertStatus(ctx(), "TOP-003", "pass")
        ir = base_ir()
        ir["devices"].append(clone(ir["devices"][0]))
        self.assertStatus(ctx(ir), "TOP-003", "fail")

    def test_top_004(self):
        self.assertStatus(ctx(), "TOP-004", "pass")
        ir = base_ir()
        ir["devices"][0]["interfaces"][0]["vlan_id"] = 20
        self.assertStatus(ctx(ir), "TOP-004", "fail")

    # -- switching -------------------------------------------------------
    def test_sw_001(self):
        self.assertStatus(ctx(), "SW-001", "pass")
        ir = base_ir()
        ir["devices"][0]["interfaces"][0]["vlan_id"] = 20
        self.assertStatus(ctx(ir), "SW-001", "fail")

    def test_sw_002(self):
        self.assertStatus(ctx(trunk_policies=trunk_policy()), "SW-002", "pass")
        self.assertStatus(ctx(trunk_policies=trunk_policy(enc_b="isl")), "SW-002", "fail")

    def test_sw_003(self):
        self.assertStatus(ctx(trunk_policies=trunk_policy()), "SW-003", "pass")
        self.assertStatus(ctx(trunk_policies=trunk_policy(native_b=1)), "SW-003", "fail")

    def test_sw_004(self):
        self.assertStatus(ctx(), "SW-004", "pass")
        self.assertStatus(ctx(triangle_ir()), "SW-004", "fail")
        self.assertStatus(ctx(triangle_ir(), stp_evidence=True), "SW-004", "warning")

    # -- routing ---------------------------------------------------------
    def test_rt_001(self):
        ir = base_ir()
        ir["services"]["routing"]["static_routes"] = [{"route_id": "R1", "device_id": "D1", "destination": "10.0.0.0/8", "next_hop": "192.0.2.2", "admin_distance": 1}]
        self.assertStatus(ctx(ir), "RT-001", "pass")
        ir["services"]["routing"]["static_routes"][0]["next_hop"] = "198.51.100.1"
        self.assertStatus(ctx(ir), "RT-001", "fail")

    def test_rt_002(self):
        ir = base_ir()
        ir["services"]["routing"]["ospf_processes"] = [
            {"process_id": 1, "device_id": "D1", "router_id": "1.1.1.1", "areas": ["0"], "passive_interface_ids": []},
            {"process_id": 1, "device_id": "D2", "router_id": "2.2.2.2", "areas": ["0"], "passive_interface_ids": []},
        ]
        self.assertStatus(ctx(ir), "RT-002", "pass")
        ir["services"]["routing"]["ospf_processes"][1]["router_id"] = "1.1.1.1"
        self.assertStatus(ctx(ir), "RT-002", "fail")

    def test_rt_003(self):
        ir = base_ir()
        ir["services"]["routing"]["ospf_processes"] = [
            {"process_id": 1, "device_id": "D1", "router_id": "1.1.1.1", "areas": ["0"], "passive_interface_ids": []}
        ]
        areas = {"D1-Fa0": "0", "D2-Fa0/1": "0"}
        adjacency = (("D1-Fa0", "D2-Fa0/1"),)
        self.assertStatus(ctx(ir, interface_areas=areas, ospf_adjacencies=adjacency), "RT-003", "pass")
        areas["D2-Fa0/1"] = "1"
        self.assertStatus(ctx(ir, interface_areas=areas, ospf_adjacencies=adjacency), "RT-003", "fail")

    # -- services --------------------------------------------------------
    def test_svc_001(self):
        ir = base_ir()
        ir["services"]["dhcp_pools"] = [dhcp_pool("P1"), dhcp_pool("P2", "198.51.100.0", gateway="198.51.100.1", start="198.51.100.100", end="198.51.100.150", segment="S2")]
        self.assertStatus(ctx(ir), "SVC-001", "pass")
        ir["services"]["dhcp_pools"][1] = dhcp_pool("P2", "192.0.2.128", mask="255.255.255.128", gateway="192.0.2.129", start="192.0.2.130", end="192.0.2.140", segment="S2")
        self.assertStatus(ctx(ir), "SVC-001", "fail")

    def test_svc_002(self):
        ir = base_ir()
        ir["services"]["dhcp_pools"] = [dhcp_pool()]
        self.assertStatus(ctx(ir), "SVC-002", "pass")
        ir["services"]["dhcp_pools"][0]["gateway"] = "198.51.100.1"
        self.assertStatus(ctx(ir), "SVC-002", "fail")

    def test_svc_003(self):
        ir = router_ir()
        ir["services"]["nat_rules"] = [{"rule_id": "N1", "device_id": "R1", "type": "static", "inside_interface_id": "R1-G0/0", "outside_interface_id": "R1-G0/1", "match_acl_id": None, "public_pool": ["203.0.113.2"]}]
        self.assertStatus(ctx(ir), "SVC-003", "pass")
        ir["services"]["nat_rules"][0]["outside_interface_id"] = "R1-G0/0"
        self.assertStatus(ctx(ir), "SVC-003", "fail")

    # -- devices and configuration --------------------------------------
    def test_dev_001(self):
        self.assertStatus(ctx(catalogue=make_catalogue("documented")), "DEV-001", "warning")
        self.assertStatus(ctx(catalogue=make_catalogue("unknown")), "DEV-001", "fail")
        self.assertStatus(ctx(catalogue=make_catalogue("verified", with_test_ids=True)), "DEV-001", "pass")
        self.assertStatus(ctx(), "DEV-001", "skip")

    def test_if_001(self):
        self.assertStatus(ctx(catalogue=make_catalogue("documented", interfaces=("Fa0", "Fa0/1"))), "IF-001", "pass")
        self.assertStatus(ctx(catalogue=make_catalogue("documented", interfaces=("G0/0",))), "IF-001", "fail")

    def test_cfg_001(self):
        capabilities = StaticCapabilities({key: "documented" for key in USED_CAPABILITIES})
        plan = ConfigurationGenerator(capabilities).generate(base_ir())
        self.assertStatus(ctx(configuration_plan=plan), "CFG-001", "pass")
        plan.sections[0].device_id = "D9"
        self.assertStatus(ctx(configuration_plan=plan), "CFG-001", "fail")
        self.assertStatus(ctx(), "CFG-001", "skip")

    # -- output ----------------------------------------------------------
    def test_out_001(self):
        self.assertStatus(ctx(entitlements={"pkt_generation"}), "OUT-001", "pass")
        self.assertStatus(ctx(entitlements=set()), "OUT-001", "fail")
        self.assertStatus(ctx(), "OUT-001", "skip")

    def test_out_002(self):
        ir = base_ir()
        ir["target"]["output_formats"] = ["pka"]
        self.assertStatus(ctx(ir, entitlements={"pka_generation"}), "OUT-002", "pass")
        self.assertStatus(ctx(ir, entitlements=set()), "OUT-002", "fail")

    def test_out_003(self):
        self.assertStatus(ctx(target_versions={"9.0.1"}), "OUT-003", "pass")
        ir = base_ir()
        ir["target"]["packet_tracer_version"] = "9.x"
        self.assertStatus(ctx(ir), "OUT-003", "fail")


class TestRegistry(unittest.TestCase):
    def test_all_rules_registered(self):
        from ptgen.validation.rules import RULES
        self.assertEqual(sorted(RULES), sorted(ALL_RULES))

    def test_unknown_rule_rejected(self):
        from ptgen.errors import EngineeringError
        from ptgen.validation.engine import validate
        with self.assertRaises(EngineeringError):
            validate(ctx(), ["XX-999"])

    def test_report_status_and_dict(self):
        from ptgen.validation.engine import validate
        report = validate(ctx())
        self.assertIn(report.overall_status, ("pass", "pass_with_warnings", "fail"))
        data = report.to_dict()
        self.assertIn("results", data)
        self.assertEqual(len(data["results"]), 24)


if __name__ == "__main__":
    unittest.main()
