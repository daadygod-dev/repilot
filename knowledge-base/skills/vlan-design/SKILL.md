---
name: packet-tracer-vlan-design
description: Design VLANs, access ports, and Layer 2 segmentation for a Packet Tracer topology. Use after topology design and before trunking or routing.
---

# Skill: VLAN design

## Objective
Produce a VLAN plan that maps every Layer 2 segment to a VLAN, assigns access ports deterministically, and states how inter-VLAN traffic is handled.

## Required inputs
- Topology object (`schemas/topology.schema.json`).
- Requirements object with user-specified VLAN IDs, names, and segmentation rules.
- Device catalogue records for every switch.
- Target Packet Tracer version.

## Procedure
1. Extract user-specified VLANs first; never renumber them silently.
2. Allocate VLAN IDs for remaining segments from a documented range. Reserve 1 as the default VLAN unless policy says otherwise.
3. Assign a stable name to each VLAN: lowercase, hyphenated, purpose-based.
4. Map each access port to exactly one VLAN.
5. Identify which VLANs need Layer 3 gateways and where they terminate: router-on-a-stick, multilayer switch SVI, or another supported function.
6. Check that each VLAN has at least one gateway if it must communicate off-segment.
7. Ensure a VLAN with endpoints but no bridge domain is reported.
8. Record model/version support status for VLAN and trunk commands; unknown support blocks configuration generation.
9. Emit a VLAN table and an access-port assignment table.

## Rules
- Every access port references an existing VLAN.
- Do not assume every switch model supports the full VLAN command set.
- Do not mix a port's access VLAN and trunk role.
- Keep the native VLAN policy explicit; do not rely on an undocumented default.
- Do not design VLANs that exceed a device's documented capacity.
- Inter-VLAN routing is a separate Layer 3 decision, not a VLAN property.

## Output requirements
- VLAN records: id, name, purpose, subnet reference, gateway reference, device scope.
- Access-port records: device, interface, VLAN ID.
- Trunk requirements handed to the trunking skill.
- Compatibility findings for each switch model.

## Failure conditions
- Duplicate VLAN ID with different purpose.
- Access port references a missing VLAN.
- Required VLAN count exceeds a device limit.
- Inter-VLAN routing requested but no supported Layer 3 function is evidenced.

## Acceptance tests
- User-specified VLAN IDs are preserved exactly.
- Every access port resolves to one VLAN.
- A VLAN with no gateway is flagged when off-segment traffic is required.
- Unknown switch VLAN support blocks generation.

## References
- `guides/switching/vlan-and-trunking.md`
- `validations/switching/SW-001-access-port-vlan.md`
- `validations/topology/TOP-004-segment-vlan-reference.md`
