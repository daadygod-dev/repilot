# Developer guide - app-service

## Setup

```powershell
cd app-service
python -m pip install -r requirements.txt
```

Tested with Python 3.15.0, FastAPI 0.143.1, Starlette 1.8.0, Pydantic 2.14.1, uvicorn 0.54.0, httpx 0.28.1.

## Run tests

```powershell
python run_tests.py
```

The harness creates a temporary SQLite database per test, installs synthetic test plans, and builds the FastAPI app with `TestClient`. No network, mail, or Packet Tracer is required.

## Layout

| Path | Contents |
|---|---|
| `src/ptgen_service/config.py` | `Settings` from environment |
| `src/ptgen_service/db.py` | Connections, transactions, migrations |
| `src/ptgen_service/errors.py` | Stable error codes and HTTP statuses |
| `src/ptgen_service/security.py` | Passwords, tokens, signing, redaction, filenames, path containment |
| `src/ptgen_service/auth.py` | Identity and sessions |
| `src/ptgen_service/tenancy.py` | Owner-scoped projects |
| `src/ptgen_service/entitlements.py` | Plans and decisions |
| `src/ptgen_service/credits.py` | Ledger and reservations |
| `src/ptgen_service/jobs.py` | Job state machine and worker |
| `src/ptgen_service/artifacts.py` | Private artifact storage |
| `src/ptgen_service/audit.py` | Append-only audit |
| `src/ptgen_service/observability.py` | JSON logs and health |
| `src/ptgen_service/ratelimit.py` | DB-backed rate limiting |
| `src/ptgen_service/api.py` | FastAPI routes and dependencies |
| `src/ptgen_service/services.py` | Service container |
| `src/ptgen_service/corebridge.py` | Path bridge to `../app-core` |
| `migrations/` | Forward-only SQL |

## Add an endpoint

1. Add a Pydantic request model with length bounds.
2. Add the route in `api.py`.
3. Use `Depends(get_user)` for authentication.
4. Add `dependencies=[Depends(csrf_guard)]` for POST/PUT/PATCH/DELETE.
5. Enforce ownership in the service query (`WHERE user_id = ?`), returning 404 for another tenant.
6. Add an audit event for security- or money-relevant actions.
7. Add an API test, including an unauthenticated and cross-tenant case.

## Add a migration

1. Create `migrations/002_<description>.sql` with idempotent DDL.
2. Keep it portable: TEXT timestamps, INTEGER booleans, explicit indexes.
3. Run the tests (each harness migrates from scratch).
4. Document the PostgreSQL translation in `operations.md` if needed.

## Add a credit operation

1. Open one `Database.transaction()` (`BEGIN IMMEDIATE` on SQLite).
2. Require the account row and use a conditional update (`WHERE balance >= ?`).
3. Insert exactly one ledger entry with a unique idempotency key.
4. Write the audit event in the same transaction.
5. Add: success, insufficient funds, duplicate key, concurrent callers, and rollback tests.

Never update or delete `credit_ledger` rows; triggers reject it. Corrections are new adjustment entries.

## Test conventions

- `unittest`, no mocks for the database: every integration test uses a real temporary SQLite database.
- Use `tests.support.ServiceHarness` for a DB, services, app, and client.
- Use a fresh `TestClient(self.h.app)` per simulated user to keep cookies separate.
- Concurrency tests use `ThreadPoolExecutor` and assert final balances, not timing.
- Restart tests rebuild services on the same database file.
- Transaction-failure tests create temporary SQLite triggers that abort ledger inserts.

## Debugging

```powershell
$env:PYTHONPATH = "src"
python -m unittest tests.test_credits -v
```

Print `response.text` on API failures. Structured logs carry a correlation ID.

## Rules

- No secrets in source or tests beyond clearly synthetic values.
- No plan values in source. Tests use synthetic plans in `tests/support.py`.
- No `.pkt`/`.pka` writer. The artifact service refuses those extensions.
- Unknown device capability stays unknown.
