"""Exporter interface and the unavailable Packet Tracer exporter.

This module defines the boundary only. It never writes `.pkt`/`.pka` bytes and
never uses a reverse-engineered codec. Until Cisco authorization and an
acceptance-tested export backend exist, every call returns a blocked status.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol


class ExportStatus(str, Enum):
    SUCCEEDED = "succeeded"
    BLOCKED = "blocked"
    NOT_AUTHORIZED = "not_authorized"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class ExportRequest:
    ir: dict[str, Any]
    output_format: str
    idempotency_key: str = ""

    def __post_init__(self) -> None:
        if self.output_format not in ("pkt", "pka"):
            raise ValueError(f"Unsupported output format {self.output_format!r}")


@dataclass
class ExportResult:
    status: ExportStatus
    code: str
    message: str
    artifact_path: str | None = None
    artifact_sha256: str | None = None
    disclosures: list[str] = field(default_factory=list)

    @property
    def succeeded(self) -> bool:
        return self.status is ExportStatus.SUCCEEDED

    def to_dict(self) -> dict:
        return {
            "status": self.status.value,
            "code": self.code,
            "message": self.message,
            "artifact_path": self.artifact_path,
            "artifact_sha256": self.artifact_sha256,
            "disclosures": list(self.disclosures),
        }


class Exporter(Protocol):
    def preflight(self, request: ExportRequest) -> ExportResult: ...

    def export(self, request: ExportRequest) -> ExportResult: ...


class PacketTracerExporter:
    """Boundary implementation that refuses to generate files."""

    def __init__(self, cisco_authorization: bool = False, backend_available: bool = False) -> None:
        self.cisco_authorization = cisco_authorization
        self.backend_available = backend_available

    def preflight(self, request: ExportRequest) -> ExportResult:
        if not self.cisco_authorization:
            return ExportResult(
                ExportStatus.NOT_AUTHORIZED,
                "EXPORT_NOT_AUTHORIZED",
                "No written Cisco authorization for commercial Packet Tracer generation is recorded; no file will be written.",
                disclosures=["Engineering boundary only. No .pkt/.pka artifact exists."],
            )
        if not self.backend_available:
            return ExportResult(
                ExportStatus.UNSUPPORTED,
                "EXPORT_BACKEND_UNAVAILABLE",
                "No authorized, acceptance-tested Packet Tracer export backend is configured; no file will be written.",
            )
        return ExportResult(
            ExportStatus.UNSUPPORTED,
            "EXPORT_NOT_IMPLEMENTED",
            "The exporter interface is defined but no serialization backend is implemented in this phase.",
        )

    def export(self, request: ExportRequest) -> ExportResult:
        return self.preflight(request)
