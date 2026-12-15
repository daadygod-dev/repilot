# Production readiness assessment

- Date: 2026-12-15
- Product: offline engineering core for a commercial Packet Tracer generator
- Version: app-core 0.1.0, knowledge base 0.5.0
- Verdict: **NOT production-ready.** The offline core is a credible foundation; the commercial platform does not exist yet.

## 1. Why this verdict

Passing tests prove the offline logic works under test, not that the product is safe, compatible, or commercially usable.

What exists:

- A deterministic offline pipeline: requirements subset -> IR -> topology -> network plans -> configuration plan -> 24-rule validation -> refusing exporter boundary.
- 278 passing automated tests.
- 17/17 passing knowledge-base structural QA checks.
- A scalability benchmark from 10 to 1000 devices.

What does not exist:

- Any demonstrated `.pkt`/`.pka` generation.
- Any Packet Tracer acceptance test.
- Any verified device interface or CLI command.
- Authentication, tenancy, concurrency, persistence, billing runtime.
- Cisco commercial authorization.

## 2. Evidence executed

| Evidence | Command | Result |
|---|---|---|
| Offline core tests | `python run_tests.py` | 278 tests, 0 failures, 0 errors, OK |
| Knowledge-base QA | `python tests/qa/run_kb_checks.py` | 17/17 check groups pass |
| Benchmark | `python benchmarks/run_benchmarks.py ...` | 1000-device offline stage sum ~6.07 s; see `performance-benchmark.md` |
| Packet Tracer acceptance | not executable without an artifact and GUI workflow | **None** |

## 3. Readiness matrix

Levels: **Not started** < **Foundation** < **Offline-ready** < **Production-ready**.

| Area | Level | Basis | Remaining work |
|---|---|---|---|
| Requirements handling | Foundation | Deterministic subset parser, contradiction detection, open questions, limits | LLM-independent provider port, clarification loop, more grammar |
| IR and versioning | Offline-ready | Schema, semantic checks, version gate, limits, canonical hash | IR minor-version policy, KB version in job metadata |
| Topology engine | Offline-ready | Models, relationships, assignment checks, iterative cycle detection | Exact interface inventory from Packet Tracer |
| Network engineering | Offline-ready | IPv4, VLSM, allocation, VLAN, routing, OSPF, DHCP, NAT, ACL | IPv6 policy, more ACL/NAT integration |
| Configuration planning | Foundation | Capability gating, disclosures, completeness, injection guards | Real per-model command evidence; template versioning is minimal |
| Validation engine | Offline-ready | All 24 rules implemented and tested | Evidence-dependent rules need real catalogue data |
| Exporter | **Blocked** | Boundary refuses to write | Cisco authorization, IPC proof of concept, acceptance tests |
| Packet Tracer acceptance | **Not started** | No artifact | GUI harness, exact versions, evidence records |
| Commercial/billing | Foundation | Specs, schemas, test cases | Runtime reservation/ledger/reset/refund service |
| Multi-user platform | **Not started** | Library only | API, auth, tenancy, queue, artifact store |
| Security | Foundation | Limits, safe YAML, redaction, path guard, injection guards | AuthZ, tenant isolation, dependency scanning, deployment hardening |
| Observability | Foundation | Event model, schema, redaction, pipeline events | Durable sinks, metrics, tracing, retention |
| Performance | Offline-ready | 1000 devices ~6.1 s stage sum, <= 5.9 MiB peak stage | CI thresholds; pairwise-rule optimization |
| Legal | **Blocked** | SEULA; no written authorization | Cisco authorization/partnership |

## 4. Top blockers (ranked)

1. **No Cisco authorization** for commercial Packet Tracer generation or deployment.
2. **No demonstrated file generation.** The official IPC path is documented but no ExApp proof of concept exists; full `.pka` authoring is not exposed through IPC.
3. **No acceptance testing.** No `.pkt`/`.pka` has been opened in Packet Tracer.
4. **No device capability evidence.** Interface names and CLI support per model are unknown.
5. **No multi-user platform.** No auth, tenancy, queue, persistence, or billing runtime.
6. **8.x is unverified** and even 9.0.0 differs from 9.0.1 in its help content.

## 5. Strengths to build on

- The IR is provider-independent and schema-enforced.
- Fail-closed capability gating prevents invented device support.
- The exporter cannot bypass licensing.
- Structured findings, redaction, and bounded inputs are tested.
- The offline pipeline is fast enough for interactive use at realistic sizes.

## 6. Recommended next phase

**Phase 5 - Service and trust boundary** (can start now) in parallel with the legal gate:

1. Build the multi-tenant API skeleton with authentication and authorization.
2. Implement the credit/entitlement runtime (reservation, idempotency, ledger, reset, refunds) against the existing schemas.
3. Add durable job storage, queue, and artifact metadata (no PT export yet).
4. Wire observability sinks and CI with security scanning.
5. Keep the Packet Tracer exporter blocked until Cisco authorization and an IPC proof of concept are in place.

Packet Tracer acceptance work (device capture, `.pkt`/`.pka` proof of concept) should follow legal clearance and requires GUI access to the installed 9.0.x releases.

## 7. Explicit non-claims

- Not production-ready.
- Not Packet Tracer compatible in any verified way.
- Not legally cleared for commercial use.
- No `.pkt`/`.pka` file has been produced.
