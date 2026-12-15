# Service security assessment

- Project: app-service 0.1.0
- Date: 2026-12-15
- Method: threat modelling, manual source review, adversarial integration tests, dependency inventory
- Scope: the HTTP service, authentication, tenancy, entitlements, credits, jobs, artifacts, audit, and logging
- Out of scope: Packet Tracer, billing provider, email delivery, frontend, proven multi-node deployment

## 1. Security objectives

1. Only authenticated users reach protected operations.
2. A user can never read or mutate another tenant's project, job, artifact, or usage data.
3. Administrative actions require a server-verified admin role.
4. Plan, balance, reset, and entitlement data come from server records, never the client.
5. Credit operations cannot overspend, double-charge, or double-refund.
6. Passwords, tokens, and secrets are never stored or logged in clear.
7. No Packet Tracer file is produced or stored without authorization.
8. Hostile input cannot inject SQL, configuration lines, or filesystem paths.

## 2. Controls implemented

| Area | Control | Evidence |
|---|---|---|
| Passwords | scrypt (n=2^14, r=8, p=1), per-hash salt, constant-time verification, 12-1024 char policy | `tests/test_security.py` |
| Sessions | 256-bit opaque tokens, SHA-256 hashed in DB, HttpOnly/SameSite=Lax cookie, server-side expiry and revocation | `tests/test_auth.py` |
| CSRF | Per-session token, constant-time comparison, required on unsafe authenticated routes | `tests/test_auth.py`, `tests/test_api.py` |
| Authorization | Admin role read from DB per request; deny-by-default routes; owner-scoped queries returning 404 | `tests/test_tenancy.py`, `tests/test_api.py` |
| Tenancy | `user_id` on every owned table; cross-user project/job/artifact/usage tests | `tests/test_tenancy.py` |
| Entitlements | Server-side plan lookup; decisions persisted; no client plan input | `tests/test_entitlements.py` |
| Credits | `BEGIN IMMEDIATE`, conditional balance update, `CHECK balance >= 0`, idempotency keys, append-only ledger triggers | `tests/test_credits.py`, `tests/test_concurrency.py` |
| Jobs | Explicit transitions, leases, recovery, reconciliation, no duplicate charge/refund | `tests/test_jobs.py` |
| Artifacts | Owner checks, path containment, SHA-256, HMAC expiring tokens, size limits, forbidden PT extensions | `tests/test_artifacts.py` |
| Injection | Parameterized SQL; line/hostname guards in the core; ACL parsing | `tests/test_api.py`, app-core tests |
| Rate limiting | DB-backed fixed windows per IP and per login email | `tests/test_api.py`, `tests/test_observability.py` |
| Input limits | Body size, artifact size, IR/request limits in the core | `tests/test_api.py`, app-core tests |
| Logging | JSON, correlation IDs, redaction of secret patterns and secret-named fields | `tests/test_security.py` |
| Audit | Append-only `audit_events` with triggers | `migrations/001_initial.sql`, `tests/test_tenancy.py` |
| Exporter | Refuses to write; artifact service refuses `.pkt`/`.pka`/`.pkz` | `tests/test_artifacts.py`, app-core exporter tests |

## 3. Findings

| ID | Severity | Finding | Status | Remediation / residual |
|---|---|---|---|---|
| SEC-008 | Medium | Dependency vulnerability scan not executed; no offline CVE database | **Open** | Run `pip-audit`/Dependabot in CI, pin hashed versions. Current versions: FastAPI 0.143.1, Starlette 1.8.0, Pydantic 2.14.1, uvicorn 0.54.0, httpx 0.28.1 (test) |
| SEC-010 | Medium | Concurrent job isolation is process-level only; the reference worker runs in-process | **Partially mitigated** | Per-tenant DB rows, per-request connections, no shared PT instances. Production: separate worker process/container per job class, no shared workspace, no shared Packet Tracer |
| SEC-012 | High | Multi-user authorization surface | **Mitigated for implemented API** | Session auth, CSRF, DB-backed admin role, owner-scoped resources, 404 for cross-tenant probes. Residual: no MFA, no OAuth, no email delivery |
| SVC-S01 | Low | Login CSRF: unauthenticated login/register do not require a CSRF token | **Accepted risk** | `SameSite=Lax` limits cross-site POST cookies; an attacker could log a victim into the attacker's account. Add an Origin check or login CSRF token before high-assurance deployment |
| SVC-S02 | Low | Fixed-window, per-IP/per-email rate limits can be diluted by distributed sources | **Partially mitigated** | Per-email bucket added; reverse proxy/global limits recommended; consider adaptive/credential-stuffing detection |
| SVC-S03 | Medium | Reset/verification tokens are stored in plaintext in `email_outbox` (as an email would contain them) | **Mitigated by design, residual** | Outbox is internal and must be purged after sending; tokens are hashed in `auth_tokens` and single-use. Add retention job and mail provider |
| SVC-S04 | Medium | No MFA or step-up authentication | **Open** | Add TOTP/WebAuthn before high-value admin deployment |
| SVC-S05 | Low | Download token is in the query string | **Accepted** | Short TTL, `Cache-Control: no-store`, logs exclude query strings; proxy logs must be configured accordingly |
| SVC-S06 | Low | Artifact `content_type` is caller-supplied | **Mitigated** | Downloads use `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`; no inline rendering |
| SVC-S07 | Low | One dynamic SQL fragment exists for fixed job column names | **Accepted** | Column names come from a fixed internal dict, values are parameterized. Do not extend it with user input |
| SVC-S08 | Low | No CORS policy is configured | **Mitigated** | Browsers cannot read cross-origin responses by default. Add an explicit allowlist if a separate frontend origin is introduced |
| SVC-S09 | Medium | Email delivery not integrated; accounts cannot complete verification by email | **Open (functional)** | Integrate a mail provider and purge the outbox |
| SVC-S10 | High | No Packet Tracer export; cannot assess export security | **Blocked** | Legal authorization and an acceptance-tested IPC implementation are required |

## 4. Addressed previous findings

- **SEC-008** (dependency vulnerabilities): remains open as a verification gap. Versions are recorded; scanning must run in CI.
- **SEC-010** (concurrent job isolation): partly addressed by tenant-scoped rows and stateless services; full process isolation remains production work.
- **SEC-012** (authorization/multi-tenancy): implemented and tested for the current API. No multi-user claim is made beyond that surface.

## 5. Residual risks

1. No MFA, email delivery, or OAuth.
2. SQLite is a single-node database; production needs PostgreSQL and per-tenant connection controls.
3. The reference worker shares a process with the API; production needs isolated workers.
4. Dependency vulnerabilities are unverified.
5. Login CSRF and query-string download tokens are accepted with mitigations.
6. No Packet Tracer export exists, so its security cannot be assessed.
7. No external penetration test has been performed.

## 6. Verdict

The service implements a defensible single-node security foundation with deny-by-default authorization, tenant scoping, server-side commercial authority, and transactional credit safety. It is **not** certified for production multi-user deployment until the residual risks above are addressed and an independent review is performed.
