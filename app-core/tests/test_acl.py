"""ACL parsing, validation, and flow evaluation."""
from __future__ import annotations

import unittest

from ptgen.errors import EngineeringError
from ptgen.networking.acl import Acl, AclRule, evaluate_flow, parse_acl_rule, parse_address, rule_covers, validate_acl, wildcard_findings


class TestAclAddresses(unittest.TestCase):
    def test_parse_any(self):
        self.assertEqual(parse_address("any"), (0, 0xFFFFFFFF))

    def test_parse_host(self):
        self.assertEqual(parse_address("host 192.0.2.1"), (int(__import__("ipaddress").IPv4Address("192.0.2.1")), 0))

    def test_parse_pair(self):
        base, wildcard = parse_address("192.0.2.0 0.0.0.255")
        self.assertEqual(wildcard, 255)
        self.assertEqual(base, int(__import__("ipaddress").IPv4Address("192.0.2.0")))

    def test_parse_bare(self):
        self.assertEqual(parse_address("192.0.2.1")[1], 0)

    def test_parse_invalid(self):
        with self.assertRaises(EngineeringError):
            parse_address("nonsense here")

    def test_wildcard_netmask_warning(self):
        findings = wildcard_findings("192.0.2.0 255.255.255.0")
        self.assertIn("ACL_WILDCARD_LOOKS_LIKE_MASK", {f.code for f in findings})

    def test_wildcard_correct(self):
        self.assertEqual(wildcard_findings("192.0.2.0 0.0.0.255"), [])

    def test_wildcard_invalid(self):
        findings = wildcard_findings("not an address")
        self.assertEqual(findings[0].code, "ACL_INVALID_ADDRESS")


class TestRuleCoverage(unittest.TestCase):
    def test_any_covers_specific(self):
        self.assertTrue(rule_covers(AclRule(10, "deny", "ip", "any", "any"), AclRule(20, "permit", "tcp", "host 192.0.2.1", "any", 80)))

    def test_specific_does_not_cover_any(self):
        self.assertFalse(rule_covers(AclRule(10, "deny", "ip", "host 192.0.2.1", "any"), AclRule(20, "permit", "ip", "any", "any")))

    def test_port_specificity(self):
        self.assertFalse(rule_covers(AclRule(10, "deny", "tcp", "any", "any", 80), AclRule(20, "permit", "tcp", "any", "any", 443)))
        self.assertTrue(rule_covers(AclRule(10, "deny", "tcp", "any", "any"), AclRule(20, "permit", "tcp", "any", "any", 443)))

    def test_protocol_specificity(self):
        self.assertFalse(rule_covers(AclRule(10, "deny", "tcp", "any", "any"), AclRule(20, "permit", "udp", "any", "any")))


class TestAclValidation(unittest.TestCase):
    def acl(self, rules, direction="in", acl_type="extended", interface="I1"):
        return Acl("ACL-1", "R1", acl_type, tuple(rules), direction, interface)

    def test_valid(self):
        findings = validate_acl(self.acl([AclRule(10, "permit", "tcp", "192.0.2.0 0.0.0.255", "any", 80)]))
        codes = {f.code for f in findings}
        self.assertNotIn("ACL_RULE_SHADOWED", codes)
        self.assertIn("ACL_IMPLICIT_DENY", codes)

    def test_missing_direction(self):
        findings = validate_acl(self.acl([AclRule(10, "permit")], direction=None))
        self.assertIn("ACL_DIRECTION_MISSING", {f.code for f in findings})

    def test_shadowed(self):
        findings = validate_acl(self.acl([AclRule(10, "deny", "ip", "any", "any"), AclRule(20, "permit", "tcp", "any", "any", 80)]))
        self.assertIn("ACL_RULE_SHADOWED", {f.code for f in findings})

    def test_unreachable(self):
        findings = validate_acl(self.acl([AclRule(10, "permit", "ip", "any", "any"), AclRule(20, "permit", "tcp", "any", "any", 80)]))
        self.assertIn("ACL_RULE_UNREACHABLE", {f.code for f in findings})

    def test_duplicate_sequence(self):
        findings = validate_acl(self.acl([AclRule(10, "permit"), AclRule(10, "deny")]))
        self.assertIn("ACL_DUPLICATE_SEQUENCE", {f.code for f in findings})

    def test_invalid_action(self):
        findings = validate_acl(self.acl([AclRule(10, "drop")]))
        self.assertIn("ACL_INVALID_ACTION", {f.code for f in findings})

    def test_no_permit(self):
        findings = validate_acl(self.acl([AclRule(10, "deny", "ip", "any", "any")]))
        self.assertIn("ACL_NO_PERMIT", {f.code for f in findings})

    def test_standard_with_destination(self):
        findings = validate_acl(self.acl([AclRule(10, "permit", "ip", "any", "host 192.0.2.1")], acl_type="standard"))
        self.assertIn("ACL_STANDARD_WITH_DESTINATION", {f.code for f in findings})

    def test_port_on_non_tcp(self):
        findings = validate_acl(self.acl([AclRule(10, "permit", "icmp", "any", "any", 80)]))
        self.assertIn("ACL_PORT_ON_NON_TCP", {f.code for f in findings})

    def test_invalid_type(self):
        findings = validate_acl(self.acl([AclRule(10, "permit")], acl_type="magic"))
        self.assertIn("ACL_INVALID_TYPE", {f.code for f in findings})


class TestFlowEvaluation(unittest.TestCase):
    def test_permit_then_implicit_deny(self):
        acl = Acl("A1", "R1", "extended", (AclRule(10, "permit", "tcp", "192.0.2.0 0.0.0.255", "any", 80),), "in", "I1")
        self.assertEqual(evaluate_flow(acl, {"protocol": "tcp", "source": "192.0.2.10", "destination": "198.51.100.10", "port": 80}), "permit")
        self.assertEqual(evaluate_flow(acl, {"protocol": "tcp", "source": "192.0.2.10", "destination": "198.51.100.10", "port": 443}), "deny")

    def test_deny_before_permit(self):
        acl = Acl("A1", "R1", "extended", (AclRule(10, "deny", "ip", "any", "any"), AclRule(20, "permit", "ip", "any", "any")), "in", "I1")
        self.assertEqual(evaluate_flow(acl, {"protocol": "icmp", "source": "192.0.2.10", "destination": "198.51.100.10"}), "deny")

    def test_invalid_flow(self):
        acl = Acl("A1", "R1", "extended")
        with self.assertRaises(EngineeringError):
            evaluate_flow(acl, {"source": "bad", "destination": "also-bad"})


class TestAclRuleParsing(unittest.TestCase):
    def test_extended(self):
        rule = parse_acl_rule("permit tcp 192.0.2.0 0.0.0.255 any eq 80", 10)
        self.assertEqual(rule.protocol, "tcp")
        self.assertEqual(rule.source, "192.0.2.0 0.0.0.255")
        self.assertEqual(rule.destination, "any")
        self.assertEqual(rule.port, 80)

    def test_standard(self):
        rule = parse_acl_rule("permit 192.0.2.0 0.0.0.255", 10)
        self.assertEqual(rule.protocol, "ip")
        self.assertEqual(rule.source, "192.0.2.0 0.0.0.255")

    def test_host(self):
        rule = parse_acl_rule("deny host 192.0.2.1 any", 20)
        self.assertEqual(rule.source, "host 192.0.2.1")

    def test_invalid(self):
        with self.assertRaises(EngineeringError):
            parse_acl_rule("permit", 10)


if __name__ == "__main__":
    unittest.main()
