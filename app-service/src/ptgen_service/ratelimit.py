"""Database-backed fixed-window rate limiting (shared across workers)."""
from __future__ import annotations

import time

from .db import Database


class RateLimiter:
    def __init__(self, database: Database) -> None:
        self.db = database

    def hit(self, key: str, limit: int, window_seconds: int, now: int | None = None) -> int | None:
        """Count one hit. Return retry-after seconds when over the limit, else None."""
        if limit <= 0:
            return None
        current = int(now if now is not None else time.time())
        window_start = current - (current % window_seconds)
        with self.db.transaction() as connection:
            row = connection.execute(
                "INSERT INTO rate_limits(bucket_key, window_start, count) VALUES (?, ?, 1) "
                "ON CONFLICT(bucket_key, window_start) DO UPDATE SET count = rate_limits.count + 1 "
                "RETURNING count",
                (key, window_start),
            ).fetchone()
            count = row["count"]
        if count > limit:
            return window_seconds - (current % window_seconds)
        return None

    def cleanup(self, older_than_epoch: int) -> int:
        with self.db.transaction() as connection:
            cursor = connection.execute("DELETE FROM rate_limits WHERE window_start < ?", (older_than_epoch,))
            return cursor.rowcount
