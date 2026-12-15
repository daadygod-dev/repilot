"""Database access, transactions, pooling, and migrations.

Supports SQLite (reference/lightweight tests) and PostgreSQL (production
target) behind one small DB-API adapter. Application SQL stays written with
``?`` placeholders; PostgreSQL translates them to ``%s``.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from queue import Empty, Full, LifoQueue
from typing import Any, Iterator

from .util import isoformat

try:  # pragma: no cover - exercised only when installed
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover
    psycopg = None
    dict_row = None


class DatabaseError(Exception):
    pass


class IntegrityViolationError(DatabaseError):
    pass


class UniqueViolationError(IntegrityViolationError):
    pass


class MigrationError(DatabaseError):
    pass


# ---------------------------------------------------------------------------
# SQL statement splitting (aware of quotes, comments, and $$ bodies)
# ---------------------------------------------------------------------------

def split_sql_statements(text: str, dialect: str = "generic") -> list[str]:
    statements: list[str] = []
    buffer: list[str] = []
    index = 0
    length = len(text)
    in_single = in_double = in_line_comment = in_block_comment = False
    dollar: str | None = None
    while index < length:
        char = text[index]
        nxt = text[index + 1] if index + 1 < length else ""
        if in_line_comment:
            buffer.append(char)
            if char == "\n":
                in_line_comment = False
            index += 1
            continue
        if in_block_comment:
            buffer.append(char)
            if char == "*" and nxt == "/":
                buffer.append(nxt)
                index += 2
                in_block_comment = False
                continue
            index += 1
            continue
        if dollar:
            if text.startswith(dollar, index):
                buffer.append(dollar)
                index += len(dollar)
                dollar = None
                continue
            buffer.append(char)
            index += 1
            continue
        if in_single:
            buffer.append(char)
            if char == "'":
                if nxt == "'":
                    buffer.append(nxt)
                    index += 2
                    continue
                in_single = False
            index += 1
            continue
        if in_double:
            buffer.append(char)
            if char == '"':
                in_double = False
            index += 1
            continue
        if char == "-" and nxt == "-":
            in_line_comment = True
            buffer.append(char)
            index += 1
            continue
        if char == "/" and nxt == "*":
            in_block_comment = True
            buffer.append(char)
            index += 1
            continue
        if char == "'":
            in_single = True
            buffer.append(char)
            index += 1
            continue
        if char == '"':
            in_double = True
            buffer.append(char)
            index += 1
            continue
        if char == "$":
            match = re.match(r"\$[A-Za-z_0-9]*\$", text[index:])
            if match:
                dollar = match.group(0)
                buffer.append(dollar)
                index += len(dollar)
                continue
        if char == ";":
            candidate = "".join(buffer) + ";"
            if dialect == "sqlite" and not sqlite3.complete_statement(candidate):
                buffer.append(char)
                index += 1
                continue
            statement = "".join(buffer).strip()
            if statement:
                statements.append(statement)
            buffer = []
            index += 1
            continue
        buffer.append(char)
        index += 1
    tail = "".join(buffer).strip()
    if tail:
        statements.append(tail)
    return statements


# ---------------------------------------------------------------------------
# Connection adapter and pool
# ---------------------------------------------------------------------------

def _normalize_error(exc: BaseException) -> BaseException:
    if isinstance(exc, sqlite3.IntegrityError):
        message = str(exc)
        if "UNIQUE constraint failed" in message:
            return UniqueViolationError(message)
        return IntegrityViolationError(message)
    if psycopg is not None and isinstance(exc, psycopg.errors.UniqueViolation):
        return UniqueViolationError(str(exc))
    if psycopg is not None and isinstance(exc, psycopg.errors.IntegrityError):
        return IntegrityViolationError(str(exc))
    return exc


class Connection:
    """Minimal DB-API adapter with placeholder translation."""

    def __init__(self, raw: Any, dialect: str) -> None:
        self.raw = raw
        self.dialect = dialect

    def execute(self, sql: str, params: Any = ()):
        if self.dialect == "postgresql":
            sql = sql.replace("?", "%s")
        try:
            return self.raw.execute(sql, params)
        except BaseException as exc:
            normalized = _normalize_error(exc)
            if normalized is not exc:
                raise normalized from exc
            raise


class _ConnectionPool:
    def __init__(self, factory, max_size: int, timeout: float) -> None:
        self._factory = factory
        self._max_size = max_size
        self._timeout = timeout
        self._free: LifoQueue = LifoQueue(maxsize=max_size)
        self._created = 0
        self._lock = threading.Lock()
        self._closed = False

    def acquire(self):
        if self._closed:
            raise DatabaseError("connection pool is closed")
        try:
            return self._free.get_nowait()
        except Empty:
            pass
        with self._lock:
            if self._created < self._max_size:
                self._created += 1
                try:
                    return self._factory()
                except BaseException:
                    self._created -= 1
                    raise
        return self._free.get(timeout=self._timeout)

    def release(self, connection) -> None:
        if self._closed or getattr(connection, "closed", False):
            try:
                connection.close()
            except Exception:  # noqa: BLE001
                pass
            return
        try:
            self._free.put_nowait(connection)
        except Full:
            connection.close()

    def close(self) -> None:
        self._closed = True
        while True:
            try:
                connection = self._free.get_nowait()
            except Empty:
                break
            try:
                connection.close()
            except Exception:  # noqa: BLE001
                pass


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

class Database:
    def __init__(self, target: str | Path, *, pool_size: int = 10, pool_timeout: float = 30.0) -> None:
        text = str(target)
        if text.startswith(("postgresql://", "postgres://")):
            if psycopg is None:
                raise DatabaseError("psycopg is required for PostgreSQL connections")
            self.dialect = "postgresql"
            self.url: str | None = text
            self.path: str | None = None
            self._pool: _ConnectionPool | None = _ConnectionPool(self._new_postgres_connection, pool_size, pool_timeout)
        else:
            self.dialect = "sqlite"
            self.url = None
            self.path = text
            self._pool = None

    # -- connections ------------------------------------------------------
    def _new_postgres_connection(self):
        connection = psycopg.connect(self.url, row_factory=dict_row)
        connection.execute("SET statement_timeout = '30000ms'")
        connection.commit()
        return connection

    def _new_sqlite_connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _acquire_raw(self):
        if self.dialect == "postgresql":
            assert self._pool is not None
            return self._pool.acquire()
        return self._new_sqlite_connection()

    def _release_raw(self, raw) -> None:
        if self.dialect == "postgresql":
            assert self._pool is not None
            self._pool.release(raw)
        else:
            raw.close()

    def connect(self) -> Connection:
        return Connection(self._acquire_raw(), self.dialect)

    @property
    def supports_returning(self) -> bool:
        if self.dialect == "postgresql":
            return True
        return sqlite3.sqlite_version_info >= (3, 35)

    @contextmanager
    def read(self) -> Iterator[Connection]:
        raw = self._acquire_raw()
        adapter = Connection(raw, self.dialect)
        try:
            yield adapter
        finally:
            if self.dialect == "postgresql":
                raw.rollback()
            self._release_raw(raw)

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        raw = self._acquire_raw()
        adapter = Connection(raw, self.dialect)
        try:
            raw.execute("BEGIN IMMEDIATE" if self.dialect == "sqlite" else "BEGIN")
            yield adapter
            raw.commit()
        except BaseException:
            try:
                raw.rollback()
            except Exception:  # noqa: BLE001
                pass
            raise
        finally:
            self._release_raw(raw)

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()

    # -- migrations -------------------------------------------------------
    def _migration_directory(self, migrations_dir: str | Path | None) -> Path:
        base = Path(migrations_dir) if migrations_dir else Path(__file__).resolve().parents[2] / "migrations"
        directory = base / self.dialect
        if not directory.is_dir():
            raise MigrationError(f"no migration directory for {self.dialect} at {directory}")
        return directory

    @staticmethod
    def _ensure_checksum_column(connection: Connection, dialect: str) -> None:
        if dialect == "sqlite":
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(schema_migrations)").fetchall()}
        else:
            columns = {
                row["column_name"]
                for row in connection.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = 'schema_migrations'"
                ).fetchall()
            }
        if "checksum" not in columns:
            connection.execute("ALTER TABLE schema_migrations ADD COLUMN checksum TEXT")

    def migrate(self, migrations_dir: str | Path | None = None) -> int:
        directory = self._migration_directory(migrations_dir)
        applied_count = 0
        with self.transaction() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            self._ensure_checksum_column(connection, self.dialect)
            applied = {
                row["version"]: row["checksum"]
                for row in connection.execute("SELECT version, checksum FROM schema_migrations").fetchall()
            }
            for path in sorted(directory.glob("*.sql")):
                version = path.name
                text = path.read_text(encoding="utf-8")
                checksum = hashlib.sha256(text.encode("utf-8")).hexdigest()
                if version in applied:
                    recorded = applied[version]
                    if recorded and recorded != checksum:
                        raise MigrationError(f"migration {version} changed after it was applied")
                    continue
                for statement in split_sql_statements(text, self.dialect):
                    connection.execute(statement)
                connection.execute(
                    "INSERT INTO schema_migrations(version, applied_at, checksum) VALUES (?, ?, ?)",
                    (version, isoformat(), checksum),
                )
                applied_count += 1
        return applied_count

    def schema_version(self) -> str | None:
        with self.read() as connection:
            try:
                row = connection.execute("SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1").fetchone()
            except Exception:  # noqa: BLE001 - table may not exist yet
                return None
            return row["version"] if row else None

    def applied_versions(self) -> list[str]:
        with self.read() as connection:
            try:
                rows = connection.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
            except Exception:  # noqa: BLE001
                return []
        return [row["version"] for row in rows]
