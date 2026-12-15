---
name: packet-tracer-nat-pat
description: Design and validate static NAT, dynamic NAT, and PAT/overload for a Packet Tracer topology. Use when private-to-public translation is required.
---

# Skill: NAT/PAT

## Objective
Produce a NAT plan with explicit inside/outside roles, unambiguous translation rules, and a verified address budget.

## Required inputs
- Topology and addressing plan, including private and public addressing.
- Requirements: which hosts or subnets are translated, static mappings, PAT or dynamic pool, and direction.
- Router or security-appliance catalogue records with NAT evidence.

## Procedure
1. Identify the inside network, outside network, and any DMZ.
2. Label every participating interface as `inside`, `outside`, or neither.
3. Choose the translation type per requirement: static NAT, dynamic NAT with a pool, or PAT/overload.
4. Define ACLs or match criteria that select inside traffic exactly; avoid overmatching.
5. Define the public address pool or single overload address.
6. For static NAT, define one-to-one inside/outside pairs.
7. Verify the public address budget is sufficient for the chosen type.
8. Define return-path expectations and any static routes needed.
9. Check that inside and outside interfaces are not both configured with the same role.
10. Record per-device command support; unknown support blocks generation.

## Rules
- Never translate the outside interface's own address incorrectly.
- Do not use an ACL that matches the NAT traffic itself in a loop.
- Do not assume PAT works on every router or firewall model.
- Do not mix overlapping inside and outside subnets without an explicit design.
- NAT is not a security control by itself; record the firewall/ACL requirements separately.

## Output requirements
- Interface role table.
- Translation rules: type, match, inside address, outside address, pool, port overload.
- Address budget calculation.
- Return-path and routing requirements.
- Compatibility findings.

## Failure conditions
- Inside/outside roles missing or contradictory.
- Overlapping inside and outside address space with no design.
- Pool exhaustion.
- NAT requested but no evidenced support.
- Matching ACL is absent or too broad.

## Acceptance tests
- A PAT design with one public address and many inside hosts passes budget checks.
- A static NAT missing one side fails.
- The same interface labeled inside and outside fails.
- Overlapping inside/outside subnets is flagged.
- Unknown NAT support on the chosen device blocks generation.

## References
- `guides/services/nat-pat.md`
- `validations/services/SVC-003-nat-interface-roles.md`
- `guides/addressing/addressing-planning.md`
