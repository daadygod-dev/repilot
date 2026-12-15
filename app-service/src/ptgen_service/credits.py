"""Transactional credit ledger with reservations, idempotency, resets, refunds.

Concurrency design:
- The account row is locked (``FOR UPDATE`` on PostgreSQL) before any
  read-modify-write, so reserve/reset/adjust/refund serialize per account.
- Balance changes use atomic ``UPDATE ... RETURNING`` where available.
- Reservation state changes are guarded by ``WHERE status = ...``.
- Ledger entries are unique by idempotency key and append-only.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import datetime, timezone

from .audit import AuditService
from .db import Connection, Database
from .errors import ConflictError, InsufficientCreditsError, NotFoundError, ValidationError
from .util import iso_after, isoformat, new_id, utc_now


def _datetime(value: datetime | None) -> datetime:
    if value is None:
        return utc_now()
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _anniversary_start(now: datetime, signup: datetime) -> datetime:
    year, month = now.year, now.month
    for _ in range(2):
        day = min(signup.day, calendar.monthrange(year, month)[1])
        candidate = datetime(year, month, day, tzinfo=timezone.utc)
        if candidate <= now:
            return candidate
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return datetime(year, month, 1, tzinfo=timezone.utc)


def period_id(policy: str, now: datetime | None = None, signup_at: datetime | None = None) -> str:
    moment = _datetime(now)
    if policy == "calendar_month":
        return moment.strftime("%Y-%m")
    if policy == "signup_anniversary":
        start = _anniversary_start(moment, _datetime(signup_at))
        return f"ANNIV-{start.date().isoformat()}"
    raise ValidationError("RESET_POLICY_INVALID", f"Unknown reset policy {policy!r}")


def next_reset_at(policy: str, now: datetime | None = None, signup_at: datetime | None = None) -> str:
    moment = _datetime(now)
    if policy == "calendar_month":
        year, month = (moment.year + 1, 1) if moment.month == 12 else (moment.year, moment.month + 1)
        return isoformat(datetime(year, month, 1, tzinfo=timezone.utc))
    if policy == "signup_anniversary":
        start = _anniversary_start(moment, _datetime(signup_at))
        year, month = (start.year + 1, 1) if start.month == 12 else (start.year, start.month + 1)
        day = min(_datetime(signup_at).day, calendar.monthrange(year, month)[1])
        return isoformat(datetime(year, month, day, tzinfo=timezone.utc))
    raise ValidationError("RESET_POLICY_INVALID", f"Unknown reset policy {policy!r}")


@dataclass(frozen=True)
class Reservation:
    id: str
    user_id: str
    job_id: str | None
    amount: int
    status: str
    idempotency_key: str
    created_at: str
    expires_at: str
    finalized_at: str | None


@dataclass(frozen=True)
class LedgerEntry:
    entry_id: str
    user_id: str
    reservation_id: str | None
    job_id: str | None
    type: str
    amount: int
    balance_after: int
    idempotency_key: str
    period_id: str | None
    created_at: str


@dataclass(frozen=True)
class Balance:
    user_id: str
    balance: int
    period_id: str
    active_holds: int

    @property
    def available(self) -> int:
        return self.balance


def _reservation(row) -> Reservation:
    return Reservation(row["id"], row["user_id"], row["job_id"], row["amount"], row["status"], row["idempotency_key"], row["created_at"], row["expires_at"], row["finalized_at"])


def _ledger(row) -> LedgerEntry:
    return LedgerEntry(row["entry_id"], row["user_id"], row["reservation_id"], row["job_id"], row["type"], row["amount"], row["balance_after"], row["idempotency_key"], row["period_id"], row["created_at"])


class CreditService:
    def __init__(self, database: Database, audit: AuditService | None = None) -> None:
        self.db = database
        self.audit = audit

    # -- accounts --------------------------------------------------------
    def current_period(self, policy: str, now: datetime | None = None, signup_at: datetime | None = None) -> str:
        return period_id(policy, now, signup_at)

    def _lock_account(self, connection: Connection, user_id: str):
        sql = "SELECT * FROM credit_accounts WHERE user_id = ?"
        if self.db.dialect == "postgresql":
            sql += " FOR UPDATE"
        row = connection.execute(sql, (user_id,)).fetchone()
        if row is None:
            raise NotFoundError("CREDIT_ACCOUNT_NOT_FOUND", "No credit account for this user")
        return row

    def _lock_reservation(self, connection: Connection, reservation_id: str, user_id: str | None):
        sql = "SELECT * FROM credit_reservations WHERE id = ?"
        params: tuple = (reservation_id,)
        if user_id:
            sql += " AND user_id = ?"
            params = (reservation_id, user_id)
        if self.db.dialect == "postgresql":
            sql += " FOR UPDATE"
        return connection.execute(sql, params).fetchone()

    def _apply_balance_delta(self, connection: Connection, user_id: str, delta: int) -> int:
        now = isoformat()
        sql = "UPDATE credit_accounts SET balance = balance + ?, updated_at = ? WHERE user_id = ? AND balance + ? >= 0"
        params: tuple = (delta, now, user_id, delta)
        if self.db.supports_returning:
            sql += " RETURNING balance"
        cursor = connection.execute(sql, params)
        if self.db.supports_returning:
            row = cursor.fetchone()
            if row is None:
                raise ConflictError("CREDIT_BALANCE_UPDATE_FAILED", "Balance update failed")
            return row["balance"]
        if cursor.rowcount != 1:
            raise ConflictError("CREDIT_BALANCE_UPDATE_FAILED", "Balance update failed")
        return connection.execute("SELECT balance FROM credit_accounts WHERE user_id = ?", (user_id,)).fetchone()["balance"]

    def ensure_account(self, user_id: str, period: str) -> None:
        with self.db.transaction() as connection:
            connection.execute(
                "INSERT INTO credit_accounts(user_id, balance, period_id, updated_at) VALUES (?, 0, ?, ?) "
                "ON CONFLICT(user_id) DO NOTHING",
                (user_id, period, isoformat()),
            )

    def balance(self, user_id: str) -> Balance:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM credit_accounts WHERE user_id = ?", (user_id,)).fetchone()
            if row is None:
                raise NotFoundError("CREDIT_ACCOUNT_NOT_FOUND", "No credit account for this user")
            holds = connection.execute(
                "SELECT COALESCE(SUM(amount), 0) AS total FROM credit_reservations WHERE user_id = ? AND status = 'reserved'",
                (user_id,),
            ).fetchone()["total"]
        return Balance(user_id, row["balance"], row["period_id"], holds)

    # -- reservations ----------------------------------------------------
    def reserve(self, user_id: str, amount: int, idempotency_key: str, request_hash: str, job_id: str | None = None, ttl_seconds: int = 900) -> Reservation:
        if not isinstance(amount, int) or amount < 0:
            raise ValidationError("RESERVATION_AMOUNT_INVALID", "Reservation amount must be a non-negative integer")
        if not idempotency_key:
            raise ValidationError("IDEMPOTENCY_KEY_REQUIRED", "An idempotency key is required")
        with self.db.transaction() as connection:
            account = self._lock_account(connection, user_id)
            existing = connection.execute(
                "SELECT * FROM credit_reservations WHERE user_id = ? AND idempotency_key = ?",
                (user_id, idempotency_key),
            ).fetchone()
            if existing is not None:
                if existing["request_hash"] != request_hash:
                    raise ConflictError("IDEMPOTENCY_KEY_REUSE", "The idempotency key was used with a different request")
                return _reservation(existing)
            if account["balance"] < amount:
                raise InsufficientCreditsError(account["balance"], amount, account["period_id"])
            reservation_id = new_id("res")
            now = isoformat()
            expires_at = iso_after(ttl_seconds)
            connection.execute(
                "INSERT INTO credit_reservations(id, user_id, job_id, amount, status, idempotency_key, request_hash, created_at, expires_at) "
                "VALUES (?, ?, ?, ?, 'reserved', ?, ?, ?, ?)",
                (reservation_id, user_id, job_id, amount, idempotency_key, request_hash, now, expires_at),
            )
            balance_after = self._apply_balance_delta(connection, user_id, -amount)
            connection.execute(
                "INSERT INTO credit_ledger(entry_id, user_id, reservation_id, job_id, type, amount, balance_after, idempotency_key, period_id, created_at) "
                "VALUES (?, ?, ?, ?, 'reserve', ?, ?, ?, ?, ?)",
                (new_id("led"), user_id, reservation_id, job_id, -amount, balance_after, f"reserve:{user_id}:{idempotency_key}", account["period_id"], now),
            )
            if self.audit:
                self.audit.record("credit.reserved", "reservation", reservation_id, actor_user_id=user_id, metadata={"amount": amount}, connection=connection)
            row = connection.execute("SELECT * FROM credit_reservations WHERE id = ?", (reservation_id,)).fetchone()
        return _reservation(row)

    def commit(self, reservation_id: str, user_id: str | None = None) -> Reservation:
        with self.db.transaction() as connection:
            row = self._lock_reservation(connection, reservation_id, user_id)
            if row is None:
                raise NotFoundError("RESERVATION_NOT_FOUND", "Reservation not found")
            if row["status"] == "consumed":
                return _reservation(row)
            if row["status"] != "reserved":
                raise ConflictError("RESERVATION_NOT_ACTIVE", f"Reservation is {row['status']}")
            now = isoformat()
            cursor = connection.execute(
                "UPDATE credit_reservations SET status = 'consumed', finalized_at = ? WHERE id = ? AND status = 'reserved'",
                (now, reservation_id),
            )
            if cursor.rowcount == 1:
                account = connection.execute("SELECT balance, period_id FROM credit_accounts WHERE user_id = ?", (row["user_id"],)).fetchone()
                connection.execute(
                    "INSERT INTO credit_ledger(entry_id, user_id, reservation_id, job_id, type, amount, balance_after, idempotency_key, period_id, created_at) "
                    "VALUES (?, ?, ?, ?, 'consume', 0, ?, ?, ?, ?)",
                    (new_id("led"), row["user_id"], reservation_id, row["job_id"], account["balance"], f"consume:{reservation_id}", account["period_id"], now),
                )
                if self.audit:
                    self.audit.record("credit.consumed", "reservation", reservation_id, actor_user_id=row["user_id"], metadata={"amount": row["amount"]}, connection=connection)
            updated = connection.execute("SELECT * FROM credit_reservations WHERE id = ?", (reservation_id,)).fetchone()
        return _reservation(updated)

    def release(self, reservation_id: str, reason: str = "released", user_id: str | None = None) -> Reservation:
        with self.db.transaction() as connection:
            row = self._lock_reservation(connection, reservation_id, user_id)
            if row is None:
                raise NotFoundError("RESERVATION_NOT_FOUND", "Reservation not found")
            if row["status"] in ("released", "expired"):
                return _reservation(row)
            if row["status"] == "consumed":
                raise ConflictError("RESERVATION_ALREADY_CONSUMED", "Consumed reservations cannot be released")
            now = isoformat()
            cursor = connection.execute(
                "UPDATE credit_reservations SET status = 'released', finalized_at = ? WHERE id = ? AND status = 'reserved'",
                (now, reservation_id),
            )
            if cursor.rowcount == 1:
                balance_after = self._apply_balance_delta(connection, row["user_id"], row["amount"])
                period = connection.execute("SELECT period_id FROM credit_accounts WHERE user_id = ?", (row["user_id"],)).fetchone()["period_id"]
                connection.execute(
                    "INSERT INTO credit_ledger(entry_id, user_id, reservation_id, job_id, type, amount, balance_after, idempotency_key, period_id, note, created_at) "
                    "VALUES (?, ?, ?, ?, 'refund', ?, ?, ?, ?, ?, ?)",
                    (new_id("led"), row["user_id"], reservation_id, row["job_id"], row["amount"], balance_after, f"refund:{reservation_id}", period, reason, now),
                )
                if self.audit:
                    self.audit.record("credit.released", "reservation", reservation_id, actor_user_id=row["user_id"], metadata={"amount": row["amount"], "reason": reason}, connection=connection)
            updated = connection.execute("SELECT * FROM credit_reservations WHERE id = ?", (reservation_id,)).fetchone()
        return _reservation(updated)

    def expire_reservations(self, now: datetime | None = None) -> list[str]:
        moment = _datetime(now)
        expired: list[str] = []
        with self.db.transaction() as connection:
            sql = "SELECT * FROM credit_reservations WHERE status = 'reserved' AND expires_at < ?"
            if self.db.dialect == "postgresql":
                sql += " FOR UPDATE SKIP LOCKED"
            rows = connection.execute(sql, (isoformat(moment),)).fetchall()
            for row in rows:
                cursor = connection.execute(
                    "UPDATE credit_reservations SET status = 'expired', finalized_at = ? WHERE id = ? AND status = 'reserved'",
                    (isoformat(moment), row["id"]),
                )
                if cursor.rowcount != 1:
                    continue
                balance_after = self._apply_balance_delta(connection, row["user_id"], row["amount"])
                period = connection.execute("SELECT period_id FROM credit_accounts WHERE user_id = ?", (row["user_id"],)).fetchone()["period_id"]
                connection.execute(
                    "INSERT INTO credit_ledger(entry_id, user_id, reservation_id, job_id, type, amount, balance_after, idempotency_key, period_id, note, created_at) "
                    "VALUES (?, ?, ?, ?, 'expire', ?, ?, ?, ?, 'reservation expired', ?)",
                    (new_id("led"), row["user_id"], row["id"], row["job_id"], row["amount"], balance_after, f"expire:{row['id']}", period, isoformat(moment)),
                )
                expired.append(row["id"])
        return expired

    # -- allowance and adjustments ---------------------------------------
    def reset(self, user_id: str, allowance: int, period: str) -> LedgerEntry:
        """Idempotent monthly grant. Active holds are preserved.

        Target balance = allowance - active holds. The ledger amount is the
        delta from the current balance, so sum(amount) == balance holds.
        """
        if not isinstance(allowance, int) or allowance < 0:
            raise ValidationError("ALLOWANCE_INVALID", "Allowance must be a non-negative integer")
        key = f"reset:{user_id}:{period}"
        with self.db.transaction() as connection:
            account = self._lock_account(connection, user_id)
            existing = connection.execute("SELECT * FROM credit_ledger WHERE idempotency_key = ?", (key,)).fetchone()
            if existing:
                return _ledger(existing)
            holds = connection.execute(
                "SELECT COALESCE(SUM(amount), 0) AS total FROM credit_reservations WHERE user_id = ? AND status = 'reserved'",
                (user_id,),
            ).fetchone()["total"]
            target = allowance - holds
            if target < 0:
                raise ConflictError("RESET_HOLD_EXCEEDS_ALLOWANCE", "Active reservations exceed the new allowance")
            delta = target - account["balance"]
            now = isoformat()
            connection.execute("UPDATE credit_accounts SET balance = ?, period_id = ?, updated_at = ? WHERE user_id = ?", (target, period, now, user_id))
            entry_id = new_id("led")
            connection.execute(
                "INSERT INTO credit_ledger(entry_id, user_id, type, amount, balance_after, idempotency_key, period_id, note, created_at) "
                "VALUES (?, ?, 'reset', ?, ?, ?, ?, ?, ?)",
                (entry_id, user_id, delta, target, key, period, f"period {period}", now),
            )
            if self.audit:
                self.audit.record("credit.reset", "user", user_id, actor_user_id=user_id, metadata={"period": period, "allowance": allowance}, connection=connection)
            row = connection.execute("SELECT * FROM credit_ledger WHERE entry_id = ?", (entry_id,)).fetchone()
        return _ledger(row)

    def adjust(self, user_id: str, amount: int, idempotency_key: str, reason: str, actor: str | None = None) -> LedgerEntry:
        if not isinstance(amount, int) or amount == 0:
            raise ValidationError("ADJUSTMENT_INVALID", "Adjustment must be a non-zero integer")
        key = f"adj:{user_id}:{idempotency_key}"
        with self.db.transaction() as connection:
            account = self._lock_account(connection, user_id)
            existing = connection.execute("SELECT * FROM credit_ledger WHERE idempotency_key = ?", (key,)).fetchone()
            if existing:
                return _ledger(existing)
            if account["balance"] + amount < 0:
                raise ValidationError("ADJUSTMENT_INVALID", "Adjustment would make the balance negative")
            balance_after = self._apply_balance_delta(connection, user_id, amount)
            now = isoformat()
            period = connection.execute("SELECT period_id FROM credit_accounts WHERE user_id = ?", (user_id,)).fetchone()["period_id"]
            entry_id = new_id("led")
            connection.execute(
                "INSERT INTO credit_ledger(entry_id, user_id, type, amount, balance_after, idempotency_key, period_id, actor, note, created_at) "
                "VALUES (?, ?, 'adjustment', ?, ?, ?, ?, ?, ?, ?)",
                (entry_id, user_id, amount, balance_after, key, period, actor, reason, now),
            )
            if self.audit:
                self.audit.record("credit.adjusted", "user", user_id, actor_user_id=actor, metadata={"amount": amount, "reason": reason}, connection=connection)
            row = connection.execute("SELECT * FROM credit_ledger WHERE entry_id = ?", (entry_id,)).fetchone()
        return _ledger(row)

    def refund(self, user_id: str, amount: int, idempotency_key: str, reason: str, actor: str | None = None) -> LedgerEntry:
        if not isinstance(amount, int) or amount <= 0:
            raise ValidationError("REFUND_INVALID", "Refund must be a positive integer")
        key = f"manual-refund:{user_id}:{idempotency_key}"
        with self.db.transaction() as connection:
            self._lock_account(connection, user_id)
            existing = connection.execute("SELECT * FROM credit_ledger WHERE idempotency_key = ?", (key,)).fetchone()
            if existing:
                return _ledger(existing)
            balance_after = self._apply_balance_delta(connection, user_id, amount)
            now = isoformat()
            period = connection.execute("SELECT period_id FROM credit_accounts WHERE user_id = ?", (user_id,)).fetchone()["period_id"]
            entry_id = new_id("led")
            connection.execute(
                "INSERT INTO credit_ledger(entry_id, user_id, type, amount, balance_after, idempotency_key, period_id, actor, note, created_at) "
                "VALUES (?, ?, 'refund', ?, ?, ?, ?, ?, ?, ?)",
                (entry_id, user_id, amount, balance_after, key, period, actor, reason, now),
            )
            row = connection.execute("SELECT * FROM credit_ledger WHERE entry_id = ?", (entry_id,)).fetchone()
        return _ledger(row)

    # -- inspection ------------------------------------------------------
    def ledger(self, user_id: str, limit: int = 100) -> list[LedgerEntry]:
        with self.db.read() as connection:
            rows = connection.execute(
                "SELECT * FROM credit_ledger WHERE user_id = ? ORDER BY created_at DESC, entry_id DESC LIMIT ?",
                (user_id, min(max(limit, 1), 1000)),
            ).fetchall()
        return [_ledger(row) for row in rows]

    def ledger_total(self, user_id: str) -> int:
        with self.db.read() as connection:
            return connection.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM credit_ledger WHERE user_id = ?", (user_id,)).fetchone()["total"]

    def reservation(self, reservation_id: str, user_id: str | None = None) -> Reservation:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT * FROM credit_reservations WHERE id = ?" + (" AND user_id = ?" if user_id else ""),
                (reservation_id, user_id) if user_id else (reservation_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("RESERVATION_NOT_FOUND", "Reservation not found")
        return _reservation(row)
