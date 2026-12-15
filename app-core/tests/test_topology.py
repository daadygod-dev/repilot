"""Topology model and engine."""
from __future__ import annotations

import unittest

from ptgen.errors import TopologyError
from ptgen.topology.engine import TopologyEngine
from ptgen.topology.model import Topology
from tests.support import base_ir, triangle_ir


class TestTopologyModel(unittest.TestCase):
    def test_from_ir(self):
        topology = Topology.from_ir(base_ir())
        self.assertEqual(len(topology.devices), 2)
        self.assertEqual(len(topology.links), 1)
        self.assertEqual(len(topology.segments), 1)
        self.assertEqual(topology.generation_id, "GEN-FIX-001")

    def test_require_device(self):
        topology = Topology.from_ir(base_ir())
        self.assertEqual(topology.require_device("D1").role, "pc")
        with self.assertRaises(TopologyError):
            topology.require_device("D9")

    def test_require_interface(self):
        topology = Topology.from_ir(base_ir())
        self.assertEqual(topology.require_interface("D1", "D1-Fa0").name, "Fa0")
        with self.assertRaises(TopologyError):
            topology.require_interface("D1", "G0/0")


class TestTopologyEngine(unittest.TestCase):
    def test_neighbors(self):
        engine = TopologyEngine(Topology.from_ir(base_ir()))
        self.assertEqual(engine.neighbors("D1"), [("D2", "D2-Fa0/1", "L1")])
        self.assertEqual(engine.neighbors("D2"), [("D1", "D1-Fa0", "L1")])

    def test_relationships_and_components(self):
        engine = TopologyEngine(Topology.from_ir(base_ir()))
        self.assertEqual(engine.relationships(), {"D1": ["D2"], "D2": ["D1"]})
        self.assertEqual(len(engine.connected_components()), 1)

    def test_role_counts(self):
        engine = TopologyEngine(Topology.from_ir(base_ir()))
        self.assertEqual(engine.role_counts(), {"pc": 1, "switch": 1})

    def test_assignments_valid(self):
        engine = TopologyEngine(Topology.from_ir(base_ir()))
        self.assertEqual([f for f in engine.assignment_findings() if f.code != "TOPO_DUPLICATE_LINK"], [])

    def test_assignments_broken_endpoint(self):
        ir = base_ir()
        ir["links"][0]["a_device"] = "D9"
        engine = TopologyEngine(Topology.from_ir(ir))
        self.assertIn("TOPO_UNKNOWN_DEVICE", {f.code for f in engine.assignment_findings()})

    def test_assignments_reused_interface(self):
        ir = base_ir()
        ir["links"].append({"id": "L2", "a_device": "D1", "a_interface": "D1-Fa0", "b_device": "D2", "b_interface": "D2-Fa0/1", "media": "copper", "link_type": "ethernet"})
        engine = TopologyEngine(Topology.from_ir(ir))
        self.assertIn("TOPO_INTERFACE_REUSED", {f.code for f in engine.assignment_findings()})

    def test_no_cycles_in_chain(self):
        engine = TopologyEngine(Topology.from_ir(base_ir()))
        self.assertEqual(engine.layer2_cycles(), [])

    def test_triangle_cycles(self):
        engine = TopologyEngine(Topology.from_ir(triangle_ir()))
        cycles = engine.layer2_cycles(10)
        self.assertTrue(cycles)

    def test_media_summary(self):
        engine = TopologyEngine(Topology.from_ir(base_ir()))
        self.assertEqual(engine.link_media_summary(), {"copper": 1})


if __name__ == "__main__":
    unittest.main()
