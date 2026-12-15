"""Rule dispatch."""
from __future__ import annotations

from ..errors import EngineeringError
from .context import ValidationContext
from .report import RuleResult, ValidationReport
from .rules import RULES


def validate(context: ValidationContext, rule_ids: list[str] | None = None) -> ValidationReport:
    selected = list(rule_ids) if rule_ids is not None else list(RULES)
    unknown = [rule_id for rule_id in selected if rule_id not in RULES]
    if unknown:
        raise EngineeringError("VALIDATION_UNKNOWN_RULE", f"Unknown validation rules: {unknown}")
    report = ValidationReport()
    for rule_id in selected:
        findings = RULES[rule_id](context)
        for finding in findings:
            finding.details.setdefault("rule_id", rule_id)
        report.results[rule_id] = RuleResult.from_findings(rule_id, findings)
    return report
