"""Structured service errors with stable codes and HTTP statuses."""
from __future__ import annotations

from typing import Any


class ServiceError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class ValidationError(ServiceError):
    def __init__(self, code: str, message: str, details: dict | None = None) -> None:
        super().__init__(code, message, 422, details)


class AuthenticationError(ServiceError):
    def __init__(self, code: str = "AUTHENTICATION_REQUIRED", message: str = "Authentication required") -> None:
        super().__init__(code, message, 401)


class AuthorizationError(ServiceError):
    def __init__(self, code: str = "FORBIDDEN", message: str = "Operation not permitted") -> None:
        super().__init__(code, message, 403)


class NotFoundError(ServiceError):
    def __init__(self, code: str = "NOT_FOUND", message: str = "Resource not found") -> None:
        super().__init__(code, message, 404)


class ConflictError(ServiceError):
    def __init__(self, code: str, message: str, details: dict | None = None) -> None:
        super().__init__(code, message, 409, details)


class RateLimitError(ServiceError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("RATE_LIMITED", "Too many requests", 429, {"retry_after_seconds": retry_after_seconds})


class InsufficientCreditsError(ServiceError):
    def __init__(self, balance: int, required: int, period_id: str) -> None:
        super().__init__(
            "INSUFFICIENT_GENERATION_CREDITS",
            "Not enough generation credits for this operation",
            402,
            {"balance": balance, "required": required, "period_id": period_id},
        )
