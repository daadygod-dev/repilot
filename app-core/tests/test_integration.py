"""End-to-end offline pipeline tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ptgen.config.capabilities import KnowledgeBaseCapabilities, StaticCapabilities
from ptgen.config.generator import ConfigurationGenerator
from ptgen.exporter.base import ExportRequest, ExportStatus, PacketTracerExporter
from ptgen.ir.loader import IrLoader
from ptgen.requirements.compiler import compile_ir, parse_requirements
from ptgen.validation.context import ValidationContext
from ptgen.validation.engine import validate
from tests.support import base_ir

TEXT = (
    "Create a network with 2 PCs, 1 switch and 1 router on 192.0.2.0/24. "
    "Use VLAN 10 named staff and DHCP. "
    "Output a pkt file for Packet Tracer 9.0.1."
)

CAPABILITIES = ("base.hostname", "interface.base", "interface.ipv4", "switching.vlan", "switching.access_vlan", "host.ipv4")


class TestEndToEnd(unittest.TestCase):
    def test_requirements_to_ir_to_validation_to_config_to_exporter(self):
        requirements = parse_requirements(TEXT)
        ir = compile_ir(requirements, generation_id="GEN-INT-001")
        loaded = IrLoader().load_object(ir)
        self.assertTrue(loaded.ok, [str(f) for f in loaded.errors])

        report = validate(ValidationContext.from_ir(ir))
        self.assertEqual(len(report.results), 24)

        plan = ConfigurationGenerator(KnowledgeBaseCapabilities()).generate(ir)
        self.assertFalse(plan.ok)
        self.assertFalse(any(section.lines for section in plan.sections))
        self.assertTrue(any(finding.code == "CONFIG_SOURCE_UNACCOUNTED" for finding in plan.findings))

        exporter = PacketTracerExporter()
        with tempfile.TemporaryDirectory() as directory:
            result = exporter.export(ExportRequest(ir, "pkt", "idem-int-001"))
            self.assertEqual(result.status, ExportStatus.NOT_AUTHORIZED)
            self.assertFalse(result.succeeded)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_full_pipeline_with_interface_design(self):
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
        ir = compile_ir(parse_requirements(TEXT), design=design, generation_id="GEN-INT-002")
        plan = ConfigurationGenerator(StaticCapabilities({key: "documented" for key in CAPABILITIES})).generate(ir)
        lines = [line for section in plan.sections for line in section.lines]
        self.assertTrue(lines)
        self.assertTrue(any(line.capability == "switching.vlan" for line in lines))
        self.assertTrue(plan.ok, [str(f) for f in plan.errors])

    def test_validation_of_base_fixture(self):
        ir = base_ir()
        report = validate(ValidationContext.from_ir(ir))
        self.assertEqual(len(report.results), 24)
        self.assertIn(report.overall_status, ("pass", "pass_with_warnings", "fail"))
        data = report.to_dict()
        self.assertEqual(len(data["results"]), 24)

    def test_export_without_authorization_never_writes(self):
        exporter = PacketTracerExporter()
        result = exporter.preflight(ExportRequest(base_ir(), "pka", "idem-int-003"))
        self.assertEqual(result.status, ExportStatus.NOT_AUTHORIZED)
        self.assertEqual(result.code, "EXPORT_NOT_AUTHORIZED")


if __name__ == "__main__":
    unittest.main()
