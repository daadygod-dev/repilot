"""Version management."""
from __future__ import annotations

import unittest

from ptgen.errors import EngineeringError, PTGenError
from ptgen.versions import (
    PacketTracerVersion,
    assert_compatible,
    is_exact_version,
    read_knowledge_base_version,
    read_target_versions,
    template_version,
)


class TestPacketTracerVersion(unittest.TestCase):
    def test_parse(self):
        version = PacketTracerVersion.parse("9.0.1")
        self.assertEqual((version.major, version.minor, version.patch), (9, 0, 1))
        self.assertEqual(str(version), "9.0.1")
        self.assertEqual(version.family, "9.x")

    def test_family_label_rejected(self):
        for value in ("9.x", "9.0", "nine", ""):
            with self.assertRaises(EngineeringError):
                PacketTracerVersion.parse(value)

    def test_ordering(self):
        self.assertLess(PacketTracerVersion.parse("8.2.2"), PacketTracerVersion.parse("9.0.0"))

    def test_exact_check(self):
        self.assertTrue(is_exact_version("8.2.2"))
        self.assertFalse(is_exact_version("8.x"))

    def test_families_are_separate(self):
        self.assertNotEqual(PacketTracerVersion.parse("8.2.2").family, PacketTracerVersion.parse("9.0.1").family)


class TestKnowledgeBaseVersions(unittest.TestCase):
    def test_manifest_version(self):
        self.assertEqual(read_knowledge_base_version().version, "0.5.0")

    def test_target_versions(self):
        self.assertEqual(read_target_versions(), {"8.2.2", "9.0.0", "9.0.1"})

    def test_template_versions(self):
        self.assertEqual(template_version("router"), "1.0.0")
        self.assertEqual(template_version("unknown-role"), "0.0.0")

    def test_assert_compatible(self):
        self.assertEqual(str(assert_compatible("9.0.1", {"9.0.1"})), "9.0.1")
        with self.assertRaises(PTGenError):
            assert_compatible("9.0.2", {"9.0.1"})

    def test_missing_manifest(self):
        with self.assertRaises(PTGenError):
            read_knowledge_base_version("C:/definitely-not-a-kb")


if __name__ == "__main__":
    unittest.main()
