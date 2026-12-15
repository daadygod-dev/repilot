"""Structured findings and errors shared by every engine."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    SKIP = "skip"


@dataclass(frozen=True)
class Finding:
    """One structured diagnostic."""

    code: str
    severity: Severity
    message: str
    path: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def blocking(self) -> bool:
        return self.severity is Severity.ERROR

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "path": self.path,
            "details": dict(self.details),
        }

    def __str__(self) -> str:
        location = f" [{self.path}]" if self.path else ""
        return f"{self.severity.value.upper()} {self.code}{location}: {self.message}"


class PTGenError(Exception):
    """Base error carrying a structured finding."""

    def __init__(
        self,
        code: str,
        message: str,
        path: str = "",
        details: dict[str, Any] | None = None,
        severity: Severity = Severity.ERROR,
    ) -> None:
        super().__init__(message)
        self.finding = Finding(code, severity, message, path, details or {})

    @property
    def code(self) -> str:
        return self.finding.code

    def to_dict(self) -> dict[str, Any]:
        return self.finding.to_dict()


class IrSchemaError(PTGenError):
    """IR does not conform to its JSON Schema."""


class IrSemanticError(PTGenError):
    """IR is schema-valid but semantically inconsistent."""


class IrVersionError(PTGenError):
    """IR version is unsupported."""


class TopologyError(PTGenError):
    """Topology references or assignments are invalid."""


class EngineeringError(PTGenError):
    """A network engineering plan cannot be produced."""


class ConfigurationError(PTGenError):
    """Configuration planning failed."""


class UnsupportedCapabilityError(PTGenError):
    """A requested capability has no acceptable evidence."""


class ExportNotAvailableError(PTGenError):
    """Packet Tracer export is not authorized or not implemented."""
