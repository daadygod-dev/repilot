"""Validation report structures."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..errors import Finding, Severity


@dataclass
class RuleResult:
    rule_id: str
    status: str  # pass | warning | fail | skip
    findings: list[Finding] = field(default_factory=list)

    @classmethod
    def from_findings(cls, rule_id: str, findings: list[Finding]) -> "RuleResult":
        severities = {finding.severity for finding in findings}
        if Severity.ERROR in severities:
            status = "fail"
        elif Severity.WARNING in severities:
            status = "warning"
        elif Severity.SKIP in severities:
            status = "skip"
        else:
            status = "pass"
        return cls(rule_id, status, findings)

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "status": self.status,
            "findings": [finding.to_dict() for finding in self.findings],
        }


@dataclass
class ValidationReport:
    results: dict[str, RuleResult] = field(default_factory=dict)

    @property
    def findings(self) -> list[Finding]:
        return [finding for result in self.results.values() for finding in result.findings]

    @property
    def errors(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity is Severity.WARNING]

    @property
    def skipped(self) -> list[str]:
        return [rule_id for rule_id, result in self.results.items() if result.status == "skip"]

    @property
    def overall_status(self) -> str:
        if any(result.status == "fail" for result in self.results.values()):
            return "fail"
        if any(result.status == "warning" for result in self.results.values()):
            return "pass_with_warnings"
        return "pass"

    @property
    def ok(self) -> bool:
        return self.overall_status != "fail"

    def to_dict(self) -> dict:
        return {
            "overall_status": self.overall_status,
            "blocking_rule_ids": sorted({finding.details.get("rule_id", "") for finding in self.errors} - {""}),
            "findings_count": len(self.findings),
            "results": {rule_id: result.to_dict() for rule_id, result in sorted(self.results.items())},
            "skipped_rules": sorted(self.skipped),
        }
