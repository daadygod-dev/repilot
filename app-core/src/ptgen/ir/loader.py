"""Load, validate, and semantically check IR documents."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..errors import Finding, IrSemanticError, Severity
from ..limits import DEFAULT_LIMITS, Limits
from .schema import IrSchemaValidator
from .semantic import semantic_findings
from .version import check_version


@dataclass
class IrLoadResult:
    ir: dict[str, Any] | None
    findings: list[Finding] = field(default_factory=list)

    @property
    def errors(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity is Severity.ERROR]

    @property
    def ok(self) -> bool:
        return self.ir is not None and not self.errors

    def require(self) -> dict[str, Any]:
        if not self.ok:
            first = self.errors[0] if self.errors else Finding("IR_INVALID", Severity.ERROR, "IR is invalid")
            raise IrSemanticError(first.code, first.message, first.path, first.details)
        assert self.ir is not None
        return self.ir


class IrLoader:
    """Parse JSON, check limits, version, schema, then semantic checks."""

    def __init__(self, validator: IrSchemaValidator | None = None, limits: Limits = DEFAULT_LIMITS) -> None:
        self._validator = validator or IrSchemaValidator()
        self.limits = limits

    def load_file(self, path: str | Path) -> IrLoadResult:
        target = Path(path)
        size = target.stat().st_size
        if size > self.limits.max_ir_bytes:
            return IrLoadResult(
                None,
                [
                    Finding(
                        "IR_LIMIT_EXCEEDED",
                        Severity.ERROR,
                        f"IR file is {size} bytes; limit is {self.limits.max_ir_bytes}",
                        details={"limit": self.limits.max_ir_bytes, "actual": size},
                    )
                ],
            )
        return self.loads(target.read_text(encoding="utf-8"))

    def loads(self, text: str) -> IrLoadResult:
        size = len(text.encode("utf-8"))
        if size > self.limits.max_ir_bytes:
            return IrLoadResult(
                None,
                [
                    Finding(
                        "IR_LIMIT_EXCEEDED",
                        Severity.ERROR,
                        f"IR text is {size} bytes; limit is {self.limits.max_ir_bytes}",
                        details={"limit": self.limits.max_ir_bytes, "actual": size},
                    )
                ],
            )
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            return IrLoadResult(
                None,
                [Finding("IR_JSON_INVALID", Severity.ERROR, f"IR is not valid JSON: {exc}", f"/line/{exc.lineno}")],
            )
        except RecursionError:
            return IrLoadResult(
                None,
                [Finding("IR_JSON_TOO_DEEP", Severity.ERROR, "IR JSON nesting exceeds the parser recursion limit")],
            )
        return self.load_object(data)

    def _limit_findings(self, data: dict[str, Any]) -> list[Finding]:
        findings: list[Finding] = []

        def enforce(name: str, actual: int, limit: int) -> None:
            if actual > limit:
                findings.append(
                    Finding(
                        "IR_LIMIT_EXCEEDED",
                        Severity.ERROR,
                        f"{name} count {actual} exceeds limit {limit}",
                        details={"object": name, "limit": limit, "actual": actual},
                    )
                )

        devices = [device for device in data.get("devices") or [] if isinstance(device, dict)]
        enforce("devices", len(devices), self.limits.max_ir_devices)
        enforce("interfaces", sum(len(device.get("interfaces") or []) for device in devices), self.limits.max_ir_interfaces)
        enforce("links", len(data.get("links") or []), self.limits.max_ir_links)
        enforce("segments", len(data.get("segments") or []), self.limits.max_ir_segments)
        services = data.get("services") or {}
        service_count = sum(len(services.get(key) or []) for key in ("dhcp_pools", "nat_rules", "acls", "wireless"))
        routing = services.get("routing") or {}
        service_count += sum(len(routing.get(key) or []) for key in ("static_routes", "ospf_processes"))
        enforce("services", service_count, self.limits.max_ir_services)
        return findings

    def load_object(self, data: Any) -> IrLoadResult:
        if not isinstance(data, dict):
            return IrLoadResult(
                None,
                [Finding("IR_OBJECT_INVALID", Severity.ERROR, f"IR must be a JSON object, got {type(data).__name__}", "/")],
            )
        findings: list[Finding] = []
        version = data.get("ir_version")
        if version is None:
            findings.append(Finding("IR_VERSION_MISSING", Severity.ERROR, "IR has no ir_version", "/ir_version"))
        else:
            findings.extend(check_version(str(version)))
        findings.extend(self._limit_findings(data))
        if any(finding.severity is Severity.ERROR for finding in findings):
            findings.sort(key=lambda finding: (finding.path, finding.code))
            return IrLoadResult(data, findings)
        try:
            findings.extend(self._validator.validate(data))
        except RecursionError:
            findings.append(Finding("IR_SCHEMA_TOO_DEEP", Severity.ERROR, "IR nesting exceeds the schema validator recursion limit"))
        if not any(finding.severity is Severity.ERROR for finding in findings):
            findings.extend(semantic_findings(data))
        findings.sort(key=lambda finding: (finding.path, finding.code))
        return IrLoadResult(data, findings)
