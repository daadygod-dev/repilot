# Coding-agent instructions

## Layout and boundaries

- `app-core/`: offline Python pipeline, `src/ptgen/`, schemas, tests and engineering docs.
  Read [README](app-core/README.md) and [developer guide](app-core/docs/developer-guide.md).
  Keep it independent of authentication, billing, frontend and LLM providers.
- `app-service/`: FastAPI multi-user layer, `src/ptgen_service/`, tests and operations docs.
  Read [README](app-service/README.md), [developer guide](app-service/docs/developer-guide.md)
  and [operations](app-service/docs/operations.md). Consume the core through its adapter.
- `knowledge-base/`: evidence, catalogue, contracts, fixtures and QA.
  **[knowledge-base/AGENTS.md](knowledge-base/AGENTS.md) governs all edits there.**
  Read its required materials before editing; preserve original archives. Update
  `knowledge-base/changelog.md` and `knowledge-base/docs/test-report.md` when its
  artifacts change, and run its QA command below.

## Install and verification

Use Python 3.11+ and uv. From the repository root in a POSIX shell, with no
existing `.venv`:

```sh
uv venv .venv && uv pip install --python .venv/bin/python -r app-core/requirements.txt -r app-service/requirements.txt httpx
```

`httpx` is needed by the service's FastAPI `TestClient`. Check **all three suites**
before and after changes, recording exact output and any pre-existing failures:

```sh
(cd app-core && ../.venv/bin/python run_tests.py)
(cd app-service && ../.venv/bin/python run_tests.py)
(cd knowledge-base && ../.venv/bin/python tests/qa/run_kb_checks.py)
```

Knowledge-base QA should report `17 passed, 0 failed`. Never report the Python
suites as passing unless their actual run passes. Tests use temporary fixtures and
need no production credentials. There is no separate root build, lint or type-check
configuration; do not invent commands or claim checks that were not run.

## Environment

Use [README local startup](README.md#run-the-service-locally) for the tested
`app-service/run_service.py` command. The authoritative service configuration is
[`app-service/src/ptgen_service/config.py`](app-service/src/ptgen_service/config.py).
Defaults below are configuration defaults, not production recommendations:

| Environment variable | Default / constraint |
| --- | --- |
| `PTGEN_SECRET_KEY` | Required; at least 32 characters; keep out of source, logs and PRs |
| `PTGEN_ENV` | `production`; allowed: `production`, `development`, `test` |
| `PTGEN_DATABASE` / `PTGEN_ARTIFACT_ROOT` | `service.db` / `artifacts`, relative to working directory |
| `PTGEN_DATABASE_URL` | Unset; PostgreSQL URL required in production (no SQLite fallback) |
| `PTGEN_COOKIE_NAME` / `PTGEN_COOKIE_SECURE` | `ptgen_session` / `true`; `false` only for local HTTP |
| `PTGEN_SESSION_TTL_SECONDS` / `PTGEN_RESERVATION_TTL_SECONDS` | `3600` / `900` (each at least 60) |
| `PTGEN_MAX_REQUEST_BYTES` / `PTGEN_MAX_ARTIFACT_BYTES` | `1000000` / `10000000` (each at least 1024) |
| `PTGEN_LOGIN_RATE_LIMIT` / `PTGEN_LOGIN_RATE_WINDOW` | `5` / `60` seconds |
| `PTGEN_API_RATE_LIMIT` / `PTGEN_API_RATE_WINDOW` | `120` / `60` seconds |
| `PTGEN_JOB_LEASE_SECONDS` / `PTGEN_JOB_MAX_ATTEMPTS` | `300` / `3` (at least 30 / 1) |
| `PTGEN_DOWNLOAD_TOKEN_TTL` | `300` seconds (at least 1) |
| `PTGEN_DB_POOL_SIZE` / `PTGEN_DB_POOL_TIMEOUT` | `10` / `30` seconds (size at least 1, timeout positive) |
| `PT_KB_PATH` | Optional core knowledge-base path override; defaults to sibling `knowledge-base/` |

Do not add real secrets or production connection strings to examples. Keep secure
cookies enabled for production. Consult service operations before changing
database, session, storage or worker behavior.

## Working rules

1. Read the owning module, callers, tests and relevant subdirectory docs first.
   Keep changes incremental and scoped; preserve the three-part separation.
2. Never claim `.pkt`/`.pka` generation or export works or is verified. The exporter
   is intentionally unavailable/refusing pending written Cisco authorization;
   see [remaining blockers](app-core/docs/remaining-blockers.md). Do not implement
   a serializer inside the knowledge base.
3. Never mark untested Packet Tracer behavior as `verified`, invent device
   interfaces, CLI commands or references, or transfer evidence between exact
   Packet Tracer versions without tests. No Packet Tracer acceptance test has
   been executed. Offline tests do not establish Packet Tracer compatibility.
4. Never invent credit allowances, prices, costs, overage, rollover or refund
   policy. Preserve server-side entitlement checks, atomic reservations,
   idempotency and the usage ledger. Record unresolved product decisions in
   `knowledge-base/docs/open-decisions.md` following the knowledge-base rules
   instead of guessing.
5. Add regression coverage for behavior changes. Run all three suites and report
   exact base-versus-head results, separating existing failures from regressions.
   State external/Packet Tracer checks that were not performed.
