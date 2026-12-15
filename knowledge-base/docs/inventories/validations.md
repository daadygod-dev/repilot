# Validation inventory

Status: 24 rules. All have positive and negative test case specifications. Five have reference validators executed by the QA runner against fixtures (`IP-001`, `IP-003`, `TOP-001`, `TOP-003`, `TOP-004`). The remaining 19 are specifications awaiting backend implementation. No rule has been tested in Packet Tracer.

| Rule | File | Severity | Reference-executed |
|---|---|---|---|
| IP-001 | `validations/addressing/IP-001-duplicate-ip.md` | error | Yes (ip-001 fixture) |
| IP-002 | `validations/addressing/IP-002-subnet-membership.md` | error | No |
| IP-003 | `validations/addressing/IP-003-overlapping-subnets.md` | error | Yes (topology fixtures) |
| IP-004 | `validations/addressing/IP-004-gateway-in-subnet.md` | error | No |
| TOP-001 | `validations/topology/TOP-001-link-endpoints-exist.md` | error | Yes (topology fixtures) |
| TOP-002 | `validations/topology/TOP-002-interface-capacity.md` | error | No |
| TOP-003 | `validations/topology/TOP-003-unique-identifiers.md` | error | Yes (topology fixtures) |
| TOP-004 | `validations/topology/TOP-004-segment-vlan-reference.md` | error | Yes (topology fixtures) |
| SW-001 | `validations/switching/SW-001-access-port-vlan.md` | error | No |
| SW-002 | `validations/switching/SW-002-trunk-encapsulation-match.md` | error | No |
| SW-003 | `validations/switching/SW-003-native-vlan-match.md` | error | No |
| SW-004 | `validations/switching/SW-004-switching-loop-risk.md` | warning/error | No |
| RT-001 | `validations/routing/RT-001-static-route-next-hop.md` | error | No |
| RT-002 | `validations/routing/RT-002-ospf-router-id-unique.md` | error | No |
| RT-003 | `validations/routing/RT-003-ospf-area-consistency.md` | error | No |
| SVC-001 | `validations/services/SVC-001-dhcp-pool-overlap.md` | error | No |
| SVC-002 | `validations/services/SVC-002-dhcp-gateway-in-subnet.md` | error | No |
| SVC-003 | `validations/services/SVC-003-nat-interface-roles.md` | error | No |
| DEV-001 | `validations/device-capability/DEV-001-device-evidence-status.md` | error | No |
| IF-001 | `validations/interface/IF-001-interface-exists.md` | error | No |
| CFG-001 | `validations/configuration/CFG-001-configuration-reference-integrity.md` | error | No |
| OUT-001 | `validations/output-file/OUT-001-pkt-entitlement.md` | error | No |
| OUT-002 | `validations/output-file/OUT-002-pka-entitlement.md` | error | No |
| OUT-003 | `validations/output-file/OUT-003-target-version-declared.md` | error | No |

## Coverage against the product requirement

Topology, addressing, switching, routing, services, device capabilities, interface compatibility, configurations, and output-file constraints are covered.

## Test cases

`tests/validation-test-cases.yaml` contains 48 cases (one positive and one negative per rule). A declared case is not a passing test.
