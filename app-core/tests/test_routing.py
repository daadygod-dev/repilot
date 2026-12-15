"""Static routing planning."""
from __future__ import annotations

import unittest

from ptgen.networking.routing import StaticRoute, detect_static_loops, reachability, validate_static_routes


NETWORKS = {"R1": ["192.0.2.0/30", "10.0.0.0/24"], "R2": ["192.0.2.0/30", "10.0.1.0/24"]}
ADDRESSES = {"R1": {"192.0.2.1", "10.0.0.1"}, "R2": {"192.0.2.2", "10.0.1.1"}}


def route(device, destination, next_hop, route_id="R-1", distance=1):
    return StaticRoute(route_id, device, destination, next_hop, distance)


class TestStaticRoutes(unittest.TestCase):
    def test_reachable(self):
        self.assertEqual(validate_static_routes([route("R1", "10.0.1.0/24", "192.0.2.2")], NETWORKS, ADDRESSES), [])

    def test_unreachable(self):
        findings = validate_static_routes([route("R1", "10.0.1.0/24", "198.51.100.1")], NETWORKS, ADDRESSES)
        self.assertIn("ROUTE_NEXT_HOP_UNREACHABLE", {f.code for f in findings})

    def test_self_next_hop(self):
        findings = validate_static_routes([route("R1", "10.0.1.0/24", "192.0.2.1")], NETWORKS, ADDRESSES)
        self.assertIn("ROUTE_SELF_NEXT_HOP", {f.code for f in findings})

    def test_invalid_destination(self):
        findings = validate_static_routes([route("R1", "not-a-prefix", "192.0.2.2")], NETWORKS, ADDRESSES)
        self.assertIn("ROUTE_INVALID_DESTINATION", {f.code for f in findings})

    def test_invalid_next_hop(self):
        findings = validate_static_routes([route("R1", "10.0.1.0/24", "not-an-ip")], NETWORKS, ADDRESSES)
        self.assertIn("ROUTE_INVALID_NEXT_HOP", {f.code for f in findings})

    def test_conflict_warning(self):
        routes = [route("R1", "10.0.1.0/24", "192.0.2.2", "R-1"), route("R1", "10.0.1.0/24", "192.0.2.6", "R-2")]
        findings = validate_static_routes(routes, NETWORKS, ADDRESSES)
        self.assertIn("ROUTE_CONFLICT", {f.code for f in findings})

    def test_loop(self):
        routes = [route("R1", "10.9.9.0/24", "192.0.2.2", "R-1"), route("R2", "10.9.9.0/24", "192.0.2.1", "R-2")]
        findings = detect_static_loops(routes, {"192.0.2.1": "R1", "192.0.2.2": "R2"})
        self.assertIn("ROUTE_LOOP", {f.code for f in findings})

    def test_no_loop_on_chain(self):
        routes = [route("R1", "10.9.9.0/24", "192.0.2.2", "R-1")]
        self.assertEqual(detect_static_loops(routes, {"192.0.2.2": "R2"}), [])

    def test_reachability(self):
        matrix = reachability([route("R1", "10.0.1.0/24", "192.0.2.2")], NETWORKS)
        self.assertIn("10.0.1.0/24", matrix["R1"])
        self.assertIn("192.0.2.0/30", matrix["R1"])


if __name__ == "__main__":
    unittest.main()
