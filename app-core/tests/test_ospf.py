"""OSPF planning."""
from __future__ import annotations

import unittest

from ptgen.networking.ospf import OspfInterface, OspfProcess, plan_network_statements, validate_area_consistency, validate_router_ids


def process(device="R1", router_id="1.1.1.1", areas=("0",), pid=1):
    return OspfProcess(pid, device, router_id, areas)


class TestOspf(unittest.TestCase):
    def test_unique_router_ids(self):
        self.assertEqual(validate_router_ids([process("R1", "1.1.1.1"), process("R2", "2.2.2.2")]), [])

    def test_duplicate_router_ids(self):
        findings = validate_router_ids([process("R1", "1.1.1.1"), process("R2", "1.1.1.1")])
        self.assertIn("OSPF_ROUTER_ID_DUPLICATE", {f.code for f in findings})

    def test_invalid_router_id(self):
        findings = validate_router_ids([process(router_id="not-an-ip")])
        self.assertIn("OSPF_ROUTER_ID_INVALID", {f.code for f in findings})

    def test_zero_router_id(self):
        findings = validate_router_ids([process(router_id="0.0.0.0")])
        self.assertIn("OSPF_ROUTER_ID_INVALID", {f.code for f in findings})

    def test_missing_interface_mapping_is_skip(self):
        findings = validate_area_consistency([process()], None)
        self.assertEqual(findings[0].code, "OSPF_AREA_UNCHECKED")

    def test_area_mismatch(self):
        interfaces = [OspfInterface("I1", "R1", "0"), OspfInterface("I2", "R2", "1")]
        findings = validate_area_consistency([process(), process("R2", "2.2.2.2")], interfaces, (("I1", "I2"),))
        self.assertIn("OSPF_AREA_MISMATCH", {f.code for f in findings})

    def test_abr_path_exists(self):
        interfaces = [OspfInterface("I1", "R1", "0"), OspfInterface("I2", "R1", "1"), OspfInterface("I3", "R2", "1")]
        findings = validate_area_consistency([process(), process("R2", "2.2.2.2", ("1",))], interfaces)
        self.assertNotIn("OSPF_AREA_NO_BACKBONE_PATH", {f.code for f in findings})

    def test_no_abr_path(self):
        interfaces = [OspfInterface("I1", "R1", "1"), OspfInterface("I2", "R2", "2")]
        findings = validate_area_consistency([process(areas=("1",)), process("R2", "2.2.2.2", ("2",))], interfaces)
        self.assertIn("OSPF_AREA_NO_BACKBONE_PATH", {f.code for f in findings})

    def test_duplicate_area_warning(self):
        findings = validate_area_consistency([process(areas=("0", "0"))], [OspfInterface("I1", "R1", "0")])
        self.assertIn("OSPF_AREA_DUPLICATE", {f.code for f in findings})

    def test_plan_network_statements(self):
        statements = plan_network_statements([OspfInterface("I1", "R1", "0", "192.0.2.1", 24)])
        self.assertEqual(statements[0]["command"], "network 192.0.2.0 0.0.0.255 area 0")

    def test_plan_skips_missing_address(self):
        self.assertEqual(plan_network_statements([OspfInterface("I1", "R1", "0")]), [])


if __name__ == "__main__":
    unittest.main()
