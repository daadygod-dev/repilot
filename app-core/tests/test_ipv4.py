"""IPv4 arithmetic."""
from __future__ import annotations

import unittest

from ptgen.errors import EngineeringError
from ptgen.networking import ipv4


class TestIpv4(unittest.TestCase):
    def test_parse(self):
        network = ipv4.parse_network("192.0.2.0/24")
        self.assertEqual(str(network), "192.0.2.0/24")

    def test_parse_invalid(self):
        with self.assertRaises(EngineeringError):
            ipv4.parse_network("not-a-prefix")

    def test_parse_host_bits(self):
        with self.assertRaises(EngineeringError):
            ipv4.parse_network("192.0.2.5/24")

    def test_host_range(self):
        first, last = ipv4.host_range(ipv4.parse_network("192.0.2.0/24"))
        self.assertEqual((str(first), str(last)), ("192.0.2.1", "192.0.2.254"))

    def test_usable_hosts(self):
        self.assertEqual(ipv4.usable_host_count(ipv4.parse_network("192.0.2.0/24")), 254)
        self.assertEqual(ipv4.usable_host_count(ipv4.parse_network("192.0.2.0/30")), 2)
        self.assertEqual(ipv4.usable_host_count(ipv4.parse_network("192.0.2.0/31")), 0)

    def test_contains_and_usable(self):
        network = ipv4.parse_network("192.0.2.0/24")
        self.assertTrue(ipv4.contains(network, "192.0.2.10"))
        self.assertFalse(ipv4.contains(network, "198.51.100.1"))
        self.assertTrue(ipv4.is_usable_host(network, "192.0.2.10"))
        self.assertFalse(ipv4.is_usable_host(network, "192.0.2.0"))
        self.assertFalse(ipv4.is_usable_host(network, "192.0.2.255"))

    def test_overlaps(self):
        self.assertTrue(ipv4.overlaps(ipv4.parse_network("192.0.2.0/24"), ipv4.parse_network("192.0.2.128/25")))
        self.assertFalse(ipv4.overlaps(ipv4.parse_network("192.0.2.0/24"), ipv4.parse_network("198.51.100.0/24")))

    def test_mask_roundtrip(self):
        self.assertEqual(ipv4.prefix_to_netmask(24), "255.255.255.0")
        self.assertEqual(ipv4.netmask_to_prefix("255.255.255.0"), 24)
        self.assertEqual(ipv4.wildcard_mask(24), "0.0.0.255")

    def test_invalid_mask(self):
        with self.assertRaises(EngineeringError):
            ipv4.netmask_to_prefix("255.0.255.0")

    def test_summarize(self):
        summary = ipv4.summarize(["192.0.2.0/25", "192.0.2.128/25"])
        self.assertEqual([str(network) for network in summary], ["192.0.2.0/24"])

    def test_network_summary(self):
        data = ipv4.network_summary(ipv4.parse_network("192.0.2.0/24"))
        self.assertEqual(data["usable_hosts"], 254)
        self.assertEqual(data["wildcard"], "0.0.0.255")


if __name__ == "__main__":
    unittest.main()
