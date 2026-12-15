"""Append-only audit trail."""
from __future__ import annotations

import sqlite3

from .db import Database
from .security import redact
from .util import dumps, new_id, isoformat


class AuditService:
    def __init__(self, database: Database) -> None:
        self.db = database

    def record(
        self,
        action: str,
        target_type: str,
        target_id: str | None = None,
        *,
        actor_user_id: str | None = None,
        outcome: str = "success",
        correlation_id: str | None = None,
        metadata: dict | None = None,
        connection: sqlite3.Connection | None = None,
    ) -> str:
        event_id = new_id("aud")
        payload = redact(dumps(metadata or {}))
        values = (event_id, actor_user_id, action, target_type, target_id, outcome, correlation_id, payload, isoformat())
        sql = (
            "INSERT INTO audit_events(id, actor_user_id, action, target_type, target_id, outcome, correlation_id, metadata, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
        )
        if connection is not None:
            connection.execute(sql, values)
        else:
            with self.db.transaction() as own:
                own.execute(sql, values)
        return event_id

    def list_recent(self, limit: int = 100) -> list[dict]:
        with self.db.read() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_events ORDER BY created_at DESC LIMIT ?", (min(max(limit, 1), 1000),)
            ).fetchall()
        return [dict(row) for row in rows]
