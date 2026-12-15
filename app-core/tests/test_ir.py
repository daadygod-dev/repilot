"""IR loading, schema, version, semantics, assumptions."""
from __future__ import annotations

import unittest

from ptgen.errors import IrSemanticError
from ptgen.ir.loader import IrLoader
from ptgen.ir.version import check_version, parse_version
from tests.support import base_ir, clone


class TestIrVersion(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_version("1.0"), (1, 0))

    def test_invalid(self):
        self.assertEqual(check_version("one")[0].code, "IR_VERSION_INVALID")

    def test_unsupported_major(self):
        self.assertEqual(check_version("2.0")[0].code, "IR_VERSION_UNSUPPORTED")

    def test_unsupported_minor(self):
        self.assertEqual(check_version("1.9")[0].code, "IR_VERSION_UNSUPPORTED")

    def test_supported(self):
        self.assertEqual(check_version("1.0"), [])


class TestIrLoader(unittest.TestCase):
    def setUp(self):
        self.loader = IrLoader()

    def test_valid_fixture(self):
        result = self.loader.load_object(base_ir())
        self.assertTrue(result.ok, [str(f) for f in result.errors])

    def test_invalid_json(self):
        result = self.loader.loads("{not json")
        self.assertEqual(result.findings[0].code, "IR_JSON_INVALID")

    def test_non_object(self):
        result = self.loader.load_object([])
        self.assertEqual(result.findings[0].code, "IR_OBJECT_INVALID")

    def test_schema_violation(self):
        ir = base_ir()
        del ir["target"]
        result = self.loader.load_object(ir)
        self.assertFalse(result.ok)
        self.assertIn("IR_SCHEMA_VIOLATION", {f.code for f in result.findings})

    def test_unsupported_version(self):
        ir = base_ir()
        ir["ir_version"] = "2.0"
        result = self.loader.load_object(ir)
        self.assertIn("IR_VERSION_UNSUPPORTED", {f.code for f in result.findings})

    def test_dangling_link(self):
        ir = base_ir()
        ir["links"][0]["b_device"] = "D9"
        result = self.loader.load_object(ir)
        self.assertIn("IR_DANGLING_REFERENCE", {f.code for f in result.findings})

    def test_provider_dependency_rejected_by_schema(self):
        ir = base_ir()
        ir["provenance"]["source_llm_provider"] = "some-provider"
        result = self.loader.load_object(ir)
        self.assertIn("IR_SCHEMA_VIOLATION", {f.code for f in result.findings})

    def test_provider_dependency_semantic_guard(self):
        from ptgen.ir.semantic import semantic_findings
        ir = base_ir()
        ir["provenance"]["source_llm_provider"] = "some-provider"
        self.assertIn("IR_PROVIDER_DEPENDENCY", {f.code for f in semantic_findings(ir)})

    def test_require_raises(self):
        ir = base_ir()
        del ir["devices"]
        with self.assertRaises(IrSemanticError):
            self.loader.load_object(ir).require()

    def test_assumption_tracking(self):
        ir = base_ir()
        ir["request"]["assumptions"] = ["Gateway assumed to be the first host"]
        findings = self.loader.load_object(ir).findings
        self.assertIn("IR_RISKY_ASSUMPTION", {f.code for f in findings})

    def test_open_question_warning(self):
        ir = base_ir()
        ir["request"]["open_questions"] = ["Which switch model?"]
        findings = self.loader.load_object(ir).findings
        self.assertIn("IR_OPEN_QUESTION", {f.code for f in findings})

    def test_missing_interface_inventory(self):
        ir = base_ir()
        ir["devices"][0]["interfaces"] = []
        findings = self.loader.load_object(ir).findings
        self.assertIn("IR_INTERFACES_MISSING", {f.code for f in findings})

    def test_access_interface_without_vlan(self):
        ir = base_ir()
        ir["devices"][1]["interfaces"][0]["vlan_id"] = None
        findings = self.loader.load_object(ir).findings
        self.assertIn("IR_ACCESS_VLAN_MISSING", {f.code for f in findings})

    def test_address_outside_subnet(self):
        ir = base_ir()
        ir["devices"][0]["interfaces"][0]["ipv4"]["address"] = "198.51.100.5"
        findings = self.loader.load_object(ir).findings
        self.assertIn("IR_ADDRESS_UNASSIGNED", {f.code for f in findings})

    def test_invalid_prefix(self):
        ir = base_ir()
        ir["addressing"]["ipv4_networks"][0]["prefix"] = "not-a-prefix"
        findings = self.loader.load_object(ir).findings
        self.assertIn("IR_INVALID_PREFIX", {f.code for f in findings})

    def test_validation_inconsistent(self):
        ir = clone(base_ir())
        ir["validation"]["blocking_rule_ids"] = ["TOP-001"]
        findings = self.loader.load_object(ir).findings
        self.assertIn("IR_VALIDATION_INCONSISTENT", {f.code for f in findings})


if __name__ == "__main__":
    unittest.main()
