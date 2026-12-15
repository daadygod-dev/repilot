# repilot

A three-part Python monorepo for a Cisco Packet Tracer network generator:

| Directory | Purpose | Start here |
| --- | --- | --- |
| `app-core/` | Offline, provider-independent requirements → IR → topology, network/configuration plans and validation pipeline | [README](app-core/README.md) · [Developer guide](app-core/docs/developer-guide.md) |
| `app-service/` | FastAPI service: authentication, tenant isolation, entitlements, credit ledger, jobs and artifact metadata | [README](app-service/README.md) · [Architecture](app-service/docs/architecture.md) · [API](app-service/docs/api.md) |
| `knowledge-base/` | Evidence, device catalogue, compatibility records, schemas, validation rules and commercial contracts | [README](knowledge-base/README.md) · [Audit](knowledge-base/docs/knowledge-base-audit.md) · [Open decisions](knowledge-base/docs/open-decisions.md) |

**Export is unavailable.** There is no working `.pkt`/`.pka` serializer. The exporter
intentionally refuses pending written Cisco authorization; technical and product
blockers also remain. No Packet Tracer acceptance test has been executed, and no
device capability or generated-file behavior is claimed verified. See
[remaining blockers](app-core/docs/remaining-blockers.md) and the knowledge base's
[commercial-use gate](knowledge-base/README.md#commercial-use-gate).
No credit allowances or prices are supplied; an owner must configure plan values.

## Prerequisites and installation

- Python 3.11+ and [uv](https://docs.astral.sh/uv/).
- A checkout containing all three directories.
- Commands below use a POSIX shell and run from the repository root unless stated
  otherwise. They were exercised on Linux with Python 3.14.11.
- Unit tests and knowledge-base QA need no external service or secret. Local
  development uses SQLite; production requires PostgreSQL (see operations below).

For a fresh checkout without an existing `.venv`:

```sh
uv venv .venv && uv pip install --python .venv/bin/python -r app-core/requirements.txt -r app-service/requirements.txt httpx
```

`httpx` is explicitly included because the service tests use FastAPI's `TestClient`.
The knowledge-base checks reuse `jsonschema` and `PyYAML` from the core requirements.

## Tests and QA

Run all three commands, even when editing only one part:

```sh
(cd app-core && ../.venv/bin/python run_tests.py)
(cd app-service && ../.venv/bin/python run_tests.py)
(cd knowledge-base && ../.venv/bin/python tests/qa/run_kb_checks.py)
```

Each command reports its actual result and exits nonzero on failure. These are
offline tests/QA, **not** evidence that Packet Tracer can open generated files.
Recorded subdirectory results: [core](app-core/docs/test-report.md),
[service](app-service/docs/test-report.md), [knowledge base](knowledge-base/docs/test-report.md).

## Run the service locally

From the repository root, use a fresh local-only secret and development settings:

```sh
export PTGEN_SECRET_KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export PTGEN_ENV=development
export PTGEN_DATABASE=service.db
export PTGEN_ARTIFACT_ROOT=artifacts
export PTGEN_COOKIE_SECURE=false
.venv/bin/python app-service/run_service.py
```

The API listens on `http://127.0.0.1:8000`; OpenAPI UI is at `/docs`. Stop with
Ctrl-C. The database and artifact paths above are relative to the working
directory. `PTGEN_COOKIE_SECURE=false` is for local HTTP only; retain secure cookies
for production. Starting the API does not enable export or supply plan values.

Configuration is defined by
[`Settings.from_env`](app-service/src/ptgen_service/config.py):

| Variable | Meaning / default |
| --- | --- |
| `PTGEN_SECRET_KEY` | Required; at least 32 characters. Never commit a real secret. |
| `PTGEN_ENV` | `production` (default), `development`, or `test`. Set explicitly for local SQLite. |
| `PTGEN_DATABASE` | SQLite path, default `service.db`. |
| `PTGEN_ARTIFACT_ROOT` | Private local artifact directory, default `artifacts`. |
| `PTGEN_COOKIE_SECURE` | Default `true`; set `false` only for local HTTP. |
| `PTGEN_DATABASE_URL` | PostgreSQL connection string; required in production, which refuses SQLite fallback. |
| `PT_KB_PATH` | Optional core override for the knowledge-base location; otherwise uses the sibling directory. |

For all TTL, size, rate-limit, worker and pool settings, see
[agent configuration notes](AGENTS.md#environment) and the configuration source.
Deployment, migrations, storage and operational constraints:
[service operations](app-service/docs/operations.md) and
[service developer guide](app-service/docs/developer-guide.md).

## Contributing

Read [AGENTS.md](AGENTS.md) before changing code. Changes inside `knowledge-base/`
must additionally follow [its agent instructions](knowledge-base/AGENTS.md),
including updating `changelog.md` and `docs/test-report.md` there and rerunning QA.
Preserve evidence status and unresolved decisions; do not substitute real IOS
assumptions for tested Packet Tracer behavior.
