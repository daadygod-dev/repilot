"""JSON Schema validation for the generation IR."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from ..errors import Finding, IrSchemaError, Severity
from ..paths import schema_path


def _pointer(parts) -> str:
    return "/" + "/".join(str(part) for part in parts) if parts else "/"


class IrSchemaValidator:
    """Validate IR objects against the knowledge-base schema."""

    def __init__(self, schema: dict[str, Any] | None = None, path: Path | None = None) -> None:
        if schema is None:
            resolved = path or schema_path("generation-ir.schema.json")
            if not resolved.exists():
                raise IrSchemaError(
                    "IR_SCHEMA_MISSING",
                    f"IR schema not found at {resolved}",
                    details={"path": str(resolved)},
                )
            schema = json.loads(resolved.read_text(encoding="utf-8"))
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as exc:
            raise IrSchemaError("IR_SCHEMA_INVALID", f"IR schema is not valid: {exc.message}") from exc
        self.schema = schema
        self._validator = Draft202012Validator(schema)

    def validate(self, data: Any) -> list[Finding]:
        findings: list[Finding] = []
        errors = sorted(self._validator.iter_errors(data), key=lambda error: list(error.absolute_path))
        for error in errors:
            findings.append(
                Finding(
                    "IR_SCHEMA_VIOLATION",
                    Severity.ERROR,
                    error.message,
                    _pointer(error.absolute_path),
                    {"validator": error.validator, "validator_value": error.validator_value},
                )
            )
        return findings
