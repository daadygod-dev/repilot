"""Entitlement engine: configurable plans, decisions, server authority."""
from __future__ import annotations

import unittest

from ptgen_service.entitlements import PlanDefinition
from ptgen_service.errors import AuthorizationError, ValidationError
from tests.support import ServiceTestCase, test_plans


class TestPlanInstallation(ServiceTestCase):
    def test_no_default(self):
        plans = [PlanDefinition("a", "A", ("pkt_generation",), 10, 1, 1, "calendar_month", False, "block", False)]
        with self.assertRaises(ValidationError):
            self.h.services.entitlements.install_plans(plans)

    def test_two_defaults(self):
        plans = [
            PlanDefinition("a", "A", ("pkt_generation",), 10, 1, 1, "calendar_month", False, "block", True),
            PlanDefinition("b", "B", ("pkt_generation",), 10, 1, 1, "calendar_month", False, "block", True),
        ]
        with self.assertRaises(ValidationError):
            self.h.services.entitlements.install_plans(plans)

    def test_negative_allowance(self):
        plans = [PlanDefinition("a", "A", ("pkt_generation",), -1, 1, 1, "calendar_month", False, "block", True)]
        with self.assertRaises(ValidationError):
            self.h.services.entitlements.install_plans(plans)

    def test_unknown_entitlement(self):
        plans = [PlanDefinition("a", "A", ("magic_generation",), 10, 1, 1, "calendar_month", False, "block", True)]
        with self.assertRaises(ValidationError):
            self.h.services.entitlements.install_plans(plans)

    def test_duplicate_plan_ids(self):
        plans = [
            PlanDefinition("a", "A", ("pkt_generation",), 10, 1, 1, "calendar_month", False, "block", True),
            PlanDefinition("a", "A2", ("pkt_generation",), 20, 2, 2, "calendar_month", False, "block", False),
        ]
        with self.assertRaises(ValidationError):
            self.h.services.entitlements.install_plans(plans)


class TestEntitlementDecisions(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.h.register("ent@example.com")

    def test_free_plan_pkt_allowed(self):
        decision = self.h.services.entitlements.decide(self.user.id, ["pkt"])
        self.assertEqual(decision.decision, "allow")
        self.assertEqual(decision.reason_code, "ENTITLED")

    def test_free_plan_pka_denied(self):
        decision = self.h.services.entitlements.decide(self.user.id, ["pka"])
        self.assertEqual(decision.decision, "deny")
        self.assertEqual(decision.reason_code, "PLAN_UPGRADE_REQUIRED")

    def test_paid_plan_pka_allowed(self):
        self.h.services.entitlements.assign_plan(self.user.id, "pro_test")
        decision = self.h.services.entitlements.decide(self.user.id, ["pkt", "pka"])
        self.assertEqual(decision.decision, "allow")

    def test_require_raises_for_pka(self):
        with self.assertRaises(AuthorizationError) as caught:
            self.h.services.entitlements.require(self.user.id, ["pka"])
        self.assertEqual(caught.exception.code, "PLAN_UPGRADE_REQUIRED")

    def test_decision_persisted(self):
        self.h.services.entitlements.decide(self.user.id, ["pkt"])
        with self.h.services.db.read() as connection:
            count = connection.execute("SELECT COUNT(*) AS n FROM entitlement_decisions").fetchone()["n"]
        self.assertEqual(count, 1)

    def test_server_authoritative(self):
        self.assertEqual(self.h.services.entitlements.decide(self.user.id, ["pka"]).decision, "deny")
        self.h.services.entitlements.assign_plan(self.user.id, "pro_test")
        self.assertEqual(self.h.services.entitlements.decide(self.user.id, ["pka"]).decision, "allow")

    def test_unknown_output(self):
        with self.assertRaises(ValidationError):
            self.h.services.entitlements.decide(self.user.id, ["zip"])

    def test_empty_output(self):
        with self.assertRaises(ValidationError):
            self.h.services.entitlements.decide(self.user.id, [])

    def test_plan_costs_come_from_configuration(self):
        free = self.h.services.entitlements.plan_for_user(self.user.id)
        self.assertEqual(free.pkt_cost, 10)
        self.assertEqual(free.pka_cost, 0)
        paid = self.h.services.entitlements.assign_plan(self.user.id, "pro_test")
        self.assertEqual(paid.pkt_cost, 5)
        self.assertEqual(paid.pka_cost, 20)


if __name__ == "__main__":
    unittest.main()
