"""Authentication, sessions, email verification, password recovery, suspension."""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from .audit import AuditService
from .config import Settings
from .db import Database
from .errors import AuthenticationError, AuthorizationError, ConflictError, NotFoundError, ValidationError
from .security import hash_password, new_token, token_hash, validate_password, verify_password
from .util import iso_after, isoformat, new_id, parse_iso, utc_now

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EMAIL_MAX = 254
TOKEN_MAX = 512
VERIFY_TTL_SECONDS = 86400
RESET_TTL_SECONDS = 3600
_DUMMY_HASH: str | None = None


def normalize_email(email: str) -> str:
    if not isinstance(email, str):
        raise ValidationError("EMAIL_INVALID", "Email must be text")
    value = email.strip().lower()
    if len(value) > EMAIL_MAX or not EMAIL_RE.match(value):
        raise ValidationError("EMAIL_INVALID", "Email address is not valid")
    return value


def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("dummy-password-for-timing")
    return _DUMMY_HASH


@dataclass(frozen=True)
class User:
    id: str
    email: str
    role: str
    status: str
    email_verified: bool


@dataclass(frozen=True)
class SessionInfo:
    token: str
    csrf_token: str
    expires_at: str
    user: User

    def public(self) -> dict:
        return {
            "user": {"id": self.user.id, "email": self.user.email, "role": self.user.role, "email_verified": self.user.email_verified},
            "csrf_token": self.csrf_token,
            "expires_at": self.expires_at,
        }


def user_from_row(row: sqlite3.Row) -> User:
    return User(
        id=row["user_id"] if "user_id" in row.keys() else row["id"],
        email=row["email"],
        role=row["role"],
        status=row["status"],
        email_verified=bool(row["email_verified"]),
    )


def require_admin(user: User) -> None:
    if user.role != "admin":
        raise AuthorizationError("ADMIN_REQUIRED", "Administrator privileges are required")


def require_verified(user: User) -> None:
    if not user.email_verified:
        raise AuthorizationError("EMAIL_VERIFICATION_REQUIRED", "Email verification is required")


class AuthService:
    def __init__(self, database: Database, settings: Settings, audit: AuditService | None = None) -> None:
        self.db = database
        self.settings = settings
        self.audit = audit

    # -- registration ----------------------------------------------------
    def register(self, email: str, password: str) -> User:
        normalized = normalize_email(email)
        validate_password(password)
        password_hash = hash_password(password)
        user_id = new_id("usr")
        now = isoformat()
        with self.db.transaction() as connection:
            existing = connection.execute("SELECT id FROM users WHERE email = ?", (normalized,)).fetchone()
            if existing:
                raise ConflictError("EMAIL_ALREADY_REGISTERED", "An account with this email already exists")
            connection.execute(
                "INSERT INTO users(id, email, password_hash, role, status, email_verified, created_at, updated_at) "
                "VALUES (?, ?, ?, 'user', 'active', 0, ?, ?)",
                (user_id, normalized, password_hash, now, now),
            )
            self._issue_auth_token(connection, user_id, normalized, "verify_email", VERIFY_TTL_SECONDS)
        if self.audit:
            self.audit.record("auth.register", "user", user_id, actor_user_id=user_id)
        return User(user_id, normalized, "user", "active", False)

    # -- login / sessions ------------------------------------------------
    def login(self, email: str, password: str) -> SessionInfo:
        try:
            normalized = normalize_email(email)
        except ValidationError:
            normalized = ""
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM users WHERE email = ?", (normalized,)).fetchone()
        if row is None:
            verify_password(password, _dummy_hash())
            raise AuthenticationError("INVALID_CREDENTIALS", "Invalid email or password")
        if not verify_password(password, row["password_hash"]):
            raise AuthenticationError("INVALID_CREDENTIALS", "Invalid email or password")
        if row["status"] == "suspended":
            raise AuthorizationError("ACCOUNT_SUSPENDED", "This account is suspended")
        token = new_token()
        csrf = new_token()
        expires_at = iso_after(self.settings.session_ttl_seconds)
        now = isoformat()
        with self.db.transaction() as connection:
            connection.execute(
                "INSERT INTO sessions(id, user_id, token_hash, csrf_token, created_at, expires_at, last_seen_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (new_id("ses"), row["id"], token_hash(token), csrf, now, expires_at, now),
            )
        user = User(row["id"], row["email"], row["role"], row["status"], bool(row["email_verified"]))
        if self.audit:
            self.audit.record("auth.login", "user", user.id, actor_user_id=user.id)
        return SessionInfo(token, csrf, expires_at, user)

    def authenticate(self, token: str | None) -> SessionInfo:
        if not token or len(token) > TOKEN_MAX:
            raise AuthenticationError("SESSION_INVALID", "Invalid or missing session")
        hashed = token_hash(token)
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT s.id AS session_id, s.csrf_token, s.expires_at, s.revoked_at, "
                "u.id AS user_id, u.email, u.role, u.status, u.email_verified "
                "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
                (hashed,),
            ).fetchone()
            if row is None or row["revoked_at"] is not None:
                raise AuthenticationError("SESSION_INVALID", "Invalid or missing session")
            if parse_iso(row["expires_at"]) <= utc_now():
                connection.execute("UPDATE sessions SET revoked_at = ? WHERE id = ?", (isoformat(), row["session_id"]))
                raise AuthenticationError("SESSION_EXPIRED", "Session expired")
            if row["status"] == "suspended":
                raise AuthorizationError("ACCOUNT_SUSPENDED", "This account is suspended")
            connection.execute("UPDATE sessions SET last_seen_at = ? WHERE id = ?", (isoformat(), row["session_id"]))
        return SessionInfo(token, row["csrf_token"], row["expires_at"], user_from_row(row))

    def logout(self, token: str | None) -> None:
        if not token:
            return
        with self.db.transaction() as connection:
            connection.execute("UPDATE sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL", (isoformat(), token_hash(token)))
        if self.audit:
            self.audit.record("auth.logout", "session", None)

    # -- email verification / password reset -----------------------------
    def verify_email(self, token: str) -> User:
        hashed = token_hash(token)
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM auth_tokens WHERE token_hash = ? AND purpose = 'verify_email' AND used_at IS NULL",
                (hashed,),
            ).fetchone()
            if row is None or parse_iso(row["expires_at"]) <= utc_now():
                raise ValidationError("TOKEN_INVALID", "Verification token is invalid or expired")
            connection.execute("UPDATE auth_tokens SET used_at = ? WHERE id = ?", (isoformat(), row["id"]))
            connection.execute("UPDATE users SET email_verified = 1, updated_at = ? WHERE id = ?", (isoformat(), row["user_id"]))
            user_row = connection.execute("SELECT * FROM users WHERE id = ?", (row["user_id"],)).fetchone()
        if self.audit:
            self.audit.record("auth.email_verified", "user", row["user_id"], actor_user_id=row["user_id"])
        return User(user_row["id"], user_row["email"], user_row["role"], user_row["status"], True)

    def request_password_reset(self, email: str) -> None:
        """Always succeeds from the caller's perspective (no account enumeration)."""
        try:
            normalized = normalize_email(email)
        except ValidationError:
            return
        with self.db.transaction() as connection:
            row = connection.execute("SELECT id, email FROM users WHERE email = ? AND status = 'active'", (normalized,)).fetchone()
            if row is None:
                return
            self._issue_auth_token(connection, row["id"], row["email"], "reset_password", RESET_TTL_SECONDS)
        if self.audit:
            self.audit.record("auth.password_reset_requested", "user", row["id"], actor_user_id=row["id"])

    def reset_password(self, token: str, new_password: str) -> User:
        validate_password(new_password)
        password_hash = hash_password(new_password)
        hashed = token_hash(token)
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM auth_tokens WHERE token_hash = ? AND purpose = 'reset_password' AND used_at IS NULL",
                (hashed,),
            ).fetchone()
            if row is None or parse_iso(row["expires_at"]) <= utc_now():
                raise ValidationError("TOKEN_INVALID", "Reset token is invalid or expired")
            connection.execute("UPDATE auth_tokens SET used_at = ? WHERE id = ?", (isoformat(), row["id"]))
            connection.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?", (password_hash, isoformat(), row["user_id"]))
            connection.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (isoformat(), row["user_id"]))
            user_row = connection.execute("SELECT * FROM users WHERE id = ?", (row["user_id"],)).fetchone()
        if self.audit:
            self.audit.record("auth.password_reset", "user", row["user_id"], actor_user_id=row["user_id"])
        return User(user_row["id"], user_row["email"], user_row["role"], user_row["status"], bool(user_row["email_verified"]))

    # -- administration ---------------------------------------------------
    def suspend_user(self, admin: User, target_id: str) -> User:
        require_admin(admin)
        if target_id == admin.id:
            raise ConflictError("CANNOT_SUSPEND_SELF", "Administrators cannot suspend themselves")
        with self.db.transaction() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
            if row is None:
                raise NotFoundError("USER_NOT_FOUND", "User not found")
            connection.execute("UPDATE users SET status = 'suspended', updated_at = ? WHERE id = ?", (isoformat(), target_id))
            connection.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (isoformat(), target_id))
        if self.audit:
            self.audit.record("admin.user_suspended", "user", target_id, actor_user_id=admin.id)
        return User(row["id"], row["email"], row["role"], "suspended", bool(row["email_verified"]))

    def reactivate_user(self, admin: User, target_id: str) -> User:
        require_admin(admin)
        with self.db.transaction() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
            if row is None:
                raise NotFoundError("USER_NOT_FOUND", "User not found")
            connection.execute("UPDATE users SET status = 'active', updated_at = ? WHERE id = ?", (isoformat(), target_id))
        if self.audit:
            self.audit.record("admin.user_reactivated", "user", target_id, actor_user_id=admin.id)
        return User(row["id"], row["email"], row["role"], "active", bool(row["email_verified"]))

    def get_user(self, user_id: str) -> User | None:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            return None
        return User(row["id"], row["email"], row["role"], row["status"], bool(row["email_verified"]))

    # -- helpers ----------------------------------------------------------
    def _issue_auth_token(self, connection: sqlite3.Connection, user_id: str, email: str, purpose: str, ttl_seconds: int) -> str:
        raw = new_token()
        now = isoformat()
        connection.execute(
            "INSERT INTO auth_tokens(id, user_id, purpose, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (new_id("tok"), user_id, purpose, token_hash(raw), now, iso_after(ttl_seconds)),
        )
        subject = "Verify your email" if purpose == "verify_email" else "Reset your password"
        connection.execute(
            "INSERT INTO email_outbox(id, to_email, subject, body, purpose, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (new_id("mail"), email, subject, f"Use this token: {raw}", purpose, now),
        )
        return raw
