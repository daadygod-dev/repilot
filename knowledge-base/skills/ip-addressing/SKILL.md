---
name: packet-tracer-ip-addressing
description: Create IPv4/IPv6 addressing plans for approved Packet Tracer topologies and explain subnet allocation.
---

# Skill: IP addressing

## Objective
Generate a consistent, non-overlapping addressing plan tied to topology interfaces and VLANs.

## Procedure
1. Identify each distinct Layer 3 subnet and its required host capacity.
2. Respect user-supplied network ranges and exclusions.
3. Use standard subnet arithmetic; application code must verify calculations with Python's `ipaddress` module.
4. Assign gateway, infrastructure and endpoint addresses according to a documented allocation policy.
5. Ensure each interface address belongs to its configured prefix.
6. Detect overlapping prefixes, duplicate addresses and invalid network/broadcast assignments.
7. Return the plan with subnet purpose, prefix, gateway and interface assignments.

## Rules
- Never silently change a user-provided prefix.
- Do not assign network or broadcast addresses to ordinary IPv4 hosts.
- Do not assign the same address to two active interfaces in the same routing domain.
- Do not assume DHCP pools or static addresses; follow the requirements.
- IPv6 must use a separately specified allocation policy.

## Acceptance tests
- Non-overlapping subnet plans pass.
- Overlapping prefixes fail.
- Duplicate interface addresses fail.
- Unassigned interfaces are not treated as duplicate-address errors.
- Insufficient host capacity is reported before configuration generation.
