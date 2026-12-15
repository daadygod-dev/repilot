# Operations and deployment

- Project: app-service
- Date: 2026-12-15
- Reference deployment: single uvicorn process, SQLite, local artifact storage

## 1. Environment configuration

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `PTGEN_SECRET_KEY` | Yes | none | HMAC key for signed download tokens. At least 32 characters |
| `PTGEN_DATABASE` | No | `service.db` | SQLite database path |
| `PTGEN_ARTIFACT_ROOT` | No | `artifacts` | Private artifact storage root |
| `PTGEN_SESSION_TTL_SECONDS` | No | 3600 | Session lifetime |
| `PTGEN_RESERVATION_TTL_SECONDS` | No | 900 | Credit hold lifetime |
| `PTGEN_MAX_REQUEST_BYTES` | No | 1000000 | HTTP body limit (`Content-Length`) |
| `PTGEN_MAX_ARTIFACT_BYTES` | No | 10000000 | Stored artifact limit |
| `PTGEN_LOGIN_RATE_LIMIT` | No | 5 | Login/register attempts per window (IP and email buckets) |
| `PTGEN_LOGIN_RATE_WINDOW` | No | 60 | Login window seconds |
| `PTGEN_API_RATE_LIMIT` | No | 120 | General API limit (per IP, where applied) |
| `PTGEN_API_RATE_WINDOW` | No | 60 | General API window |
| `PTGEN_COOKIE_NAME` | No | `ptgen_session` | Session cookie name |
| `PTGEN_COOKIE_SECURE` | No | `true` | Set `Secure` on the cookie. Keep true behind HTTPS |
| `PTGEN_ENV` | No | `production` | `production`, `development`, or `test` |
| `PTGEN_JOB_LEASE_SECONDS` | No | 300 | Worker lease |
| `PTGEN_JOB_MAX_ATTEMPTS` | No | 3 | Retry limit before failing a job |
| `PTGEN_DOWNLOAD_TOKEN_TTL` | No | 300 | Artifact download token lifetime |

Commercial plan values are **not** environment variables. Plans are installed through `EntitlementService.install_plans()` by the product owner's configuration process. No plan values ship in source.

Generate a secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## 2. Database migrations

- SQL migrations live in `migrations/` and are applied in filename order by `Database.migrate()`, which records them in `schema_migrations`.
- The service runs migrations at startup through `build_services()`.
- Migrations are forward-only and written to be re-runnable (`IF NOT EXISTS`).
- **Before production**, replace the simple runner with a real migration tool (Alembic for SQLAlchemy, Flyway, or Liquibase) and review each migration for lock duration.

### PostgreSQL migration notes

The reference schema is portable SQL, but these items must change:

1. Booleans stored as `INTEGER` (`0/1`) become `BOOLEAN`.
2. Timestamp `TEXT` columns become `TIMESTAMPTZ`; keep UTC.
3. `INTEGER` balances become `BIGINT`.
4. `BEGIN IMMEDIATE` becomes a normal transaction with `SELECT ... FOR UPDATE` on the account row (or a conditional update as already implemented).
5. The ledger query uses `rowid` for tie-breaking; replace with a sequence or `(created_at, entry_id)`.
6. `sqlite3.IntegrityError` maps to `psycopg.errors.UniqueViolation`.
7. Use a connection pool and set per-connection `statement_timeout`.
8. Triggers remain valid but must be recreated in PostgreSQL syntax.
9. Use `pg_dump -Fc` and point-in-time recovery.

## 3. Backup and restore

Database:

```powershell
# SQLite: checkpoint WAL, then back up with the sqlite3 backup API or a file copy while stopped
python -c "import sqlite3; src=sqlite3.connect('service.db'); dst=sqlite3.connect('backup.db'); src.backup(dst); dst.close(); src.close()"
```

Artifacts:

- Snapshot `PTGEN_ARTIFACT_ROOT` with the database backup so metadata and bytes stay consistent.
- Artifact metadata can outlive missing bytes; downloads return `ARTIFACT_NOT_FOUND` and integrity checks catch mismatches.

Restore procedure:

1. Stop the service.
2. Restore the database backup and artifact snapshot to the configured paths.
3. Start the service; migrations apply if the backup is older.
4. Verify `/health/ready`.
5. Verify a sample session, project, balance, and artifact download.
6. Run `JobService.reconcile()` and `CreditService.expire_reservations()`.

Test restores regularly; an untested backup is not a backup.

## 4. Monitoring

Available now:

- `/health/live` and `/health/ready`.
- JSON logs with correlation IDs, stage events, and redacted details.
- Append-only audit table (`/admin/audit`).
- Job and reservation states in the database.

Recommended alerts:

- Readiness failing for more than 1 minute.
- `http.unhandled` events.
- Ledger total not equal to account balance (reconciliation mismatch).
- Reservations reserved longer than their TTL.
- Jobs stuck in `processing`/`validating` past the lease.
- Repeated `ACCOUNT_SUSPENDED`, `CSRF_INVALID`, or `RATE_LIMITED` spikes.
- Disk usage for the database and artifact root.

## 5. Deployment

Reference:

```powershell
cd app-service
python -m pip install -r requirements.txt
$env:PTGEN_SECRET_KEY = "<secret>"
$env:PTGEN_DATABASE = "service.db"
$env:PTGEN_ARTIFACT_ROOT = "artifacts"
python run_service.py
```

Production checklist:

1. Terminate TLS at a reverse proxy; forward only to `127.0.0.1`.
2. Set `PTGEN_COOKIE_SECURE=true`.
3. Use PostgreSQL and a managed secret store.
4. Run API workers and job workers separately.
5. Mount the artifact root with least privilege; the service needs read/write only there and the database.
6. Enforce body-size limits at the proxy as well (chunked bodies bypass `Content-Length` checks).
7. Set OS process memory and file-descriptor limits.
8. Run as a non-root service account.
9. Ship logs to centralized storage with retention.
10. Install plans through the approved configuration process before accepting registrations.

## 6. Rollback

- Keep the previous application version and its virtual environment/container image.
- Back up the database before each deployment.
- Migrations are forward-only: a rollback plan must state whether the old code can read the new schema. If not, restore the backup instead of downgrading in place.
- Artifacts are immutable; do not delete them during a rollback.
- Re-run tests and readiness checks after rollback.

## 7. Secret rotation

`PTGEN_SECRET_KEY` signs artifact download tokens only. Session tokens are random and stored hashed, so they are unaffected.

Procedure:

1. Generate a new secret.
2. Update the secret store.
3. Restart all service instances (no dual-key support yet; outstanding download tokens become invalid).
4. Confirm new downloads work.
5. Audit any abnormal token failures.

Other credentials (database, mail, billing) are not implemented; rotate them through their provider and the secret store.

## 8. Incident response

1. **Detect**: alert, audit anomaly, or report.
2. **Contain**: suspend affected accounts, revoke sessions (`auth.suspend_user`), rotate secrets, isolate the instance.
3. **Preserve**: snapshot logs, audit table, database, and artifacts; do not edit append-only records.
4. **Assess**: affected tenants, data, time window, and whether any export occurred.
5. **Notify**: follow legal/contractual obligations and the product's privacy policy.
6. **Recover**: restore from known-good backup, patch, redeploy, verify.
7. **Learn**: postmortem, regression test, and update the security assessment.

## 9. Runbook quick checks

```powershell
python run_tests.py
python -c "import sys; sys.path.insert(0,'src'); from ptgen_service.config import Settings; print(Settings.from_env())"
```

Do not paste real secrets into shells or documents.
