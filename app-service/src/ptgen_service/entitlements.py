"""Configurable entitlement engine.

Plan values are configuration supplied by the product owner. This module ships
no plan names, prices, or credit amounts.
"""
from __future__ import annotations

from dataclasses import dataclass

from .audit import AuditService
from .db import Database
from .errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from .util import dumps, isoformat, new_id

FEATURES = {"pkt_generation", "pka_generation"}
OUTPUT_FEATURE = {"pkt": "pkt_generation", "pka": "pka_generation"}


@dataclass(frozen=True)
class PlanDefinition:
    plan_id: str
    display_name: str
    entitlements: tuple[str, ...]
    monthly_allowance: int
    pkt_cost: int
    pka_cost: int
    reset_policy: str
    rollover: bool
    overage_policy: str
    is_default: bool = False

    def validate(self) -> None:
        if not self.plan_id or not self.display_name:
            raise ValidationError("PLAN_INVALID", "Plan ID and display name are required")
        if not set(self.entitlements) <= FEATURES:
            raise ValidationError("PLAN_INVALID", f"Unknown entitlements {sorted(set(self.entitlements) - FEATURES)}")
        for name, value in (("monthly_allowance", self.monthly_allowance), ("pkt_cost", self.pkt_cost), ("pka_cost", self.pka_cost)):
            if not isinstance(value, int) or value < 0:
                raise ValidationError("PLAN_INVALID", f"{name} must be a non-negative integer")
        if self.reset_policy not in ("calendar_month", "signup_anniversary"):
            raise ValidationError("PLAN_INVALID", "Invalid reset policy")
        if self.overage_policy not in ("block", "pay_as_you_go"):
            raise ValidationError("PLAN_INVALID", "Invalid overage policy")


@dataclass(frozen=True)
class Plan:
    plan_id: str
    display_name: str
    entitlements: frozenset[str]
    monthly_allowance: int
    pkt_cost: int
    pka_cost: int
    reset_policy: str
    rollover: bool
    overage_policy: str
    is_default: bool

    def cost_for(self, output_format: str) -> int:
        if output_format == "pkt":
            return self.pkt_cost
        if output_format == "pka":
            return self.pka_cost
        raise ValidationError("OUTPUT_FORMAT_INVALID", f"Unknown output format {output_format!r}")


@dataclass(frozen=True)
class EntitlementDecision:
    id: str
    user_id: str
    plan_id: str
    requested_outputs: tuple[str, ...]
    decision: str
    reason_code: str
    created_at: str


def _plan_from_row(row, entitlements: set[str]) -> Plan:
    return Plan(
        plan_id=row["plan_id"],
        display_name=row["display_name"],
        entitlements=frozenset(entitlements),
        monthly_allowance=row["monthly_allowance"],
        pkt_cost=row["pkt_cost"],
        pka_cost=row["pka_cost"],
        reset_policy=row["reset_policy"],
        rollover=bool(row["rollover"]),
        overage_policy=row["overage_policy"],
        is_default=bool(row["is_default"]),
    )


class EntitlementService:
    def __init__(self, database: Database, audit: AuditService | None = None) -> None:
        self.db = database
        self.audit = audit

    def install_plans(self, plans: list[PlanDefinition]) -> None:
        if not plans:
            raise ValidationError("PLAN_INVALID", "At least one plan is required")
        for plan in plans:
            plan.validate()
        if len({plan.plan_id for plan in plans}) != len(plans):
            raise ValidationError("PLAN_INVALID", "Plan IDs must be unique")
        if sum(1 for plan in plans if plan.is_default) != 1:
            raise ValidationError("PLAN_INVALID", "Exactly one default plan is required")
        now = isoformat()
        with self.db.transaction() as connection:
            for plan in plans:
                if plan.is_default:
                    connection.execute("UPDATE plans SET is_default = 0 WHERE plan_id != ?", (plan.plan_id,))
                connection.execute(
                    "INSERT INTO plans(plan_id, display_name, monthly_allowance, pkt_cost, pka_cost, reset_policy, rollover, overage_policy, is_default, active, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?) "
                    "ON CONFLICT(plan_id) DO UPDATE SET display_name=excluded.display_name, monthly_allowance=excluded.monthly_allowance, "
                    "pkt_cost=excluded.pkt_cost, pka_cost=excluded.pka_cost, reset_policy=excluded.reset_policy, rollover=excluded.rollover, "
                    "overage_policy=excluded.overage_policy, is_default=excluded.is_default, active=1, updated_at=excluded.updated_at",
                    (plan.plan_id, plan.display_name, plan.monthly_allowance, plan.pkt_cost, plan.pka_cost, plan.reset_policy, int(plan.rollover), plan.overage_policy, int(plan.is_default), now),
                )
                connection.execute("DELETE FROM plan_entitlements WHERE plan_id = ?", (plan.plan_id,))
                for feature in sorted(set(plan.entitlements)):
                    connection.execute("INSERT INTO plan_entitlements(plan_id, feature) VALUES (?, ?)", (plan.plan_id, feature))
            defaults = connection.execute("SELECT COUNT(*) AS n FROM plans WHERE is_default = 1 AND active = 1").fetchone()["n"]
            if defaults != 1:
                raise ConflictError("PLAN_DEFAULT_CONFLICT", "Exactly one active default plan is required")

    def default_plan(self) -> Plan:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM plans WHERE is_default = 1 AND active = 1").fetchone()
            if row is None:
                raise NotFoundError("PLAN_NOT_CONFIGURED", "No default plan is configured")
            entitlements = {r["feature"] for r in connection.execute("SELECT feature FROM plan_entitlements WHERE plan_id = ?", (row["plan_id"],))}
        return _plan_from_row(row, entitlements)

    def plan_for_user(self, user_id: str) -> Plan:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT p.* FROM subscriptions s JOIN plans p ON p.plan_id = s.plan_id "
                "WHERE s.user_id = ? AND s.status = 'active' AND p.active = 1",
                (user_id,),
            ).fetchone()
            if row is None:
                row = connection.execute("SELECT * FROM plans WHERE is_default = 1 AND active = 1").fetchone()
            if row is None:
                raise NotFoundError("PLAN_NOT_CONFIGURED", "No plan is configured for this account")
            entitlements = {r["feature"] for r in connection.execute("SELECT feature FROM plan_entitlements WHERE plan_id = ?", (row["plan_id"],))}
        return _plan_from_row(row, entitlements)

    def assign_plan(self, user_id: str, plan_id: str, actor_user_id: str | None = None) -> Plan:
        now = isoformat()
        with self.db.transaction() as connection:
            plan_row = connection.execute("SELECT * FROM plans WHERE plan_id = ? AND active = 1", (plan_id,)).fetchone()
            if plan_row is None:
                raise NotFoundError("PLAN_NOT_FOUND", "Plan not found")
            existing = connection.execute("SELECT user_id FROM subscriptions WHERE user_id = ?", (user_id,)).fetchone()
            if existing:
                connection.execute("UPDATE subscriptions SET plan_id = ?, status = 'active', updated_at = ? WHERE user_id = ?", (plan_id, now, user_id))
            else:
                connection.execute(
                    "INSERT INTO subscriptions(user_id, plan_id, status, started_at, updated_at) VALUES (?, ?, 'active', ?, ?)",
                    (user_id, plan_id, now, now),
                )
            entitlements = {r["feature"] for r in connection.execute("SELECT feature FROM plan_entitlements WHERE plan_id = ?", (plan_id,))}
            plan = _plan_from_row(plan_row, entitlements)
        if self.audit:
            self.audit.record("entitlement.plan_assigned", "user", user_id, actor_user_id=actor_user_id, metadata={"plan_id": plan_id})
        return plan

    def decide(self, user_id: str, requested_outputs: list[str]) -> EntitlementDecision:
        if not requested_outputs:
            raise ValidationError("OUTPUT_REQUIRED", "At least one output format is required")
        unknown = [value for value in requested_outputs if value not in OUTPUT_FEATURE]
        if unknown:
            raise ValidationError("OUTPUT_FORMAT_INVALID", f"Unknown output formats {unknown}")
        plan = self.plan_for_user(user_id)
        missing = sorted({OUTPUT_FEATURE[value] for value in requested_outputs} - plan.entitlements)
        decision = "deny" if missing else "allow"
        reason = "PLAN_UPGRADE_REQUIRED" if missing else "ENTITLED"
        decision_id = new_id("ent")
        now = isoformat()
        with self.db.transaction() as connection:
            connection.execute(
                "INSERT INTO entitlement_decisions(id, user_id, plan_id, requested_outputs, decision, reason_code, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (decision_id, user_id, plan.plan_id, dumps(sorted(requested_outputs)), decision, reason, now),
            )
        return EntitlementDecision(decision_id, user_id, plan.plan_id, tuple(sorted(requested_outputs)), decision, reason, now)

    def require(self, user_id: str, requested_outputs: list[str]) -> EntitlementDecision:
        decision = self.decide(user_id, requested_outputs)
        if decision.decision != "allow":
            raise AuthorizationError("PLAN_UPGRADE_REQUIRED", "The requested output format requires an upgraded plan")
        return decision

    def provision_user(self, user_id: str, credits) -> Plan:
        """Assign the default plan and apply the current-period allowance once."""
        plan = self.default_plan()
        self.assign_plan(user_id, plan.plan_id)
        period = credits.current_period(plan.reset_policy)
        credits.ensure_account(user_id, period)
        credits.reset(user_id, plan.monthly_allowance, period)
        return plan
