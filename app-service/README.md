# ptgen service

Multi-user service layer for the Packet Tracer generator: authentication, tenant isolation, entitlements, credit ledger, job management, artifact metadata, audit, and observability.

The offline engineering core in `../app-core` stays independent of authentication, billing, frontend, and LLM providers. This service consumes it only through a processor adapter.

## Status

- Version: 0.1.0
- Packet Tracer export: **not implemented**. The exporter remains unavailable and no `.pkt`/`.pka` artifact is produced.
- Reference database: SQLite (embedded, ACID). Production target: PostgreSQL 18 with the migration notes in `docs/operations.md`.

## Stack

| Concern | Choice | Why |
|---|---|---|
| Framework | FastAPI (already available) | Typed routing, OpenAPI, dependency injection |
| Database | SQLite via stdlib `sqlite3` for reference/tests; PostgreSQL for production | No driver dependency in this environment; SQL kept portable |
| Auth | Opaque server-side sessions, scrypt password hashing | No JWT, revocable, stdlib crypto |
| Jobs | Durable DB rows + in-process worker with leases | Real infrastructure, no queue dependency |
| Object storage | Private local filesystem with containment; S3 interface documented | Minimal, secure default |
| Observability | JSON logs, audit table, health endpoints | No vendor lock-in |

## Run

```powershell
cd app-service
python run_tests.py
```

API server (after setting required environment variables):

```powershell
$env:PTGEN_SECRET_KEY = "<at least 32 random characters>"
$env:PTGEN_DATABASE = "service.db"
$env:PTGEN_ARTIFACT_ROOT = "artifacts"
python run_service.py
```

No plan values are shipped. A product owner must install plan configuration before generation is possible.

## Documentation

- `docs/architecture.md`
- `docs/api.md`
- `docs/security-assessment.md`
- `docs/operations.md`
- `docs/test-report.md`
- `docs/roadmap.md`
