"""Structured JSON logging, redaction, and health registry."""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Callable

from .security import redact


def _redact_value(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {key: "<redacted>" if any(word in str(key).lower() for word in ("password", "secret", "token", "api_key", "authorization")) else _redact_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "event": getattr(record, "event", record.getMessage()),
            "correlation_id": getattr(record, "correlation_id", None),
            "user_id": getattr(record, "user_id", None),
            "details": _redact_value(getattr(record, "details", {})),
        }
        return json.dumps(payload, sort_keys=True)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("ptgen_service")
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.propagate = False
    return logger


def log_event(
    event: str,
    *,
    correlation_id: str | None = None,
    user_id: str | None = None,
    details: dict | None = None,
    level: int = logging.INFO,
    logger: logging.Logger | None = None,
) -> None:
    target = logger or logging.getLogger("ptgen_service")
    target.log(
        level,
        event,
        extra={"event": event, "correlation_id": correlation_id, "user_id": user_id, "details": details or {}},
    )


class HealthRegistry:
    def __init__(self) -> None:
        self._checks: dict[str, Callable[[], bool]] = {}

    def register(self, name: str, check: Callable[[], bool]) -> None:
        self._checks[name] = check

    def readiness(self) -> dict:
        results = {}
        for name, check in sorted(self._checks.items()):
            try:
                results[name] = {"ok": bool(check())}
            except Exception as exc:  # noqa: BLE001 - health must never raise
                results[name] = {"ok": False, "error": type(exc).__name__}
        return {"ready": all(item["ok"] for item in results.values()), "checks": results}
