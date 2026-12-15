# Generation roadmap

- Date: 2026-12-15
- Status: planning
- Rule: no phase exits without its evidence gate.

## Phase 0 - Consolidation and research (complete)

Deliverables: consolidated KB, audit, compatibility research, file-generation feasibility, architecture, IR spec, acceptance plan.

Exit: documents exist; structural QA passes; no Packet Tracer capability claimed.

## Phase 1 - Legal and access gate (blocking)

Goal: establish whether and how the product may generate Packet Tracer files commercially.

Work:
- Obtain written Cisco authorization or a partnership/OEM path.
- Confirm whether an ExApp may be distributed commercially and whether Packet Tracer may run server-side.
- Confirm redistribution and support obligations.
- Record the decision in `docs/open-decisions.md`.

Exit: written authorization or an explicit decision to pursue the fallback scope.

Risk: high. No engineering work can clear it.

## Phase 2 - Offline IR and validator implementation (no Packet Tracer required)

Goal: make the design layer real and testable.

Work:
- Implement the IR compiler from the topology/requirements objects.
- Implement the 24 validation rules with the declared test cases.
- Extend the QA runner to execute them.
- Add canonical IR serialization and hashing.
- Keep all device capabilities `unknown` until captured.

Exit: every validation rule has executed positive and negative tests; IR round-trips.

Relative effort: medium.

## Phase 3 - Device catalogue capture in Packet Tracer 9.0.1

Goal: replace category-level records with exact per-model evidence.

Work:
- Open each target model in 9.0.1.
- Record exact interface names/counts, slots, modules, and observed CLI features.
- Populate `devices/` records and version-specific compatibility records.
- Repeat separately for 9.0.0 where behavior differs.

Exit: a small end-to-end subset (router, switch, PC, server) has verified records.

Requires: Packet Tracer GUI access. Relative effort: large.

## Phase 4 - Exporter proof of concept for `.pkt`

Goal: demonstrate one real file.

Work:
- Build a minimal ExApp or Script Module using the official IPC API.
- Create two devices and one link; save through `fileSaveAs`.
- Open the file in 9.0.1; record the artifact hash and acceptance result.
- Repeat in 9.0.0.

Exit: a demonstrated `.pkt` with an acceptance record. Until then, no generation claim.

Requires: legal clearance and PT access. Relative effort: medium.

## Phase 5 - `.pka` activity proof of concept

Goal: establish the boundary of IPC activity creation.

Work:
- Create an `ActivityFile` with initial and answer networks.
- Configure what `ActivityFile` allows: instructions, scripts, locking tree.
- Document what still requires the Activity Wizard GUI.
- Test scoring and reset in the exact version.

Exit: a documented capability boundary plus one accepted `.pka` or an explicit decision that `.pka` requires manual authoring.

Relative effort: large; uncertainty high.

## Phase 6 - Acceptance harness

Goal: automated L4/L5 testing.

Work:
- Drive a dedicated Packet Tracer instance through IPC.
- Open artifacts, query topology, run show commands, capture evidence.
- Store results with version, OS, hash, and test IDs.

Exit: at least one `.pkt` and one `.pka` regression suite.

## Phase 7 - Commercial runtime

Goal: implement the specified credit and entitlement logic.

Work: reservation transaction, idempotency store, append-only ledger, monthly reset, refunds, server-side entitlement checks, reconciliation.

Exit: the credit test cases run against a reference service; no invented allowances.

Separate from the Packet Tracer exporter.

## Phase 8 - 8.x verification

Goal: validate the 8.x family commitment.

Work:
- Install exact 8.x targets in an isolated environment.
- Capture device inventory and CLI trees.
- Repeat acceptance suites.

Exit: exact 8.x versions recorded in the matrix. Until then, 8.x remains `not_tested`.

## Phase 9 - Product hardening

Frontend, packaging, support, documentation, security review, and release.

## Dependency graph

```
Phase 1 (legal)
  -> Phase 4 (.pkt PoC)
  -> Phase 5 (.pka PoC)
Phase 2 (IR/validators) -> Phase 3 (catalogue) -> Phase 4/5 -> Phase 6
Phase 7 (billing) independent of Packet Tracer work
Phase 8 (8.x) depends on access to 8.x
```

## Recommended next phase

**Phase 1 (legal gate) in parallel with Phase 2 (offline IR and validator implementation).**

Rationale: Phase 2 is fully safe and does not depend on legal clearance, while Phase 1 determines whether the `.pkt`/`.pka` exporter can ever ship. Do not start Phase 4/5 until legal clearance exists. Do not claim file generation before Phase 4.

If the legal gate fails, the fallback is a text-only design and configuration assistant that does not produce `.pkt`/`.pka` files.

## Phase 3 progress (2026-12-15)

The offline engineering core was implemented in the separate `app-core/` project (version 0.1.0).

Completed:

- IR loading with schema, version, semantic, missing-requirement, and assumption checks.
- Topology model and engine (devices, interfaces, links, segments, relationships, Layer 2 cycles).
- Network engineering planners: IPv4, VLSM, address allocation, duplicate/overlap detection, VLAN/trunk validation, static routing, OSPF, DHCP, NAT/PAT, ACL validation.
- Capability-gated configuration planning with completeness accounting.
- All 24 validation rules implemented with positive and negative tests.
- Deterministic natural-language subset to requirements to IR.
- Exporter boundary that refuses to write.
- 209 automated tests, all passing (`app-core/docs/test-report.md`).

Not completed:

- Packet Tracer file export (blocked by legal authorization and backend work).
- Packet Tracer acceptance tests (no artifact exists).
- Per-model device capability capture.

Roadmap effect: the offline half of Phase 2 is substantially implemented; Phases 4 and 5 remain blocked by the Phase 1 legal gate. The recommended next phase is unchanged.

## Phase 4 progress (2026-12-15)

Production-readiness evaluation of the offline core (app-core 0.1.0).

- Reliability: iterative Layer 2 cycle search, resource limits, safe-failure pipeline, canonical IR hashing, reproducible compilation.
- Performance: IR semantic validation optimized from a quadratic prefix scan to a merged-interval index; measured 16x faster at 500 devices. Full benchmark in `app-core/docs/performance-benchmark.md`.
- Security: config-line injection guards, secret redaction, path containment, safe-YAML tests, static source hygiene. Findings in `app-core/docs/security-assessment.md`.
- Scenarios: 10 realistic end-to-end scenarios, all passing. `app-core/docs/end-to-end-test-report.md`.
- Architecture and readiness: `app-core/docs/production-architecture-review.md` and `app-core/docs/production-readiness-assessment.md`.
- Test total: 278 passing tests. No Packet Tracer acceptance test was executed.

Verdict: the offline core is a foundation, not a production platform. The legal gate and Packet Tracer acceptance evidence remain the critical path.

## Phase 5 progress (2026-12-15)

Service layer implemented in the separate `app-service/` project (version 0.1.0).

- FastAPI service with SQLite reference persistence and forward-only migrations.
- Authentication: scrypt passwords, opaque hashed sessions, CSRF, email verification and password-reset architecture, suspension.
- Multi-tenancy: owner-scoped projects/jobs/artifacts/usage with cross-user denial tests.
- Entitlement engine: configurable plans, server-side decisions, no plan values in source.
- Credit ledger: reserve, commit, release, refund, adjust, reset, expiry; idempotency; `CHECK balance >= 0`; append-only triggers; concurrency tests.
- Job state machine with leases, recovery, reconciliation, and worker.
- Private artifact metadata/storage with hashes, expiring signed downloads, retention, and refusal of `.pkt`/`.pka`/`.pkz`.
- Audit trail, JSON logs, health endpoints, DB-backed rate limits.
- 144 automated service tests passing.

Still blocked: Packet Tracer export (Cisco authorization), PostgreSQL production migration, external queue/worker isolation, email delivery, MFA, billing integration. No `.pkt`/`.pka` was generated.
