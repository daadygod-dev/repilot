"""Exporter boundary: it must refuse to write."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ptgen.exporter.base import ExportRequest, ExportStatus, PacketTracerExporter
from tests.support import base_ir


class TestExporterBoundary(unittest.TestCase):
    def request(self, output="pkt"):
        return ExportRequest(base_ir(), output, "idem-001")

    def test_not_authorized_by_default(self):
        result = PacketTracerExporter().preflight(self.request())
        self.assertEqual(result.status, ExportStatus.NOT_AUTHORIZED)
        self.assertEqual(result.code, "EXPORT_NOT_AUTHORIZED")
        self.assertIsNone(result.artifact_path)

    def test_export_never_succeeds(self):
        for exporter in (
            PacketTracerExporter(),
            PacketTracerExporter(cisco_authorization=True),
            PacketTracerExporter(cisco_authorization=True, backend_available=True),
        ):
            result = exporter.export(self.request())
            self.assertFalse(result.succeeded)
            self.assertIsNone(result.artifact_path)
            self.assertIsNone(result.artifact_sha256)

    def test_authorized_but_no_backend(self):
        result = PacketTracerExporter(cisco_authorization=True).preflight(self.request())
        self.assertEqual(result.status, ExportStatus.UNSUPPORTED)
        self.assertEqual(result.code, "EXPORT_BACKEND_UNAVAILABLE")

    def test_authorized_backend_not_implemented(self):
        result = PacketTracerExporter(cisco_authorization=True, backend_available=True).preflight(self.request("pka"))
        self.assertEqual(result.code, "EXPORT_NOT_IMPLEMENTED")

    def test_invalid_format(self):
        with self.assertRaises(ValueError):
            ExportRequest(base_ir(), "zip")

    def test_no_file_written(self):
        with tempfile.TemporaryDirectory() as directory:
            PacketTracerExporter().export(self.request())
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_to_dict(self):
        data = PacketTracerExporter().preflight(self.request()).to_dict()
        self.assertEqual(data["status"], "not_authorized")
        self.assertIsNone(data["artifact_path"])


if __name__ == "__main__":
    unittest.main()
