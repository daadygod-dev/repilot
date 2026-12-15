"""Structured, redacted observation events for future logging and audit."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from .security import redact_secrets


from .security import redact_secrets

_SECRET_KEY = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization|credential)")


class Stage(str, Enum):
    REQUIREMENTS = "requirements"
    IR_COMPILE = "ir_compile"
    IR_VALIDATION = "ir_validation"
    TOPOLOGY = "topology"
    NETWORK_PLANNING = "network_planning"
    CONFIGURATION = "configuration"
    VALIDATION = "validation"
    EXPORT = "export"


class EventStatus(str, Enum):
    STARTED = "started"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4()}"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _redact(value):
    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, dict):
        return {
            key: ("<redacted>" if _SECRET_KEY.search(str(key)) else _redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


@dataclass(frozen=True)
class ObservationEvent:
    event_id: str
    job_id: str
    correlation_id: str
    stage: str
    status: str
    timestamp: str
    duration_ms: float | None = None
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "job_id": self.job_id,
            "correlation_id": self.correlation_id,
            "stage": self.stage,
            "status": self.status,
            "timestamp": self.timestamp,
            "duration_ms": self.duration_ms,
            "details": _redact(self.details),
        }


class EventRecorder:
    """Append-only in-memory event list. Future sinks can consume to_dicts()."""

    def __init__(self, job_id: str | None = None, correlation_id: str | None = None) -> None:
        self.job_id = job_id or new_id("JOB")
        self.correlation_id = correlation_id or new_id("CORR")
        self._events: list[ObservationEvent] = []

    def emit(self, stage: Stage, status: EventStatus, duration_ms: float | None = None, details: dict | None = None) -> ObservationEvent:
        event = ObservationEvent(
            event_id=new_id("EVT"),
            job_id=self.job_id,
            correlation_id=self.correlation_id,
            stage=stage.value,
            status=status.value,
            timestamp=utc_now(),
            duration_ms=round(duration_ms, 3) if duration_ms is not None else None,
            details=dict(details or {}),
        )
        self._events.append(event)
        return event

    @property
    def events(self) -> list[ObservationEvent]:
        return list(self._events)

    def to_dicts(self) -> list[dict]:
        return [event.to_dict() for event in self._events]
