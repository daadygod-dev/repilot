"""Pipeline orchestration, safe failure, reproducibility, and events."""
from __future__ import annotations

import json
import unittest

from ptgen.exporter.base import ExportStatus, PacketTracerExporter
from ptgen.limits import Limits
from ptgen.pipeline import run_generation_pipeline
from tests.support import base_ir, catalogue_for, documented_capabilities

TEXT = "1 PC, 1 switch, VLAN 10, output pkt, Packet Tracer 9.0.1"


def run(**overrides):
    design = overrides.pop("design", base_ir())
    options = dict(
        generation_id="GEN-PIPE-T1",
        created_at="2026-12-15T00:00:00Z",
        design=design,
        entitlements={"pkt_generation"},
        catalogue=catalogue_for(design),
        capabilities=documented_capabilities(),
        target_versions={"9.0.1"},
    )
    options.update(overrides)
    return run_generation_pipeline(TEXT, **options)


class TestPipeline(unittest.TestCase):
    def test_happy_path_is_blocked_only_by_exporter(self):
        result = run()
        self.assertEqual(result.status, "blocked")
        self.assertFalse(result.ready_for_export)
        self.assertEqual(result.errors, [])
        self.assertIsNotNone(result.ir)
        self.assertIsNotNone(result.validation)
        self.assertEqual(result.validation.overall_status, "pass_with_warnings")
        self.assertTrue(result.configuration.ok, [str(f) for f in result.configuration.errors])
        self.assertEqual(result.export.status, ExportStatus.NOT_AUTHORIZED)
        self.assertIsNone(result.export.artifact_path)

    def test_all_stages_recorded(self):
        result = run()
        stages = [event["stage"] for event in result.events]
        for stage in ("requirements", "ir_compile", "ir_validation", "topology", "validation", "configuration", "export"):
            self.assertIn(stage, stages)

    def test_authorized_exporter_still_cannot_succeed(self):
        result = run(exporter=PacketTracerExporter(cisco_authorization=True, backend_available=True))
        self.assertEqual(result.status, "blocked")
        self.assertFalse(result.ready_for_export)
        self.assertEqual(result.export.status, ExportStatus.UNSUPPORTED)

    def test_contradictory_requirements_fail_safely(self):
        result = run_generation_pipeline("2 PCs on 192.0.2.0/24 and 192.0.2.128/25")
        self.assertEqual(result.status, "failed")
        self.assertIsNone(result.ir)
        self.assertIn("REQ_CONTRADICTIONS", {finding.code for finding in result.errors})

    def test_no_devices_fails(self):
        result = run_generation_pipeline("Hello, build me something nice.")
        self.assertEqual(result.status, "failed")
        self.assertIn("REQ_NO_DEVICES", {finding.code for finding in result.errors})

    def test_oversized_request_fails(self):
        result = run(limits=Limits(max_request_chars=5))
        self.assertEqual(result.status, "failed")
        self.assertIn("REQ_TEXT_TOO_LARGE", {finding.code for finding in result.errors})

    def test_unexpected_failure_is_contained(self):
        result = run(design={"devices": [{}]})
        self.assertEqual(result.status, "failed")
        self.assertIn("PIPELINE_UNEXPECTED", {finding.code for finding in result.errors})

    def test_reproducible_ir_hash(self):
        first = run()
        second = run()
        self.assertEqual(first.ir_sha256, second.ir_sha256)

    def test_no_secret_leaks_to_ir_or_events(self):
        result = run_generation_pipeline(TEXT + " password=hunter2")
        payload = json.dumps({"ir": result.ir, "events": result.events})
        self.assertNotIn("hunter2", payload)

    def test_knowledge_base_capabilities_block_configuration(self):
        result = run(capabilities=None)
        self.assertEqual(result.status, "blocked")
        self.assertFalse(result.configuration.ok)

    def test_result_to_dict(self):
        data = run().to_dict()
        self.assertIn("status", data)
        self.assertIn("ir_sha256", data)
        self.assertIn("validation", data)
        self.assertIn("configuration", data)
        self.assertIn("export", data)
        self.assertFalse(data["ready_for_export"])


if __name__ == "__main__":
    unittest.main()
