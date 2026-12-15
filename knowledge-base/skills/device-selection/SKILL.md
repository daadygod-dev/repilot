---
name: packet-tracer-device-selection
description: Select Packet Tracer devices that satisfy a requirements object using only catalogue records with sufficient evidence. Use after requirements analysis and before topology design.
---

# Skill: Device selection

## Objective
Choose the smallest set of Packet Tracer device models that satisfies the required roles, interfaces, media, and features without relying on unverified capabilities.

## Required inputs
- Approved requirements object (`schemas/network-request.schema.json`).
- Target Packet Tracer version.
- Device catalogue records from `devices/`.
- Compatibility evidence from `compatibility/`.

## Procedure
1. Derive required device roles: router, switch, multilayer switch, access point, wireless router, server, PC, laptop, modem, security appliance, cloud, hub, or bridge.
2. For each role, list required interfaces, media, port counts, modules, and protocols.
3. Query the catalogue for candidate records matching the target Packet Tracer version.
4. Require `compatibility_status` of `verified` or `documented` for every hard requirement. `unknown`, `not_tested`, and `unsupported` disqualify a candidate for automatic generation.
5. Prefer the model with the fewest unused interfaces and the strongest evidence.
6. Record one backup candidate per critical role when an equally evidenced alternative exists.
7. Emit a selection table: role, device_id, model, evidence status, source IDs, test IDs, and unresolved risks.
8. If no candidate qualifies, stop and report the missing capability instead of guessing.

## Rules
- Never invent a Packet Tracer model name or interface name.
- Never assume a real Cisco product specification applies to the Packet Tracer model.
- Never select a device because it is popular; select it because its catalogue record supports the need.
- Do not silently downgrade a requirement to fit an available device.
- Keep device selection separate from topology placement.

## Output requirements
- Valid JSON selection report with stable device IDs.
- Every selected device references an existing catalogue record and source IDs.
- Every unresolved requirement appears in an open-questions list.

## Failure conditions
- Required role has no catalogue record.
- Required interface or feature is `unknown`, `not_tested`, or `unsupported`.
- Target Packet Tracer version is unset.
- Requirements object is missing or unapproved.

## Acceptance tests
- A role with only an `unknown` device is blocked, not filled.
- An exact interface count requirement rejects a device with fewer interfaces.
- A selected device's evidence status and source IDs appear in the report.
- No model name appears in the output that is absent from the catalogue.

## References
- `guides/packet-tracer/device-limitations.md`
- `validations/device-capability/DEV-001-device-evidence-status.md`
- `validations/interface/IF-001-interface-exists.md`
- `compatibility/version-matrix.yaml`
