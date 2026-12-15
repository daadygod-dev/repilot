---
name: packet-tracer-ospf
description: Design, validate, and explain OSPF (single-area or multi-area) for a Packet Tracer topology. Use when dynamic routing with OSPF is requested.
---

# Skill: OSPF

## Objective
Produce a consistent OSPF design with unique router IDs, explicit areas, matching network statements, and no assumptions about per-device Packet Tracer support.

## Required inputs
- Topology, addressing plan, and routing requirements.
- OSPF parameters: process ID, areas, router IDs, passive interfaces, authentication policy if required.
- Router and multilayer-switch catalogue records with OSPF evidence.

## Procedure
1. Confirm OSPF is required and allowed by the target Packet Tracer version evidence.
2. Assign one unique router ID per OSPF speaker, preferably a stable loopback address or explicit 32-bit ID.
3. Define areas: backbone area 0 plus any user-requested areas. Every non-backbone area must connect to area 0 through an ABR design.
4. Map each participating interface to exactly one area.
5. Write network statements or interface-level `ip ospf` configuration that exactly cover intended interfaces, not accidental ranges.
6. Mark edge and host-facing interfaces passive.
7. Define authentication only if the requirements demand it and the device evidence supports it.
8. Verify every adjacency has matching area, network type, hello/dead timers, and authentication.
9. Build expected routes per device and a failover expectation.
10. Record command support per device; unknown support blocks generation.

## Rules
- Never claim an adjacency forms without a Packet Tracer test.
- Do not place the same interface in two areas.
- Do not assume multi-area OSPF works on a model that is only documented for single-area.
- Do not assume OSPFv3 or IPv6 OSPF support; verify separately.
- Router IDs must be unique in the OSPF domain.

## Output requirements
- OSPF process records per device: router ID, areas, networks, passive interfaces.
- Expected adjacency table.
- Expected route table.
- Compatibility findings and open questions.

## Failure conditions
- Duplicate router ID.
- Interface assigned to multiple areas.
- Area without a path to area 0.
- Required OSPF command unsupported or unknown.
- Authentication mismatch.

## Acceptance tests
- Two routers in the same area with matching parameters pass design checks.
- Duplicate router IDs fail.
- An interface in two areas fails.
- A non-backbone area without an ABR path is flagged.
- Unknown OSPF support on a device blocks generation.

## References
- `guides/routing/ospf.md`
- `validations/routing/RT-002-ospf-router-id-unique.md`
- `validations/routing/RT-003-ospf-area-consistency.md`
