"""Reliability: limits, recursion safety, determinism, reproducibility."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ptgen.canonical import canonical_json, sha256_json
from ptgen.errors import EngineeringError
from ptgen.ir.loader import IrLoader
from ptgen.limits import Limits
from ptgen.requirements.compiler import compile_ir, parse_requirements
from ptgen.topology.engine import TopologyEngine
from ptgen.topology.model import Topology
from tests.support import base_ir, make_design, make_device, make_interface


def chain_ir(count: int) -> dict:
    ir = base_ir()
    devices = []
    links = []
    for index in range(count):
        interfaces = []
        if index > 0:
            interfaces.append(make_interface(f"D{index}-G0/0", "G0/0"))
        if index < count - 1:
            interfaces.append(make_interface(f"D{index}-G0/1", "G0/1"))
        devices.append(make_device(f"D{index}", "switch", "PT-SWITCH-GENERIC", interfaces))
    for index in range(count - 1):
        links.append(
            {
                "id": f"L{index}",
                "a_device": f"D{index}",
                "a_interface": f"D{index}-G0/1",
                "b_device": f"D{index + 1}",
                "b_interface": f"D{index + 1}-G0/0",
                "media": "copper",
                "link_type": "ethernet",
            }
        )
    ir["devices"] = devices
    ir["links"] = links
    ir["segments"] = []
    ir["addressing"] = {"ipv4_networks": []}
    return ir


class TestLimits(unittest.TestCase):
    def test_ir_text_size_limit(self):
        result = IrLoader(limits=Limits(max_ir_bytes=1)).loads("{}")
        self.assertEqual(result.findings[0].code, "IR_LIMIT_EXCEEDED")

    def test_ir_file_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ir.json"
            path.write_text("{}" * 100, encoding="utf-8")
            result = IrLoader(limits=Limits(max_ir_bytes=10)).load_file(path)
            self.assertEqual(result.findings[0].code, "IR_LIMIT_EXCEEDED")

    def test_device_count_limit(self):
        data = {"ir_version": "1.0", "devices": [{"id": f"D{i}", "interfaces": []} for i in range(11)]}
        result = IrLoader(limits=Limits(max_ir_devices=10)).load_object(data)
        self.assertIn("IR_LIMIT_EXCEEDED", {finding.code for finding in result.findings})

    def test_interface_count_limit(self):
        data = {"ir_version": "1.0", "devices": [{"id": "D1", "interfaces": [{"name": f"I{i}"} for i in range(11)]}]}
        result = IrLoader(limits=Limits(max_ir_interfaces=10)).load_object(data)
        self.assertIn("IR_LIMIT_EXCEEDED", {finding.code for finding in result.findings})

    def test_request_text_limit(self):
        with self.assertRaises(EngineeringError) as caught:
            parse_requirements("x" * 50, Limits(max_request_chars=10))
        self.assertEqual(caught.exception.code, "REQ_TEXT_TOO_LARGE")

    def test_request_device_limit(self):
        with self.assertRaises(EngineeringError) as caught:
            parse_requirements("600 PCs", Limits(max_requested_devices=500))
        self.assertEqual(caught.exception.code, "REQ_TOO_MANY_DEVICES")

    def test_invalid_input_type(self):
        with self.assertRaises(EngineeringError):
            parse_requirements(None)  # type: ignore[arg-type]

    def test_deep_json_does_not_crash(self):
        text = "[" * 3000 + "]" * 3000
        result = IrLoader().loads(text)
        self.assertTrue(result.findings)
        self.assertIn(result.findings[0].code, ("IR_JSON_TOO_DEEP", "IR_OBJECT_INVALID"))


class TestLargeTopology(unittest.TestCase):
    def test_iterative_cycle_detection_survives_deep_chain(self):
        ir = chain_ir(1500)
        engine = TopologyEngine(Topology.from_ir(ir))
        self.assertEqual(engine.layer2_cycles(), [])

    def test_chain_components(self):
        ir = chain_ir(20)
        engine = TopologyEngine(Topology.from_ir(ir))
        self.assertEqual(len(engine.connected_components()), 1)


class TestDeterminism(unittest.TestCase):
    def test_canonical_json_key_order(self):
        self.assertEqual(canonical_json({"b": 1, "a": 2}), canonical_json({"a": 2, "b": 1}))
        self.assertEqual(canonical_json({"b": 1, "a": 2}), '{"a":2,"b":1}')

    def test_hash_changes_with_value(self):
        self.assertNotEqual(sha256_json({"a": 1}), sha256_json({"a": 2}))

    def test_compile_is_reproducible(self):
        text = "2 PCs, 1 switch, subnet 192.0.2.0/24, VLAN 10 named staff, output pkt, Packet Tracer 9.0.1"
        design = make_design(
            [
                make_device("D1", "pc", "PT-PC-DESKTOP-GENERIC", [make_interface("D1-Fa0", "Fa0", mode="access", address="192.0.2.10", prefix=24, vlan_id=10)]),
                make_device("D2", "switch", "PT-SWITCH-GENERIC", [make_interface("D2-Fa0/1", "Fa0/1", mode="access", vlan_id=10)]),
            ]
        )
        first = compile_ir(parse_requirements(text), design=design, generation_id="GEN-REPRO-001", created_at="2026-12-15T00:00:00Z")
        second = compile_ir(parse_requirements(text), design=design, generation_id="GEN-REPRO-001", created_at="2026-12-15T00:00:00Z")
        self.assertEqual(sha256_json(first), sha256_json(second))

    def test_different_generation_id_changes_hash(self):
        text = "1 PC, output pkt, Packet Tracer 9.0.1"
        first = compile_ir(parse_requirements(text), generation_id="GEN-A", created_at="2026-12-15T00:00:00Z")
        second = compile_ir(parse_requirements(text), generation_id="GEN-B", created_at="2026-12-15T00:00:00Z")
        self.assertNotEqual(sha256_json(first), sha256_json(second))


if __name__ == "__main__":
    unittest.main()
