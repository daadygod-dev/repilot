# End-to-end test report

- Date: 2026-12-15
- Test module: `tests/test_scenarios.py` (10 scenario tests)
- Command: `python run_tests.py`
- Result: **278 tests, 0 failures, 0 errors, OK** (scenarios included)
- Interface names in the fixtures are synthetic placeholders, not Packet Tracer model claims.
- No Packet Tracer acceptance test was executed.

## Verification aspects

For each scenario the test checks, where applicable:

1. Requirements parsing (device counts, subnets, open questions).
2. IR correctness (schema, version, semantics via `IrLoader`).
3. Topology consistency (no assignment errors).
4. IP addressing (the relevant `IP-*` rule statuses).
5. Configuration planning (sections and lines produced under a documented-capability test double).
6. Validation output (overall status and specific rule statuses).
7. Error and warning behavior (honest blocking, no false success).

## Results

| # | Scenario | Devices parsed | IR | Topology | Addressing | Config plan | Validation | Error behavior |
|---|---|---:|---|---|---|---|---|---|
| 1 | Small office (router, switch, 2 PCs, VLAN 10) | 4 | Pass | Pass | IP-001/002/003/004 pass | Lines generated | `pass_with_warnings` | Export blocked (`not_authorized`) |
| 2 | Two-department VLANs (switch, 4 PCs, VLAN 10/20) | 5 | Pass | Pass | IP-001/002/003 pass; SW-001 pass | Lines generated | `pass_with_warnings` | Export blocked |
| 3 | Multi-router static routing | 2 | Pass | Pass | IP-002 pass; RT-001 pass | Lines generated | `pass_with_warnings` | Export blocked |
| 4 | OSPF network | 2 | Pass | Pass | RT-002/003 pass | Lines generated | `pass_with_warnings` | Export blocked |
| 5 | DHCP network (router, switch, 2 PCs, server) | 5 | Pass | Pass | SVC-001/002 pass; IP-002 pass | Lines generated | `pass_with_warnings` | Export blocked |
| 6 | NAT/PAT network | 1 | Pass | Pass | SVC-003 pass | Lines generated | `pass_with_warnings` | NAT request preserved as an open question; export blocked |
| 7 | ACL-controlled network | 4 | Pass | Pass | IP-001/002 pass; SW-001 pass | ACL lines generated | `pass_with_warnings` | Export blocked |
| 8 | Wireless office (AP, 2 laptops) | 3 | Pass | Pass | IP-002 pass; SW-004 pass | Lines generated | `pass_with_warnings` | Export blocked |
| 9 | Multi-subnet enterprise (3 routers, 2 switches, 4 PCs) | 9 | Pass | Pass | RT-001 pass; IP-002 pass; TOP-003 pass | Lines generated | `pass_with_warnings` | Export blocked |
| 10 | Invalid/contradictory requests (4 sub-cases) | n/a | Not produced | n/a | n/a | Not produced | n/a | `REQ_CONTRADICTIONS` (overlap, host bits, "no PCs" conflict) and `REQ_NO_DEVICES`; status `failed`; no export |

## Interpretation

- "Pass" means the assertions in the automated test ran and were satisfied. It is not a Packet Tracer verification.
- Every valid scenario ends in `blocked`, because the exporter is not authorized and no export backend exists. `ready_for_export` is false everywhere.
- The invalid scenario confirms safe failure: no IR, no configuration plan, no export attempt, structured errors only.
- Warnings are expected and intentional: every device is `documented` in the test double, never `verified`.

## Not covered

- Opening a generated `.pkt`/`.pka` in Packet Tracer.
- Device CLI acceptance.
- Real packet forwarding.
- Concurrent or multi-user execution.
- Billing or entitlement runtime.

Those belong to later phases and remain blocked by legal authorization and Packet Tracer acceptance infrastructure.
