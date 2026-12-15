# Service architecture

- Project: app-service (`ptgen_service`)
- Version: 0.1.0
- Date: 2026-12-15
- Status: service foundation implemented; Packet Tracer export intentionally unavailable

## 1. Context

The offline core in `../app-core` turns requirements into a validated IR, network plans, a configuration plan, and a validation report. It never writes Packet Tracer files. This service adds the multi-user layer: identity, tenancy, plans, credits, durable jobs, artifacts, audit, and observability.

The core does not depend on the service. The service depends on the core through `ptgen_service.corebridge` only.

## 2. Technology decisions

| Concern | Choice | Alternatives considered | Rationale | Production note |
|---|---|---|---|---|
| Backend framework | FastAPI + Starlette | stdlib `http.server`, Flask, Django | Already available; typed routing, dependency injection, OpenAPI; no new dependency | Run behind a TLS reverse proxy |
| Database | SQLite (`sqlite3`) for reference and tests | PostgreSQL 18 (installed, no Python driver), MySQL | Stdlib, ACID, real transactions for integration/concurrency tests; no new dependency | **Migrate to PostgreSQL before multi-node production.** Single-writer SQLite does not scale across workers |
| Auth | Opaque server-side sessions | JWT (`jwt` installed), OAuth | Revocable, no signing-key sprawl, cookie-friendly, stdlib crypto | Add MFA and OAuth later |
| Password hashing | `hashlib.scrypt` (n=2^14, r=8, p=1) | bcrypt/argon2 (not installed) | Memory-hard, stdlib, no dependency | Re-evaluate Argon2id when available |
| Job processing | Durable DB rows + in-process worker with leases | Celery/RQ (Redis absent), external queue | Real persistent state and recovery with zero dependencies | Move to a separate worker and a queue for scale |
| Object storage | Private local filesystem with path containment | S3-compatible (no SDK installed) | Minimal and secure default | Swap behind the artifact service interface for S3 |
| Observability | JSON logs + audit table + health endpoints | OpenTelemetry (no SDK installed) | No vendor lock-in | Export the same event model to OTLP later |
| Deployment | Single Python process (uvicorn) | Docker (installed) | Simplest reproducible reference | Containers + managed PostgreSQL for production |

No infrastructure was chosen because it is free during development: SQLite is chosen for this reference because it is embedded and transactional, and PostgreSQL is explicitly the production target with a migration path.

## 3. System context

```
Client (browser/app)
   |  HTTPS, HttpOnly session cookie, X-CSRF-Token
   v
FastAPI service (stateless request handlers)
   |-- AuthService          users, sessions, tokens, suspension
   |-- ProjectService       owner-scoped projects
   |-- EntitlementService   plans, entitlements, decisions
   |-- CreditService        reservations, ledger, resets, refunds
   |-- JobService           state machine, leases, recovery, reconciliation
   |-- ArtifactService      private storage, hashes, signed downloads
   |-- AuditService         append-only audit events
   |-- RateLimiter          DB-backed fixed windows
   v
SQLite / PostgreSQL      private artifact storage
   ^
Worker (in-process reference) -> offline core (app-core) -> exporter boundary (refuses)
```

## 4. Data model

Identity and tenancy:

- `users`: account, scrypt hash, role (`user`/`admin`), status (`active`/`suspended`/`pending`), email verification.
- `sessions`: hashed opaque token, CSRF token, expiry, revocation.
- `auth_tokens`: hashed single-use email/reset tokens.
- `email_outbox`: verification/reset messages awaiting a mailer.
- `projects`: owner-scoped user content.

Commercial:

- `plans`, `plan_entitlements`, `subscriptions`.
- `credit_accounts` (balance with `CHECK balance >= 0`), `credit_reservations`, `credit_ledger` (append-only triggers), `entitlement_decisions`.

Work:

- `jobs` (state, versions, reservation, validation report, failure).
- `artifacts` (owner, hash, size, storage key, retention).
- `audit_events` (append-only triggers).
- `rate_limits`.

Every user-owned table carries `user_id`. Repository queries always scope by the authenticated user.

## 5. Request lifecycle

1. Middleware assigns/propagates a correlation ID, rejects oversized bodies by `Content-Length`, and adds security headers.
2. FastAPI validates the request shape (Pydantic) without echoing input values in errors.
3. A rate-limit dependency counts the request in the database.
4. The session dependency hashes the cookie token and loads the session/user; expired, revoked, or suspended sessions are rejected.
5. For unsafe methods on authenticated routes, the CSRF dependency compares `X-CSRF-Token` with the session token in constant time.
6. The route calls one domain service. Ownership is enforced inside the service/repository, not by the client.
7. Database work runs in an explicit transaction (`BEGIN IMMEDIATE` on SQLite).
8. Audit events are written in the same transaction where correctness matters.
9. A structured JSON log line records method, path, status, and duration (never bodies or tokens).

## 6. Trust boundaries

| Boundary | Untrusted side | Enforced on the trusted side |
|---|---|---|
| HTTP | All headers, cookies, bodies, plan claims | Session lookup, CSRF, rate limit, request limits |
| Authorization | Resource IDs from the client | `user_id` scoping; cross-user access returns 404 |
| Administration | Role claims | Role read from the database on every request |
| Commerce | Plan/balance/reset claims | Server-side plan, ledger, and reservation records |
| Configuration | IR strings (interface names, ACL text) | Line/hostname guards and ACL parsing (offline core) |
| Export | Any file path or format request | Exporter refuses; artifact service refuses `.pkt`/`.pka`/`.pkz` |
| Database | Application bugs | Foreign keys, CHECK constraints, append-only triggers |

Deny by default: every protected route explicitly depends on authentication; admin routes explicitly require the admin role.

## 7. Domain services

- **AuthService**: registration, login, logout, session validation, email verification, password reset, suspension/reactivation.
- **ProjectService**: create/list/get/delete, owner-scoped.
- **EntitlementService**: installs configurable plans, assigns plans, records decisions. No plan values are in source.
- **CreditService**: reserve, commit, release, refund, adjust, reset, expire; idempotency keys; ledger with balance guards.
- **JobService**: explicit state machine (`queued -> processing -> validating -> completed|failed`, plus `cancelled`), leases, recovery, reconciliation, worker.
- **ArtifactService**: private storage, signed expiring downloads, integrity verification, retention.
- **AuditService**: append-only security and business events.

## 8. Job processing

- Creation requires an entitlement decision and an atomic credit reservation.
- A worker claims a queued job by setting a lease. Expired leases are requeued or failed after the attempt limit.
- Job state is the source of truth for credit finalization; `reconcile()` commits reservations for completed jobs and releases them for failed/cancelled jobs, repairing a crash window.
- Retries reuse the same reservation, so a retry cannot double-charge.
- The default processor runs the offline core and always ends in failure because the Packet Tracer exporter is unavailable. This is honest: no artifact is fabricated.

## 9. Artifact handling

- Private root, owner-scoped storage key, `ensure_within` containment.
- SHA-256 recorded at write and verified at download.
- Download requires ownership plus an HMAC-signed, expiring token.
- Size limits, retention, soft delete + file removal.
- `.pkt`, `.pka`, and `.pkz` are refused until an authorized exporter exists.

## 10. Observability and audit

- JSON logs with correlation IDs and redaction.
- `audit_events` for registration, login, suspension, plan assignment, credit operations, job lifecycle, and artifacts.
- Health endpoints: `/health/live`, `/health/ready`.
- Credit and job tracing use stable IDs (`reservation_id`, `job_id`, `entry_id`).

## 11. Deployment topology

Reference: one uvicorn process, SQLite file, local artifact directory, in-process worker.

Production target: TLS reverse proxy, multiple stateless API workers, PostgreSQL, separate worker process/queue, object storage, centralized logs/metrics, secrets manager. See `operations.md`.

## 12. What is not built

- Packet Tracer exporter (legal and technical blockers).
- Frontend.
- Billing provider integration.
- Email delivery (outbox only).
- MFA/OAuth.
- External queue and object storage.
- OpenTelemetry export.

## 13. Open decisions

- Production database migration (PostgreSQL recommended).
- Deployment model: SaaS vs in-app extension.
- Plan values, allowances, and prices (product owner).
- Cisco authorization (blocking).
