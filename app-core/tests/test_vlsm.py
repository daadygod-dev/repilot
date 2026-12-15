"""VLSM allocation."""
from __future__ import annotations

import unittest

from ptgen.errors import EngineeringError
from ptgen.networking.vlsm import SubnetRequest, allocate_vlsm, required_prefix_length


class TestVlsm(unittest.TestCase):
    def test_required_prefix(self):
        self.assertEqual(required_prefix_length(2), 30)
        self.assertEqual(required_prefix_length(3), 29)
        self.assertEqual(required_prefix_length(50), 26)
        self.assertEqual(required_prefix_length(100), 25)

    def test_invalid_host_count(self):
        with self.assertRaises(EngineeringError):
            required_prefix_length(0)

    def test_allocation(self):
        allocations = allocate_vlsm(
            "192.0.2.0/24",
            [SubnetRequest("users", 100), SubnetRequest("voice", 50), SubnetRequest("mgmt", 25), SubnetRequest("wan", 2)],
        )
        self.assertEqual([a.name for a in allocations], ["users", "voice", "mgmt", "wan"])
        self.assertEqual([str(a.network) for a in allocations], ["192.0.2.0/25", "192.0.2.128/26", "192.0.2.192/27", "192.0.2.224/30"])
        for allocation in allocations:
            self.assertTrue(allocation.network.subnet_of(__import__("ipaddress").ip_network("192.0.2.0/24")))

    def test_deterministic_order(self):
        first = allocate_vlsm("10.0.0.0/24", [SubnetRequest("b", 10), SubnetRequest("a", 10)])
        second = allocate_vlsm("10.0.0.0/24", [SubnetRequest("a", 10), SubnetRequest("b", 10)])
        self.assertEqual([(a.name, str(a.network)) for a in first], [(a.name, str(a.network)) for a in second])

    def test_insufficient_space(self):
        with self.assertRaises(EngineeringError):
            allocate_vlsm("192.0.2.0/28", [SubnetRequest("big", 100)])

    def test_duplicate_names(self):
        with self.assertRaises(EngineeringError):
            allocate_vlsm("192.0.2.0/24", [SubnetRequest("x", 10), SubnetRequest("x", 20)])

    def test_empty(self):
        self.assertEqual(allocate_vlsm("192.0.2.0/24", []), [])


if __name__ == "__main__":
    unittest.main()
