# API reference

- Base path: `/`
- Content type: `application/json` unless noted
- Interactive OpenAPI: FastAPI serves `/docs` and `/openapi.json` when the service runs

## 1. Authentication

- Login sets an opaque session cookie (`ptgen_session` by default): `HttpOnly`, `SameSite=Lax`, `Secure` in production, `Path=/`.
- The login response body contains a CSRF token. Unsafe requests on authenticated routes must send `X-CSRF-Token`.
- Tokens are stored hashed server-side and can be revoked. There is no JWT.
- Session expiry is server-side and configurable.

## 2. Error envelope

Every error:

```json
{
  "error": {
    "code": "PLAN_UPGRADE_REQUIRED",
    "message": "The requested output format requires an upgraded plan",
    "details": {}
  }
}
```

No stack traces, SQL, passwords, tokens, or raw request bodies are returned.

Common codes: `REQUEST_INVALID`, `REQUEST_TOO_LARGE`, `AUTHENTICATION_REQUIRED`, `SESSION_INVALID`, `SESSION_EXPIRED`, `INVALID_CREDENTIALS`, `ACCOUNT_SUSPENDED`, `CSRF_INVALID`, `ADMIN_REQUIRED`, `PLAN_UPGRADE_REQUIRED`, `INSUFFICIENT_GENERATION_CREDITS`, `IDEMPOTENCY_KEY_REUSE`, `RATE_LIMITED`, `NOT_FOUND`, `INTERNAL_ERROR`.

## 3. Endpoints

| Method | Path | Auth | CSRF | Purpose |
|---|---|---|---|---|
| GET | `/health/live` | No | No | Liveness |
| GET | `/health/ready` | No | No | Readiness (DB check) |
| POST | `/auth/register` | No | No | Create account and provision default plan |
| POST | `/auth/login` | No | No | Create session |
| POST | `/auth/logout` | Yes | Yes | Revoke session |
| GET | `/auth/me` | Yes | No | Current user |
| POST | `/auth/verify-email` | No | No | Consume verification token |
| POST | `/auth/password-reset/request` | No | No | Always 202; no account enumeration |
| POST | `/auth/password-reset/confirm` | No | No | Consume reset token; revoke sessions |
| POST | `/projects` | Yes | Yes | Create project |
| GET | `/projects` | Yes | No | List own projects |
| GET | `/projects/{id}` | Yes | No | Read own project |
| DELETE | `/projects/{id}` | Yes | Yes | Soft-delete own project |
| POST | `/jobs` | Yes | Yes | Create job (`Idempotency-Key` header required) |
| GET | `/jobs` | Yes | No | List own jobs |
| GET | `/jobs/{id}` | Yes | No | Read own job |
| POST | `/jobs/{id}/cancel` | Yes | Yes | Cancel and refund |
| GET | `/usage/balance` | Yes | No | Credit balance and holds |
| GET | `/usage/ledger` | Yes | No | Own ledger entries |
| GET | `/artifacts` | Yes | No | List own artifact metadata |
| POST | `/artifacts/{id}/download-token` | Yes | Yes | Create expiring download token |
| GET | `/artifacts/{id}/download?token=...` | Yes | No | Download own artifact |
| POST | `/admin/users/{id}/suspend` | Admin | Yes | Suspend user and revoke sessions |
| POST | `/admin/users/{id}/reactivate` | Admin | Yes | Reactivate user |
| GET | `/admin/audit` | Admin | No | Recent audit events |

## 4. Selected requests and responses

### Register

```http
POST /auth/register
{"email": "user@example.com", "password": "at least twelve characters"}
```

`201`:

```json
{"user": {"id": "usr_...", "email": "user@example.com", "role": "user", "email_verified": false, "status": "active"}}
```

Errors: `422 EMAIL_INVALID`, `422 PASSWORD_POLICY`, `409 EMAIL_ALREADY_REGISTERED`.

### Login

```http
POST /auth/login
{"email": "user@example.com", "password": "..."}
```

`200` plus `Set-Cookie`:

```json
{"user": {"id": "usr_...", "email": "user@example.com", "role": "user", "email_verified": true}, "csrf_token": "...", "expires_at": "..."}
```

Errors: `401 INVALID_CREDENTIALS`, `403 ACCOUNT_SUSPENDED`, `429 RATE_LIMITED`.

### Create job

```http
POST /jobs
X-CSRF-Token: ...
Idempotency-Key: 0f8c...

{"request_text": "1 PC, output pkt, Packet Tracer 9.0.1", "output_format": "pkt", "project_id": null}
```

`201`:

```json
{"job": {"id": "job_...", "status": "queued", "output_format": "pkt", "reservation_id": "res_...", "...": "..."}}
```

Rules:

- Email must be verified.
- The output format must be entitled (`.pka` requires the upgraded plan).
- Credits are reserved atomically before the job exists.
- The same key with the same payload returns the same job; a different payload is `409 IDEMPOTENCY_KEY_REUSE`.

### Balance

```json
{"balance": 90, "active_holds": 10, "period_id": "2026-12"}
```

### Download token

`POST /artifacts/{id}/download-token` returns:

```json
{"token": "...", "expires_at_epoch": 1765000000}
```

The token is bound to the artifact and user and expires. The download response sets `Content-Disposition: attachment`, `X-Artifact-SHA256`, and `Cache-Control: no-store`.

## 5. Rate limits

- Login and registration share the configured per-IP window (`PTGEN_LOGIN_RATE_LIMIT`, default 5 per 60 s).
- `429 RATE_LIMITED` includes `retry_after_seconds`.
- A reverse proxy should add global connection limits.

## 6. Idempotency

- Required for job creation (`Idempotency-Key` header).
- Credit reservations are idempotent by key.
- Replays with a different payload are rejected, never silently applied.

## 7. Tenant isolation

Every user-owned endpoint resolves resources with `WHERE user_id = <authenticated user>`. Another user's resource returns `404`, not `403`, to avoid existence leaks. Administrative routes require a server-verified admin role and are audited.

## 8. What the API does not do

- It does not generate `.pkt` or `.pka` files.
- It does not process jobs automatically in the API process; the worker runs separately in the reference deployment.
- It does not integrate a payment provider.
- It does not send email; verification/reset messages are written to `email_outbox`.
