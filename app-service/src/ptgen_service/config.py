"""Service configuration from the environment.

Secrets and commercial values never have production defaults in source.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path
    artifact_root: Path
    secret_key: str
    session_ttl_seconds: int = 3600
    reservation_ttl_seconds: int = 900
    max_request_bytes: int = 1_000_000
    max_artifact_bytes: int = 10_000_000
    login_rate_limit: int = 5
    login_rate_window_seconds: int = 60
    api_rate_limit: int = 120
    api_rate_window_seconds: int = 60
    cookie_name: str = "ptgen_session"
    cookie_secure: bool = True
    environment: str = "production"
    job_lease_seconds: int = 300
    job_max_attempts: int = 3
    download_token_ttl_seconds: int = 300
    database_url: str | None = None
    db_pool_size: int = 10
    db_pool_timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        if len(self.secret_key) < 32:
            raise ValueError("secret_key must be at least 32 characters")
        if self.environment not in ("production", "development", "test"):
            raise ValueError(f"invalid environment {self.environment!r}")
        if self.session_ttl_seconds < 60 or self.reservation_ttl_seconds < 60:
            raise ValueError("TTLs must be at least 60 seconds")
        if self.job_lease_seconds < 30 or self.job_max_attempts < 1 or self.download_token_ttl_seconds < 1:
            raise ValueError("job lease, attempts, and download TTL are invalid")
        if self.max_request_bytes < 1024 or self.max_artifact_bytes < 1024:
            raise ValueError("size limits are too small")
        if self.db_pool_size < 1 or self.db_pool_timeout_seconds <= 0:
            raise ValueError("database pool settings are invalid")
        if self.environment == "production" and not self.database_url:
            raise ValueError(
                "PTGEN_DATABASE_URL is required in production; refusing to fall back to SQLite"
            )
        if self.database_url and not self.database_url.startswith(("postgresql://", "postgres://")):
            raise ValueError("PTGEN_DATABASE_URL must be a PostgreSQL connection string")

    @property
    def cookie_secure_flag(self) -> bool:
        return self.cookie_secure

    @classmethod
    def from_env(cls) -> "Settings":
        secret = os.environ.get("PTGEN_SECRET_KEY")
        if not secret:
            raise ValueError("PTGEN_SECRET_KEY is required")
        return cls(
            database_path=Path(os.environ.get("PTGEN_DATABASE", "service.db")),
            artifact_root=Path(os.environ.get("PTGEN_ARTIFACT_ROOT", "artifacts")),
            secret_key=secret,
            session_ttl_seconds=int(os.environ.get("PTGEN_SESSION_TTL_SECONDS", "3600")),
            reservation_ttl_seconds=int(os.environ.get("PTGEN_RESERVATION_TTL_SECONDS", "900")),
            max_request_bytes=int(os.environ.get("PTGEN_MAX_REQUEST_BYTES", "1000000")),
            max_artifact_bytes=int(os.environ.get("PTGEN_MAX_ARTIFACT_BYTES", "10000000")),
            login_rate_limit=int(os.environ.get("PTGEN_LOGIN_RATE_LIMIT", "5")),
            login_rate_window_seconds=int(os.environ.get("PTGEN_LOGIN_RATE_WINDOW", "60")),
            api_rate_limit=int(os.environ.get("PTGEN_API_RATE_LIMIT", "120")),
            api_rate_window_seconds=int(os.environ.get("PTGEN_API_RATE_WINDOW", "60")),
            cookie_name=os.environ.get("PTGEN_COOKIE_NAME", "ptgen_session"),
            cookie_secure=os.environ.get("PTGEN_COOKIE_SECURE", "true").lower() != "false",
            environment=os.environ.get("PTGEN_ENV", "production"),
            job_lease_seconds=int(os.environ.get("PTGEN_JOB_LEASE_SECONDS", "300")),
            job_max_attempts=int(os.environ.get("PTGEN_JOB_MAX_ATTEMPTS", "3")),
            download_token_ttl_seconds=int(os.environ.get("PTGEN_DOWNLOAD_TOKEN_TTL", "300")),
            database_url=os.environ.get("PTGEN_DATABASE_URL"),
            db_pool_size=int(os.environ.get("PTGEN_DB_POOL_SIZE", "10")),
            db_pool_timeout_seconds=float(os.environ.get("PTGEN_DB_POOL_TIMEOUT", "30")),
        )
