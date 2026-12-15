# Test report - app-service

- Date: 2026-12-15
- Command: `python run_tests.py`
- Environment: Python 3.15.0, Windows 11, FastAPI 0.143.1, Starlette 1.8.0, Pydantic 2.14.1, httpx 0.28.1
- Database: real SQLite file per test (no database mocks)
- Result: **144 tests run, 0 failures, 0 errors, OK**
- Exit code: 0

## Test modules

| Module | Tests | Areas |
|---|---:|---|
| `test_auth.py` | 22 | Registration, hashing, duplicate email, login, cookie flags, logout, expiry, verification, reset, suspension, CSRF |
| `test_tenancy.py` | 9 | Cross-user project/job/artifact/usage isolation, admin authorization |
| `test_entitlements.py` | 14 | Plan validation, free/paid decisions, persistence, server authority |
| `test_credits.py` | 17 | Reserve, commit, release, refund, adjust, reset, expiry, ledger invariants |
| `test_concurrency.py` | 4 | Concurrent spending, shared idempotency key, duplicate refund, duplicate reset |
| `test_jobs.py` | 21 | Creation, idempotency, state machine, worker success/failure, recovery, reconciliation |
| `test_artifacts.py` | 14 | Storage, ownership, tokens, expiry, tampering, integrity, retention, forbidden PT formats |
| `test_api.py` | 14 | HTTP auth flows, CSRF, tenancy, jobs, rate limiting, oversized body, malformed JSON, headers, injection payloads |
| `test_restart_and_failures.py` | 4 | Session/project/reservation restart persistence, forced transaction rollback |
| `test_security.py` | 17 | Password policy, token hashing, signed payloads, redaction, filenames, paths, log redaction, source hygiene |
| `test_observability.py` | 8 | Health registry, rate limiter windows and cleanup |
| **Total** | **144** | |

## What these tests prove

- Passwords are hashed with scrypt and never stored raw.
- Sessions are opaque, hashed, expiring, revocable, and paired with CSRF.
- Admin operations require a server-verified role.
- One user cannot read or mutate another user's project, job, artifact, or usage data.
- Plans and decisions are server-side; `.pka` is denied on the free plan.
- Credit reservations are atomic, idempotent, and cannot overspend under 20 concurrent reservations.
- Concurrent release and reset are idempotent (one refund, one grant).
- Jobs follow legal transitions, recover from expired leases, and reconcile credits without double charging.
- Artifacts are owner-scoped, integrity-checked, token-gated, and cannot be `.pkt`/`.pka`.
- Forced ledger failures roll back the balance change.
- A service restart preserves sessions, projects, balances, and reservations.
- SQL-injection and HTML payloads are stored/returned literally as JSON, without executing.

## What these tests do not prove

- No Packet Tracer export exists or was tested.
- No `.pkt`/`.pka` file was generated.
- No multi-node deployment, PostgreSQL, external queue, S3, email delivery, MFA, or billing provider was tested.
- No external penetration test was performed.
- Dependency vulnerabilities were not scanned.
- Performance and load limits were not benchmarked.

A passing suite is a foundation, not a production certification.

## Related

- Security assessment: `docs/security-assessment.md`
- Architecture: `docs/architecture.md`
- Operations: `docs/operations.md`
- Roadmap: `docs/roadmap.md`
