"""Address allocation and duplicate/overlap detection."""
from __future__ import annotations

import unittest

from ptgen.networking.addressing import (
    AddressPolicy,
    detect_duplicates,
    detect_overlaps,
    plan_addresses,
    validate_interface_addresses,
)


class TestAddressPlanning(unittest.TestCase):
    def test_gateway_first(self):
        plan = plan_addresses("192.0.2.0/24", AddressPolicy(gateway="first", infrastructure=1, static_hosts=("192.0.2.50",), dhcp_hosts=10))
        self.assertTrue(plan.ok, [str(f) for f in plan.findings])
        self.assertEqual(plan.gateway, "192.0.2.1")
        self.assertEqual(plan.infrastructure, ["192.0.2.2"])
        self.assertEqual(plan.static_hosts, ["192.0.2.50"])
        self.assertIsNotNone(plan.dhcp_range)
        self.assertNotIn("192.0.2.1", plan.dhcp_range)

    def test_gateway_last(self):
        plan = plan_addresses("192.0.2.0/24", AddressPolicy(gateway="last"))
        self.assertEqual(plan.gateway, "192.0.2.254")

    def test_duplicate_static(self):
        plan = plan_addresses("192.0.2.0/24", AddressPolicy(static_hosts=("192.0.2.10", "192.0.2.10")))
        self.assertIn("ADDR_DUPLICATE_STATIC", {f.code for f in plan.findings})

    def test_static_outside(self):
        plan = plan_addresses("192.0.2.0/24", AddressPolicy(static_hosts=("198.51.100.1",)))
        self.assertIn("ADDR_STATIC_OUTSIDE", {f.code for f in plan.findings})

    def test_insufficient_dhcp(self):
        plan = plan_addresses("192.0.2.0/29", AddressPolicy(dhcp_hosts=20))
        self.assertIn("ADDR_INSUFFICIENT_DHCP", {f.code for f in plan.findings})

    def test_tiny_prefix(self):
        plan = plan_addresses("192.0.2.0/31", AddressPolicy())
        self.assertIn("ADDR_NO_USABLE_HOSTS", {f.code for f in plan.findings})

    def test_detect_duplicates(self):
        findings = detect_duplicates([("D1", "Fa0", "192.0.2.10"), ("D2", "Fa0", "192.0.2.10")])
        self.assertEqual(findings[0].code, "ADDR_DUPLICATE")

    def test_detect_duplicates_ignores_unassigned(self):
        self.assertEqual(detect_duplicates([("D1", "Fa0", "192.0.2.10"), ("D2", "Fa0", None)]), [])

    def test_detect_overlaps(self):
        findings = detect_overlaps([("A", "192.0.2.0/24"), ("B", "192.0.2.128/25")])
        self.assertEqual(findings[0].code, "ADDR_OVERLAP")
        self.assertEqual(detect_overlaps([("A", "192.0.2.0/24"), ("B", "198.51.100.0/24")]), [])

    def test_invalid_interface(self):
        findings = validate_interface_addresses([("D1", "Fa0", "192.0.2.0", 24)])
        self.assertIn("ADDR_NETWORK_OR_BROADCAST", {f.code for f in findings})

    def test_missing_prefix(self):
        findings = validate_interface_addresses([("D1", "Fa0", "192.0.2.10", None)])
        self.assertIn("ADDR_PREFIX_MISSING", {f.code for f in findings})


if __name__ == "__main__":
    unittest.main()
