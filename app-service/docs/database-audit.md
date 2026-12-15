# Database implementation audit

- Date: 2026-12-15
- Scope: `app-service` persistence layer (SQLite reference) and its migration to PostgreSQL 18
- Status: audit completed before code changes

## 1. Inventory of database touchpoints

| File | Responsibility |
|---|---|
| `src/ptgen_service/db.py` | Connections, `BEGIN IMMEDIATE` transactions, migration runner |
| `migrations/001_initial.sql` | Schema, checks, foreign keys, indexes, append-only triggers |
| `auth.py` | Users, sessions, auth tokens, email outbox |
| `tenancy.py` | Owner-scoped projects |
| `entitlements.py` | Plans, plan entitlements, subscriptions, decisions |
| `credits.py` | Accounts, reservations, ledger, resets, refunds, expiry |
| `jobs.py` | Job state machine, leases, recovery, reconciliation |
| `artifacts.py` | Artifact metadata and storage keys |
| `audit.py` | Append-only audit events |
| `ratelimit.py` | Fixed-window counters |
| `api.py` | Orchestration only (no SQL) |
| `tests/` | Real SQLite integration, concurrency, restart, and rollback tests |

All SQL is parameterized. One dynamic fragment builds fixed job column names.

## 2. SQLite-specific constructs

| # | Construct | Where | PostgreSQL implication |
|---|---|---|---|
| 1 | `sqlite3` DB-API and `sqlite3.Row` | `db.py` | Needs a driver (psycopg) and a dict row factory |
| 2 | `isolation_level=None` + `BEGIN IMMEDIATE` | `db.py` | PostgreSQL uses `BEGIN`; write serialization needs row locks/conditional updates |
| 3 | `PRAGMA foreign_keys`, `journal_mode=WAL`, `busy_timeout` | `db.py` | PostgreSQL enforces FKs natively; WAL/busy timeout are SQLite-only |
| 4 | `?` parameter placeholders | Everywhere | psycopg uses `%s`; requires translation or a rewrite |
| 5 | `executescript()` migration runner | `db.py` | psycopg has no equivalent; statements must be executed individually |
| 6 | `rowid` tie-breaker in ledger order | `credits.py` | PostgreSQL has no rowid; use `(created_at, entry_id)` or a sequence |
| 7 | `INTEGER` booleans (`0/1`) with `CHECK IN (0,1)` | `migrations` | Use `BOOLEAN` in PostgreSQL |
| 8 | `TEXT` ISO timestamps | Everywhere | Prefer `TIMESTAMPTZ`; comparisons and ordering change |
| 9 | Trigger bodies using `RAISE(ABORT, ...)` | `migrations` | PostgreSQL needs `RAISE EXCEPTION` in PL/pgSQL |
| 10 | `sqlite3.IntegrityError` catch | `jobs.py` | psycopg raises `UniqueViolation` (SQLSTATE 23505) |
| 11 | Type affinity accepts any value | Schema | PostgreSQL is strict: `INTEGER` is 32-bit, booleans are typed |
| 12 | `ON CONFLICT ... DO UPDATE` | `entitlements.py` | Supported by PostgreSQL, syntax compatible |
| 13 | `CHECK` constraints | Schema | Supported; same semantics |
| 14 | Foreign keys with `ON DELETE CASCADE/SET NULL` | Schema | Supported; needs correct creation order |
| 15 | Case-insensitive ASCII `LIKE` | none used | No impact; email is normalized to lowercase |
| 16 | Second-precision timestamps | `util.isoformat` | Many rows share a timestamp; ordering must not rely on time alone |

## 3. Migration risks

| ID | Risk | Impact | Severity | Planned mitigation |
|---|---|---|---|---|
| PG-R01 | Placeholder mismatch (`?` vs `%s`) | Every query fails | Critical | Connection adapter translates placeholders for PostgreSQL; tests cover both backends |
| PG-R02 | Lost update in `reserve`: read balance, then update | `balance_after` may be stale and ledger wrong under concurrency | Critical | Use `UPDATE ... RETURNING balance` (atomic) or `SELECT ... FOR UPDATE`; concurrency test on PostgreSQL |
| PG-R03 | Lost update in `adjust`/`refund`: read then absolute write | Concurrent adjustments can overwrite each other | Critical | Atomic `UPDATE ... SET balance = balance + ... RETURNING balance` with non-negative guard |
| PG-R04 | `reset` reads holds and balance without locking | Concurrent reserve can race with reset | High | Lock the account row (`FOR UPDATE`) in PostgreSQL; SQLite already serializes writers |
| PG-R05 | `INTEGER` is 32-bit in PostgreSQL | Balance/amount/size/epoch overflow | High | Use `BIGINT` for money-like and size/epoch columns |
| PG-R06 | Boolean columns are integers | Inserts/queries break | High | Dialect-specific DDL (`BOOLEAN` on PostgreSQL) and Python bool parameters |
| PG-R07 | Trigger syntax differs | Append-only ledger/audit protections fail to create | High | Dialect-specific trigger DDL; verify update/delete are rejected on PostgreSQL |
| PG-R08 | Migration runner cannot execute multi-statement trigger DDL | Schema partially applied | High | Use a migration tool that executes each statement separately, or per-dialect statements |
| PG-R09 | No `rowid` tie-breaker | Ledger ordering unstable | Medium | Order by `(created_at, entry_id)` |
| PG-R10 | Timestamp `TEXT` vs `TIMESTAMPTZ` | Lexicographic ordering and comparisons | Medium | Keep ISO-8601 UTC text for portability, or migrate with explicit casts; document the choice |
| PG-R11 | Connection pool/limits | Exhaustion under load | Medium | Pool with bounded size, per-connection timeouts |
| PG-R12 | Existing SQLite data must not be discarded | Data loss | High | Provide an export/import path (e.g., `pgloader` or a scripted copy) and test it; never drop the SQLite file |
| PG-R13 | Test drift between backends | SQLite-only bugs | High | Run the same test suite against both, parameterized by `PTGEN_DATABASE_URL` |
| PG-R14 | PostgreSQL enforces FK/type errors SQLite tolerated | New failures in tests | Medium | Fix data, never weaken constraints |

## 4. Migration-tool options

| Option | Pros | Cons | Decision |
|---|---|---|---|
| Alembic + SQLAlchemy | Industry standard, versioned Python revisions, dialect branching, offline/online modes | Adds `alembic` and `sqlalchemy`; must not turn into an ORM rewrite | Preferred if installable; raw SQL inside revisions |
| Homegrown SQL runner (current) | Zero dependencies, already tested | No standard tooling, no downgrade/branching, manual dialect handling | Keep only as fallback |
| Flyway/Liquibase | Mature | JVM tooling not present | Not suitable here |

The application keeps its raw-SQL repositories. A migration tool manages schema versions only.

## 5. Data-preservation plan

- The existing SQLite file is never deleted or rewritten by the migration.
- Schema migrations are forward-only and recorded in a version ledger.
- Moving data from SQLite to PostgreSQL uses an explicit copy step with row counts and checksums per table (users, projects, plans, subscriptions, accounts, reservations, ledger, jobs, artifacts, audit). Balances are re-derived from the ledger and compared.
- A backup is taken before any copy.
- If no existing production data exists (current state: test databases only), the copy drill still runs against a seeded SQLite database.

## 6. Test strategy

1. SQLite: the existing 144-test suite must keep passing.
2. PostgreSQL: the same tests parameterized by `PTGEN_DATABASE_URL`, with no mocks.
3. Concurrency on PostgreSQL: parallel reservations, releases, resets, and job claims using separate connections.
4. Migration: empty install, upgrade, forced failure, and recovery.
5. Backup/restore: `pg_dump`/`pg_restore` drill with row-count and balance verification.
6. Cross-backend parity: identical ledger totals and job states for the same scenario.

## 7. Acceptance criteria

- All existing SQLite tests pass.
- All PostgreSQL integration tests pass against a real server.
- Concurrent reservations cannot overspend on PostgreSQL.
- Exactly one reset grant and one refund per reservation.
- Append-only triggers reject update/delete on PostgreSQL.
- Backup/restore reproduces balances, jobs, and artifact metadata.
- No constraint is weakened to make a backend pass.
- Remaining differences and risks are documented.

## 8. Open questions

- Whether Alembic can be installed in this environment (driver install pending).
- Whether the PostgreSQL server accepts a project-local trust-authenticated cluster (port 55432) for tests.
- Final production connection/pool sizing (needs load data).
