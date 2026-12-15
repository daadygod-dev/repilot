# Service roadmap

- Date: 2026-12-15
- Current: S0 foundation implemented (app-service 0.1.0)

## S0 - Service foundation (implemented)

- FastAPI service, SQLite reference database, migrations.
- Registration, login/logout, scrypt passwords, opaque sessions, CSRF.
- Email verification and password reset architecture (outbox, no mailer).
- Admin suspension/reactivation with audit.
- Owner-scoped projects and jobs; deny-by-default authorization.
- Configurable entitlement engine; no plan values in source.
- Transactional credit ledger: reserve, commit, release, refund, adjust, reset, expiry, idempotency.
- Durable jobs: explicit state machine, leases, recovery, reconciliation, worker.
- Private artifacts: hashes, expiring signed downloads, retention, forbidden PT extensions.
- Audit, JSON logs, health endpoints, DB-backed rate limits.
- 144 automated tests, including concurrency, restart, and forced transaction-failure cases.

Exit: tests pass; no Packet Tracer export claimed.

## S1 - Production data layer

- Migrate to PostgreSQL 18 with a pooling driver.
- Replace the migration runner with Alembic/Flyway.
- Row-level locking for balance updates and tenant indexes.
- Backup/PITR runbooks and restore drills.
- Load tests for concurrent reservations and job throughput.

Exit: parity test suite passes on PostgreSQL; documented restore drill.

## S2 - Worker and queue isolation

- Separate API and worker processes.
- Durable queue with visibility timeouts and dead-letter handling.
- Per-job workspace and resource caps.
- Worker metrics and alerting.
- Remove the in-process reference worker from production.

Exit: crash/restart chaos test shows no duplicate charge or refund.

## S3 - Identity hardening

- Email delivery provider and outbox purge.
- MFA (TOTP/WebAuthn), step-up for admin.
- OAuth/enterprise SSO if required.
- Account lockout and credential-stuffing detection.
- Granular admin roles and audit review UI.

## S4 - Storage and scale

- S3-compatible object storage with signed URLs.
- Artifact quotas, lifecycle rules, and garbage collection.
- CDN for downloads if needed.

## S5 - Observability and SLOs

- OpenTelemetry traces and metrics.
- Dashboards, alerts, SLOs, on-call runbooks.
- Reconciliation and ledger-mismatch alerts.

## S6 - Packet Tracer export (blocked)

- Cisco written authorization.
- ExApp/Script Module `.pkt` proof of concept through the official IPC API.
- `.pka` capability boundary (Activity Wizard is not fully IPC-controllable).
- Acceptance harness per exact Packet Tracer version.

Exit: a real `.pkt` and, if possible, `.pka` opened and accepted in the exact target release.

## S7 - Billing integration

- Payment provider, subscription lifecycle, verified entitlement state.
- Downgrades, proration, invoices, tax.
- Plan admin tooling.

## Gates

1. Legal: Cisco authorization before any Packet Tracer export or commercial deployment.
2. Financial: no launch without product-owner plan values and a reconciliation process.
3. Security: no multi-tenant launch before SEC-008/010/012 residuals are addressed and an independent review is done.
4. Evidence: no compatibility claim without Packet Tracer acceptance records.

## Current blockers

- Cisco authorization.
- No `.pkt`/`.pka` export demonstrated.
- No Packet Tracer acceptance tests.
- PostgreSQL migration not done.
- No email provider, MFA, or billing.
