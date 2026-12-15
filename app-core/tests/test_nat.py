"""NAT/PAT planning."""
from __future__ import annotations

import unittest

from ptgen.networking.nat import NatRule, validate_nat_rules


INTERFACES = {"R1": {"R1-G0/0", "R1-G0/1"}}


def rule(**overrides):
    values = dict(
        rule_id="N1",
        device_id="R1",
        type="static",
        inside_interface_id="R1-G0/0",
        outside_interface_id="R1-G0/1",
        match_acl_id=None,
        public_pool=("198.51.100.2",),
    )
    values.update(overrides)
    return NatRule(**values)


class TestNat(unittest.TestCase):
    def test_valid_static(self):
        self.assertEqual(validate_nat_rules([rule()], INTERFACES, set()), [])

    def test_same_interface(self):
        findings = validate_nat_rules([rule(inside_interface_id="R1-G0/0", outside_interface_id="R1-G0/0")], INTERFACES, set())
        self.assertIn("NAT_SAME_INTERFACE", {f.code for f in findings})

    def test_unknown_interface(self):
        findings = validate_nat_rules([rule(inside_interface_id="R1-G9/9")], INTERFACES, set())
        self.assertIn("NAT_UNKNOWN_INTERFACE", {f.code for f in findings})

    def test_unknown_device(self):
        findings = validate_nat_rules([rule(device_id="R9")], INTERFACES, set())
        self.assertIn("NAT_UNKNOWN_DEVICE", {f.code for f in findings})

    def test_unknown_acl(self):
        findings = validate_nat_rules([rule(match_acl_id="ACL-9")], INTERFACES, {"ACL-1"})
        self.assertIn("NAT_UNKNOWN_ACL", {f.code for f in findings})

    def test_dynamic_without_acl(self):
        findings = validate_nat_rules([rule(type="dynamic", public_pool=("198.51.100.2",))], INTERFACES, set())
        self.assertIn("NAT_MATCH_ACL_MISSING", {f.code for f in findings})

    def test_dynamic_empty_pool(self):
        findings = validate_nat_rules([rule(type="dynamic", match_acl_id="A1", public_pool=())], INTERFACES, {"A1"})
        self.assertIn("NAT_POOL_EMPTY", {f.code for f in findings})

    def test_invalid_pool_address(self):
        findings = validate_nat_rules([rule(public_pool=("not-an-ip",))], INTERFACES, set())
        self.assertIn("NAT_INVALID_POOL_ADDRESS", {f.code for f in findings})

    def test_prefix_overlap(self):
        findings = validate_nat_rules([rule()], INTERFACES, set(), ("192.0.2.0/24",), ("192.0.2.128/25",))
        self.assertIn("NAT_PREFIX_OVERLAP", {f.code for f in findings})

    def test_duplicate_rule(self):
        findings = validate_nat_rules([rule(), rule()], INTERFACES, set())
        self.assertIn("NAT_DUPLICATE_RULE", {f.code for f in findings})


if __name__ == "__main__":
    unittest.main()
