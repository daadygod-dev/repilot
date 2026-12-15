"""VLAN and trunk planning."""
from __future__ import annotations

import unittest

from ptgen.networking.vlan import TrunkEnd, TrunkPolicy, build_vlan_plan, validate_trunk_policies


class TestVlanPlan(unittest.TestCase):
    def test_build(self):
        plan = build_vlan_plan(
            [{"id": "S1", "kind": "vlan", "vlan_id": 10, "name": "staff"}],
            [{"id": "I1", "device_id": "D1", "mode": "access", "vlan_id": 10}, {"id": "I2", "device_id": "D2", "mode": "trunk"}],
        )
        self.assertEqual(set(plan.vlans), {10})
        self.assertEqual(plan.access_assignments, [("D1", "I1", 10)])
        self.assertEqual(plan.trunk_interfaces, ["I2"])
        self.assertEqual(plan.findings, [])

    def test_access_missing_vlan(self):
        plan = build_vlan_plan([], [{"id": "I1", "device_id": "D1", "mode": "access", "vlan_id": None}])
        self.assertIn("VLAN_ACCESS_MISSING", {f.code for f in plan.findings})

    def test_access_unknown_vlan(self):
        plan = build_vlan_plan([], [{"id": "I1", "device_id": "D1", "mode": "access", "vlan_id": 10}])
        self.assertIn("VLAN_ACCESS_UNKNOWN", {f.code for f in plan.findings})

    def test_name_conflict(self):
        plan = build_vlan_plan(
            [{"id": "S1", "kind": "vlan", "vlan_id": 10, "name": "a"}, {"id": "S2", "kind": "vlan", "vlan_id": 10, "name": "b"}],
            [],
        )
        self.assertIn("VLAN_NAME_CONFLICT", {f.code for f in plan.findings})

    def test_invalid_vlan_id(self):
        plan = build_vlan_plan([{"id": "S1", "kind": "vlan", "vlan_id": 5000}], [])
        self.assertIn("VLAN_ID_INVALID", {f.code for f in plan.findings})


class TestTrunkValidation(unittest.TestCase):
    def policy(self, a_native=99, b_native=99, a_encap="dot1q", b_encap="dot1q", allowed=(10, 99)):
        return TrunkPolicy(
            "L1",
            TrunkEnd("I1", a_encap, a_native, allowed),
            TrunkEnd("I2", b_encap, b_native, allowed),
        )

    def test_matching(self):
        self.assertEqual(validate_trunk_policies([self.policy()], {10, 99}), [])

    def test_encapsulation_mismatch(self):
        findings = validate_trunk_policies([self.policy(a_encap="dot1q", b_encap="isl")], {10})
        self.assertIn("TRUNK_ENCAP_MISMATCH", {f.code for f in findings})

    def test_unsupported_encapsulation(self):
        findings = validate_trunk_policies([self.policy(a_encap="isl", b_encap="isl")], {10})
        self.assertIn("TRUNK_ENCAP_UNSUPPORTED", {f.code for f in findings})

    def test_native_mismatch(self):
        findings = validate_trunk_policies([self.policy(a_native=99, b_native=1)], {10})
        self.assertIn("TRUNK_NATIVE_MISMATCH", {f.code for f in findings})

    def test_native_not_allowed(self):
        findings = validate_trunk_policies([self.policy(a_native=50, b_native=50, allowed=(10,))], {10})
        self.assertIn("TRUNK_NATIVE_NOT_ALLOWED", {f.code for f in findings})

    def test_unknown_allowed_vlan(self):
        findings = validate_trunk_policies([self.policy(allowed=(10, 20))], {10})
        self.assertIn("TRUNK_UNKNOWN_VLAN", {f.code for f in findings})

    def test_empty_allowed_warns(self):
        findings = validate_trunk_policies([self.policy(allowed=())], {10})
        self.assertIn("TRUNK_ALLOWED_EMPTY", {f.code for f in findings})

    def test_same_interface(self):
        policy = TrunkPolicy("L1", TrunkEnd("I1"), TrunkEnd("I1"))
        findings = validate_trunk_policies([policy], {10})
        self.assertIn("TRUNK_SAME_INTERFACE", {f.code for f in findings})


if __name__ == "__main__":
    unittest.main()
