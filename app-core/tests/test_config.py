"""Configuration planning and capability gating."""
from __future__ import annotations

import unittest

from ptgen.config.capabilities import KnowledgeBaseCapabilities, StaticCapabilities
from ptgen.config.completeness import planned_source_objects
from ptgen.config.generator import ConfigurationGenerator
from tests.support import base_ir

USED_CAPABILITIES = (
    "base.hostname",
    "interface.base",
    "interface.ipv4",
    "switching.vlan",
    "switching.access_vlan",
    "host.ipv4",
    "security.acl",
)


def documented_all():
    return StaticCapabilities({key: "documented" for key in USED_CAPABILITIES}, ("SRC-TEST-001",))


def verified_all():
    return StaticCapabilities({key: "verified" for key in USED_CAPABILITIES}, ("SRC-TEST-001",))


class TestConfigurationGenerator(unittest.TestCase):
    def test_documented_generation(self):
        plan = ConfigurationGenerator(documented_all()).generate(base_ir())
        self.assertTrue(plan.ok, [str(f) for f in plan.errors])
        self.assertTrue(plan.sections)
        self.assertTrue(any(section.lines for section in plan.sections))
        self.assertTrue(plan.disclosures)
        self.assertEqual(plan.source_status["vlan:10"], "emitted")

    def test_verified_generation_has_no_documented_disclosure(self):
        plan = ConfigurationGenerator(verified_all()).generate(base_ir())
        self.assertTrue(plan.ok)
        self.assertFalse(any("documented but not verified" in disclosure for disclosure in plan.disclosures))

    def test_unknown_blocks(self):
        plan = ConfigurationGenerator(StaticCapabilities({})).generate(base_ir())
        self.assertFalse(plan.ok)
        self.assertIn("CONFIG_CAPABILITY_UNVERIFIED", {f.code for f in plan.findings})
        self.assertFalse(any(section.lines for section in plan.sections))
        self.assertTrue(all(status == "blocked" for status in plan.source_status.values()))

    def test_unsupported_blocks(self):
        capabilities = StaticCapabilities({**{key: "documented" for key in USED_CAPABILITIES}, "base.hostname": "unsupported"})
        plan = ConfigurationGenerator(capabilities).generate(base_ir())
        self.assertIn("CONFIG_CAPABILITY_UNSUPPORTED", {f.code for f in plan.findings})

    def test_knowledge_base_capabilities_are_mixed(self):
        plan = ConfigurationGenerator(KnowledgeBaseCapabilities()).generate(base_ir())
        self.assertFalse(plan.ok)
        emitted = [line for section in plan.sections for line in section.lines]
        self.assertTrue(emitted)
        self.assertTrue(any(line.capability == "switching.vlan" for line in emitted))
        self.assertFalse(any(line.capability == "base.hostname" for line in emitted))

    def test_blocked_source_warning(self):
        plan = ConfigurationGenerator(StaticCapabilities({})).generate(base_ir())
        self.assertIn("CONFIG_SOURCE_BLOCKED", {f.code for f in plan.findings})

    def test_planned_sources(self):
        sources = planned_source_objects(base_ir())
        self.assertIn("vlan:10", sources)
        self.assertIn("interface:D1-Fa0", sources)

    def test_to_dict(self):
        plan = ConfigurationGenerator(documented_all()).generate(base_ir())
        data = plan.to_dict()
        self.assertIn("sections", data)
        self.assertIn("source_status", data)
        self.assertTrue(data["ok"])

    def test_template_versions_recorded(self):
        plan = ConfigurationGenerator(documented_all()).generate(base_ir())
        self.assertEqual(plan.template_versions.get("pc"), "1.0.0")
        self.assertEqual(plan.template_versions.get("switch"), "1.0.0")

    def test_malformed_acl_rule_blocks(self):
        ir = base_ir()
        ir["services"]["acls"] = [
            {
                "acl_id": "A1",
                "device_id": "D2",
                "type": "extended",
                "application_interface_id": "D2-Fa0/1",
                "direction": "in",
                "rules": ["this is not a valid rule"],
                "compatibility_status": "documented",
            }
        ]
        plan = ConfigurationGenerator(documented_all()).generate(ir)
        self.assertFalse(plan.ok)
        self.assertEqual(plan.source_status.get("acl:A1"), "blocked")
        self.assertTrue(any(finding.severity.value == "error" for finding in plan.findings))

    def test_newline_injection_in_interface_name_blocks(self):
        ir = base_ir()
        ir["devices"][0]["interfaces"][0]["name"] = "Fa0\nno ip routing"
        plan = ConfigurationGenerator(documented_all()).generate(ir)
        self.assertIn("CONFIG_LINE_UNSAFE", {finding.code for finding in plan.findings})
        self.assertFalse(plan.ok)

    def test_invalid_hostname_blocks(self):
        ir = base_ir()
        ir["devices"][0]["display_name"] = "PC 1!"
        plan = ConfigurationGenerator(documented_all()).generate(ir)
        self.assertIn("CONFIG_HOSTNAME_INVALID", {finding.code for finding in plan.findings})

    def test_newline_injection_in_acl_rule_blocks(self):
        ir = base_ir()
        ir["services"]["acls"] = [
            {
                "acl_id": "A1",
                "device_id": "D2",
                "type": "extended",
                "application_interface_id": "D2-Fa0/1",
                "direction": "in",
                "rules": ["permit ip any any\nno ip routing"],
                "compatibility_status": "documented",
            }
        ]
        plan = ConfigurationGenerator(documented_all()).generate(ir)
        self.assertIn("CONFIG_LINE_UNSAFE", {finding.code for finding in plan.findings})


if __name__ == "__main__":
    unittest.main()
