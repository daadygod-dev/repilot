"""DHCP scope planning."""
from __future__ import annotations

import unittest

from ptgen.errors import EngineeringError
from ptgen.networking.dhcp import DhcpPool, plan_pool, relay_required, validate_pools


def pool(pool_id="P1", network="192.0.2.0", mask="255.255.255.0", gateway="192.0.2.1", start="192.0.2.100", end="192.0.2.150"):
    return DhcpPool(pool_id, network, mask, gateway, start, end)


class TestDhcp(unittest.TestCase):
    def test_valid_pool(self):
        self.assertEqual(validate_pools([pool()]), [])

    def test_overlap(self):
        findings = validate_pools([pool("P1"), pool("P2", network="192.0.2.128", mask="255.255.255.128", gateway="192.0.2.129", start="192.0.2.130", end="192.0.2.140")])
        self.assertIn("DHCP_POOL_OVERLAP", {f.code for f in findings})

    def test_disjoint_pools(self):
        findings = validate_pools([pool("P1"), pool("P2", network="198.51.100.0", gateway="198.51.100.1", start="198.51.100.100", end="198.51.100.150")])
        self.assertEqual(findings, [])

    def test_gateway_outside(self):
        findings = validate_pools([pool(gateway="198.51.100.1")])
        self.assertIn("DHCP_GATEWAY_OUTSIDE", {f.code for f in findings})

    def test_gateway_in_range(self):
        findings = validate_pools([pool(gateway="192.0.2.120")])
        self.assertIn("DHCP_GATEWAY_IN_RANGE", {f.code for f in findings})

    def test_exclusion_outside(self):
        findings = validate_pools([DhcpPool("P1", "192.0.2.0", "255.255.255.0", "192.0.2.1", "192.0.2.100", "192.0.2.150", exclusions=("198.51.100.5",))])
        self.assertIn("DHCP_EXCLUSION_OUTSIDE", {f.code for f in findings})

    def test_invalid_network(self):
        findings = validate_pools([pool(network="192.0.2.5")])
        self.assertIn("DHCP_INVALID_NETWORK", {f.code for f in findings})

    def test_invalid_range(self):
        findings = validate_pools([pool(start="192.0.2.200", end="192.0.2.100")])
        self.assertIn("DHCP_RANGE_REVERSED", {f.code for f in findings})

    def test_plan_pool(self):
        planned = plan_pool("192.0.2.0/24", "P1", dhcp_hosts=10, dns_servers=("192.0.2.53",), server_device_id="SRV1", segment_id="S1")
        self.assertEqual(planned.gateway, "192.0.2.1")
        self.assertLess(int(planned.range_start.split(".")[-1]), int(planned.range_end.split(".")[-1]))
        self.assertEqual(planned.server_device_id, "SRV1")

    def test_plan_pool_unplannable(self):
        with self.assertRaises(EngineeringError):
            plan_pool("192.0.2.0/31", "P1", dhcp_hosts=1)

    def test_relay_required(self):
        self.assertTrue(relay_required("S1", "S2"))
        self.assertFalse(relay_required("S1", "S1"))
        self.assertFalse(relay_required(None, "S1"))


if __name__ == "__main__":
    unittest.main()
