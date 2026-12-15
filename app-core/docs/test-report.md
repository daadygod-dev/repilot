# Test report - app-core

- Date: 2026-12-15
- Command: `python run_tests.py`
- Environment: Python 3.15.0, Windows 11, `jsonschema` 4.26.0, `PyYAML` 6.0.3
- Result: **278 tests run, 0 failures, 0 errors, OK**
- Exit code: 0

## Test modules

| Module | Tests | Areas |
|---|---:|---|
| `test_acl.py` | 29 | Address parsing, wildcard heuristics, coverage, shadowing, flow evaluation |
| `test_addressing.py` | 11 | Gateway/static/DHCP allocation, duplicates, overlap, invalid hosts |
| `test_config.py` | 13 | Capability gating, disclosures, completeness, ACL blocking, injection guards, template versions |
| `test_dhcp.py` | 11 | Pool validity, overlap, gateway checks, planning, relay |
| `test_exporter.py` | 7 | Always-refusing exporter, statuses, no file written |
| `test_integration.py` | 4 | End-to-end pipeline and honest blocked states |
| `test_ipv4.py` | 11 | Prefix arithmetic, host ranges, masks, overlap, summarization |
| `test_ir.py` | 21 | IR parsing, schema, version, semantics, assumptions, provider independence |
| `test_nat.py` | 10 | Interface roles, ACL references, pools, overlap |
| `test_observability.py` | 5 | Event schema, IDs, timestamps, redaction, append-only behavior |
| `test_ospf.py` | 11 | Router IDs, area mismatch, ABR path, network statements |
| `test_pipeline.py` | 11 | Stage events, safe failure, reproducibility, redaction, exporter refusal |
| `test_reliability.py` | 14 | Limits, deep JSON, 1500-node chain, determinism, reproducible hashes |
| `test_requirements.py` | 18 | NL subset parsing, device counts, open questions, IR compilation |
| `test_routing.py` | 9 | Next-hop reachability, conflicts, loops, reachability |
| `test_scenarios.py` | 10 | Small office, VLANs, static, OSPF, DHCP, NAT, ACL, wireless, enterprise, invalid requests |
| `test_security.py` | 14 | Path traversal, redaction, YAML safety, forbidden constructs, dependency set |
| `test_topology.py` | 12 | Model building, relationships, components, assignment checks, cycles |
| `test_validation_rules.py` | 27 | Positive and negative coverage for all 24 rules, registry, report |
| `test_versions.py` | 10 | Exact PT versions, family separation, KB version, templates, compatibility assert |
| `test_vlan.py` | 13 | VLAN plan, access ports, trunk encapsulation/native/allowed VLANs |
| `test_vlsm.py` | 7 | VLSM sizing, determinism, exhaustion, duplicate names |
| **Total** | **278** | |

## What these tests prove

- IR documents are parsed, schema-checked, version-checked, semantically checked, and bounded.
- All 24 validation rules execute and have positive and negative cases.
- Network engineering calculations are deterministic and handle invalid input.
- Configuration intents are gated by evidence status; unknown capabilities never emit lines.
- Malformed or injected configuration strings are blocked.
- The exporter never reports success and never writes a file.
- The requirements subset produces schema-valid, provider-independent IR with open questions preserved.
- The pipeline contains unexpected failures and never reports readiness when a stage failed.
- Canonical IR hashing is reproducible.
- Ten realistic scenarios pass their assertions.

## What these tests do not prove

- No Packet Tracer acceptance test was executed.
- No `.pkt` or `.pka` file was generated or opened.
- No device interface or CLI command was verified in Packet Tracer.
- The requirements parser handles only a constrained English subset.
- The exporter is a boundary, not an implementation.
- No multi-user, billing, or concurrency runtime exists.

A passing offline test suite is not evidence of Packet Tracer compatibility or production readiness.

## Knowledge-base structural QA

`knowledge-base/tests/qa/run_kb_checks.py` runs separately. Last executed result: **17/17 check groups pass**. See `knowledge-base/docs/test-report.md`.

## Benchmark

`benchmarks/run_benchmarks.py` is not part of the unit suite. Last results: `docs/performance-benchmark.md`.
