---
name: packet-tracer-topology-design
description: Design a Packet Tracer topology from an approved structured requirements object and the project's device catalogue.
---

# Skill: Topology design

## Objective
Produce a device-and-link graph that can be checked independently and mapped to Packet Tracer objects.

## Preconditions
- Requirements analysis is complete.
- Target Packet Tracer version is set.
- Every selected device has a catalogue record.
- Device and feature compatibility is not `unknown` or `unsupported`.

## Procedure
1. Convert requirements into network segments, sites, roles and trust boundaries.
2. Select devices only from `devices/`.
3. Check required interface types, port counts, module dependencies and link media.
4. Create stable unique IDs for every device, interface, network and link.
5. Define each link's endpoint interface and media type explicitly.
6. Map VLANs and Layer 3 boundaries.
7. Attach an addressing plan; do not allocate addresses ad hoc.
8. Mark all assumptions and unresolved compatibility issues.
9. Return topology JSON conforming to `schemas/topology.schema.json`.

## Rules
- Never invent a Packet Tracer model or interface name.
- Never connect an endpoint to a nonexistent or already occupied interface.
- Never use a feature whose compatibility is `unknown`.
- Do not confuse physical topology with logical VLAN/subnet membership.
- Keep topology design separate from CLI configuration generation.

## Acceptance tests
- All link endpoints reference existing devices and interfaces.
- No interface is used by more links than its catalogue permits.
- Every selected device exists in the catalogue.
- Every requested segment has an explicit Layer 2/Layer 3 design.
