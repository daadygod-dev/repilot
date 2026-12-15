"""Natural-language subset to requirements to IR."""
from __future__ import annotations

import unittest

from ptgen.errors import EngineeringError
from ptgen.ir.loader import IrLoader
from ptgen.requirements.compiler import compile_ir, parse_requirements

SAMPLE = (
    "Create a network with 2 PCs, 1 switch and 1 router on 192.0.2.0/24. "
    "Use VLAN 10 named staff, OSPF area 0 and DHCP. "
    "Output a pkt file for Packet Tracer 9.0.1. "
    "Connect it to the internet."
)


class TestRequirementsParser(unittest.TestCase):
    def test_device_counts(self):
        req = parse_requirements(SAMPLE)
        self.assertEqual(req.device_counts, {"pc": 2, "switch": 1, "router": 1})
        self.assertEqual(req.device_total, 4)

    def test_multilayer_not_double_counted(self):
        req = parse_requirements("Add 1 multilayer switch and 2 switches")
        self.assertEqual(req.device_counts.get("multilayer_switch"), 1)
        self.assertEqual(req.device_counts.get("switch"), 2)

    def test_subnet_vlan_ospf_dhcp(self):
        req = parse_requirements(SAMPLE)
        self.assertEqual(req.subnets, ["192.0.2.0/24"])
        self.assertEqual(req.vlans, [(10, "staff")])
        self.assertEqual(req.ospf_areas, [0])
        self.assertTrue(req.dhcp)

    def test_output_and_version(self):
        req = parse_requirements(SAMPLE)
        self.assertEqual(req.output_formats, ["pkt"])
        self.assertEqual(req.packet_tracer_version, "9.0.1")

    def test_unrecognized_becomes_open_question(self):
        req = parse_requirements(SAMPLE)
        self.assertTrue(any("internet" in question for question in req.open_questions))

    def test_default_output_assumption(self):
        req = parse_requirements("Build 1 PC and 1 switch")
        self.assertEqual(req.output_formats, ["pkt"])
        self.assertTrue(req.assumptions)

    def test_dhcp_open_questions(self):
        req = parse_requirements("1 router, 1 subnet 192.0.2.0/24, DHCP")
        self.assertTrue(any("DHCP server" in question for question in req.open_questions))

    def test_ospf_without_area(self):
        req = parse_requirements("1 router, use OSPF")
        self.assertTrue(any("OSPF requested without an area" in question for question in req.open_questions))

    def test_ospf_without_router(self):
        req = parse_requirements("1 PC, OSPF area 0")
        self.assertTrue(any("requires a router" in question for question in req.open_questions))

    def test_both_outputs(self):
        req = parse_requirements("1 PC, output both")
        self.assertEqual(req.output_formats, ["pkt", "pka"])


class TestIrCompilation(unittest.TestCase):
    def test_compile_is_schema_valid(self):
        ir = compile_ir(parse_requirements(SAMPLE))
        result = IrLoader().load_object(ir)
        self.assertTrue(result.ok, [str(f) for f in result.errors])

    def test_provider_independent(self):
        ir = compile_ir(parse_requirements(SAMPLE))
        self.assertIsNone(ir["provenance"]["source_llm_provider"])

    def test_no_interfaces_invented(self):
        ir = compile_ir(parse_requirements(SAMPLE))
        self.assertTrue(all(device["interfaces"] == [] for device in ir["devices"]))

    def test_segments_created(self):
        ir = compile_ir(parse_requirements(SAMPLE))
        ids = {segment["id"] for segment in ir["segments"]}
        self.assertIn("NET1", ids)
        self.assertIn("VLAN10", ids)

    def test_open_questions_preserved(self):
        ir = compile_ir(parse_requirements(SAMPLE))
        self.assertTrue(any("DHCP server" in question for question in ir["request"]["open_questions"]))

    def test_validation_summary_filled(self):
        ir = compile_ir(parse_requirements(SAMPLE))
        self.assertNotEqual(ir["validation"]["report_id"], "PENDING")
        self.assertIn(ir["validation"]["status"], ("pass", "pass_with_warnings", "fail"))

    def test_no_devices_raises(self):
        with self.assertRaises(EngineeringError):
            compile_ir(parse_requirements("Hello there"))

    def test_design_override(self):
        design = {
            "devices": [
                {
                    "id": "D1",
                    "site_id": None,
                    "catalogue_id": "PT-PC-DESKTOP-GENERIC",
                    "display_name": "PC1",
                    "role": "pc",
                    "model_name": None,
                    "interfaces": [
                        {
                            "id": "D1-Fa0",
                            "name": "Fa0",
                            "media": "copper",
                            "mode": "access",
                            "ipv4": {"address": "192.0.2.10", "prefix_length": 24},
                            "vlan_id": 10,
                            "connected_link_id": None,
                            "module_id": None,
                            "compatibility_status": "unknown",
                        }
                    ],
                }
            ],
            "links": [],
            "segments": [],
        }
        ir = compile_ir(parse_requirements(SAMPLE), design=design)
        self.assertEqual(ir["devices"][0]["id"], "D1")
        self.assertEqual(ir["devices"][0]["interfaces"][0]["name"], "Fa0")


if __name__ == "__main__":
    unittest.main()
