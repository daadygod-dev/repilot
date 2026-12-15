# Production architecture review

- Date: 2026-12-15
- Scope: can the current design support a commercial, multi-user Packet Tracer generation platform?
- Verdict: the offline core is a sound foundation; the production platform is **not built**. This document identifies required changes without implementing them.

## 1. Current architecture

```
library-only Python package (ptgen)
  no API, no auth, no database, no queue, no artifact store
  reads the knowledge base from disk (read-only)
  in-memory findings, plans, and events
  exporter boundary always refuses
```

Strengths:

- Pure, deterministic offline stages.
- Provider-independent IR.
- Fail-closed capability gating.
- Structured findings and redacted events.
- No shared mutable global state in the core.
- Exporter cannot bypass licensing.

Missing for production:

- Service boundary, identity, tenancy, persistence, concurrency control, artifact storage, billing, and a licensed Packet Tracer export backend.

## 2. Required capabilities

| Concern | Current state | Required change | Risk | Priority |
|---|---|---|---|---|
| Multiple users | None | Authenticated API, tenant model, per-account data isolation | High | P0 |
| Concurrent jobs | None | Durable queue, idempotent workers, per-job workspace, optimistic/pessimistic locking on balances | High | P0 |
| Future LLM providers | Deterministic parser only; IR provider-independent | `ReasoningProvider` port with adapters (any vendor), schema-checked outputs, no provider fields in IR | Medium | P1 |
| Multiple Packet Tracer releases | Exact-version matrix, 9.0.1 records only | Version-pinned worker images/profiles, per-version capability records, separate acceptance suites | High | P0 |
| Multiple output formats | `.pkt`/`.pka` contract; exporter refuses | Separate `pkt`/`pka` exporter adapters, format-specific acceptance tests, entitlement gate | High | P0 |
| Configurable credit enforcement | Specifications and schemas only | Transactional balance/reservation service, append-only ledger, idempotency store, reset job, refunds, reconciliation | High | P0 |
| Future paid subscriptions | Entitlement schema and plan config | Billing integration, verified entitlement state, plan-change audit, downgrade handling | High | P1 |
| Observability | In-memory events | Durable structured logs, metrics, tracing, audit retention | Medium | P1 |
| Security | Partial hardening | AuthN/AuthZ, tenant isolation, secrets management, dependency scanning, rate limits | High | P0 |
| Legal | Blocked | Cisco written authorization / partnership before any exporter or commercial PT deployment | Critical | P0 |

## 3. Proposed target shape (not implemented)

```
Client
  -> API gateway (authN, rate limit)
  -> Generation API (stateless)
       -> Entitlement service (server-side, verified billing state)
       -> Credit service (atomic reservation, idempotency, ledger)
       -> Job queue (durable, per-tenant quotas)
            -> Offline worker (IR, planning, validation, config)
            -> Packet Tracer export worker (licensed, isolated, version-pinned)
       -> Artifact store (immutable, hashed, signed URLs)
       -> Audit log (append-only)
  -> Notification / webhook
```

## 4. Concurrency and isolation

- Each job gets an immutable IR snapshot, its own workspace, and its own event stream.
- Credit updates use a single transaction with a conditional balance guard (specified in `commercial/credit-accounting-spec.md`).
- Packet Tracer instances are never shared across tenants. A worker handles one job at a time, or one PT instance per job.
- Artifact writes are atomic (temp file + fsync + rename) and content-addressed.
- Retries are idempotent by job key; a duplicate worker message cannot double-charge or double-refund.

## 5. Multi-version strategy

- One compatibility profile per exact Packet Tracer version (`8.2.2`, `9.0.0`, `9.0.1`, ...).
- Workers pin the version; a job declares it and is routed only to a matching worker.
- Device capability records are version-keyed; unknown stays unknown.
- Never silently retarget a job to another version.
- 8.x and 9.x acceptance suites remain separate.

## 6. Output formats

- `pkt` and `pka` are separate adapters with separate preflight, artifact metadata, and acceptance tests.
- `.pka` additionally requires activity metadata, initial/answer networks, instructions, and assessment configuration. IPC does not fully expose Activity Wizard creation.
- A partial success is forbidden unless the API documents it and the user accepts it.

## 7. Credit enforcement

- Entitlement check before reservation; reservation before job creation.
- Server-side plan, balance, and reset date only.
- Append-only ledger with reconciliation.
- No numeric allowance or price is defined here; those remain product decisions.

## 8. Provider abstraction

```
ReasoningProvider (port)
  complete_structured(request, schema) -> dict
```

Adapters for any LLM vendor live outside the IR. The IR never records a provider. Deterministic parsers and validators stay in the core. A provider failure is a normal error, and its output is always schema-checked.

## 9. Architecture changes required

1. Introduce a service boundary with authentication and tenancy.
2. Add durable job storage and a queue with idempotency.
3. Implement the credit/entitlement runtime with a ledger and reconciliation.
4. Add an artifact store with hashes, manifests, and retention.
5. Build isolated, version-pinned Packet Tracer export workers - only after legal clearance.
6. Add observability sinks and audit retention.
7. Establish CI with security scanning and acceptance-test gates.

## 10. What this review does not do

- It does not implement the API, queue, database, billing, or exporter.
- It does not authorize commercial Packet Tracer use.
- It does not claim the current system is production-ready.
