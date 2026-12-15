# Reliability assessment - ptgen app-core

- Date: 2026-12-15
- Version: app-core 0.1.0
- Method: source review of every module, adversarial tests, 278-test suite, scalability benchmark
- Test command: `python run_tests.py`

## 1. Reliability invariants

1. **Fail closed.** Unknown device/feature evidence blocks configuration; missing evidence produces `SKIP`, never `PASS`.
2. **No false success.** `PipelineResult.ready_for_export` requires a completed pipeline with no errors and a succeeded export. The exporter cannot succeed in this phase, so readiness is always false.
3. **Determinism.** The same inputs produce the same IR, and `sha256_json` is stable across runs.
4. **Containment.** Expected bad input becomes a structured finding; unexpected exceptions become `PIPELINE_UNEXPECTED` without a traceback or secret in the result.
5. **Bounded work.** Input size and object counts are limited.
6. **Append-only evidence.** Ledger and event models are append-only by specification; events are copied out, never mutated.

## 2. Findings

| ID | Area | Finding | Status | Evidence |
|---|---|---|---|---|
| REL-001 | Exception handling | A malformed design could raise an uncaught exception | **Mitigated** | `run_generation_pipeline` catches `PTGenError` and unexpected exceptions; `tests/test_pipeline.py::test_unexpected_failure_is_contained` |
| REL-002 | Large inputs | Recursive Layer 2 cycle search could hit Python's recursion limit | **Mitigated** | Iterative DFS; 1500-device chain test in `tests/test_reliability.py` |
| REL-003 | Performance | IR semantic validation was quadratic from repeated prefix parsing (14.5 s at 500 devices) | **Mitigated** | Merged interval index + binary search; profile at 250 devices dropped from ~5.2 s to ~0.57 s total. See `performance-benchmark.md` |
| REL-004 | Resource limits | No bounds on IR size or object counts | **Mitigated** | `ptgen.limits.Limits`; `IR_LIMIT_EXCEEDED`; tests |
| REL-005 | Determinism | Dict ordering and generated timestamps could leak into hashes | **Mitigated (IR)** | Canonical JSON with sorted keys; reproducible compile test. Events intentionally carry UUIDs/timestamps and are not part of the IR hash |
| REL-006 | Error codes | Codes follow an uppercase `DOMAIN_REASON` convention but have no central registry | **Partially mitigated** | Codes are stable strings in findings; a registry and lint rule are recommended. Current convention is enforced by review, not by a test |
| REL-007 | Regression protection | No CI pipeline or golden test inventory | **Partially mitigated** | 278 tests across 19 modules; fixtures for IR, topology, commercial and security cases. CI is recommended |
| REL-008 | Retries / idempotency | The pipeline has no job store, retry policy, or persisted idempotency | **Open** | Required for a multi-user product; commercial specs define the contract but no runtime exists |
| REL-009 | Memory | Large valid inputs can still consume memory up to the configured limit | **Partially mitigated** | Limits plus benchmark memory data; deployment must add process memory caps |
| REL-010 | Concurrency | No concurrent job isolation or shared-state model | **Open** | See `production-architecture-review.md` |
| REL-011 | Persistence | No job/artifact store; results are in memory | **Open** | Required for production |
| REL-012 | Observability | Events are in-memory only; no sink, metrics, or tracing | **Partially mitigated** | `ptgen.observability`, schema, and tests; sink is future work |

## 3. Test results

- Command: `python run_tests.py`
- Result: **278 tests, 0 failures, 0 errors, OK**
- Areas: IR, topology, IPv4, VLSM, addressing, VLAN, routing, OSPF, DHCP, NAT, ACL, configuration, all 24 validation rules, requirements, exporter, pipeline, reliability, security, observability, versions, and 10 end-to-end scenarios.

Full breakdown: `docs/test-report.md`.

## 4. Error handling model

- `Finding`: expected diagnostic (code, severity, message, path, details).
- `PTGenError` and subclasses: invalid documents, unsupported versions, impossible operations.
- `PipelineResult`: never raises for bad input; carries errors, events, and stage results.
- Custom `_UniqueKeyLoader` in the knowledge-base QA (not app-core) rejects duplicate YAML keys.

## 5. Scalability note

The benchmark measures 10 to 1000 devices. IR validation is no longer the dominant cost after the interval-index fix. See `performance-benchmark.md` for measured numbers and recommended targets.

## 6. Residual risks

- No retry/idempotency runtime, no persistence, no concurrency isolation.
- No CI regression gate.
- Error-code registry is manual.
- Memory limits depend on the deployment environment.
- The exporter cannot succeed, so no end-to-end file reliability exists.
