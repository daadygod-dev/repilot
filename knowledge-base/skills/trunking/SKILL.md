---
name: packet-tracer-trunking
description: Design and validate 802.1Q trunk links between Packet Tracer switches or router subinterfaces. Use after the VLAN plan exists.
---

# Skill: Trunking

## Objective
Define trunk links with explicit encapsulation, allowed VLANs, and native VLAN policy that match at both ends.

## Required inputs
- VLAN plan from the VLAN design skill.
- Topology links between Layer 2 devices, or router-to-switch links for router-on-a-stick.
- Switch or router catalogue records and compatibility evidence.

## Procedure
1. Identify every link that must carry more than one VLAN.
2. Choose the trunk encapsulation supported by the evidence: `dot1q` is standard; do not assume ISL support.
3. Set the allowed VLAN list explicitly from the VLAN plan. Do not allow all VLANs by default without a policy decision.
4. Set the native VLAN explicitly on both ends; it must match.
5. Verify both endpoints are configured as trunks, not access ports.
6. For router-on-a-stick, create one subinterface per VLAN with 802.1Q encapsulation and a matching VLAN ID.
7. Confirm the device model supports the required trunk commands. Unknown support blocks configuration generation.
8. Record a trunk table: link ID, endpoint interfaces, encapsulation, allowed VLANs, native VLAN, evidence status.

## Rules
- Both ends of a trunk must have compatible encapsulation and native VLAN settings.
- An access port must never appear as a trunk endpoint.
- Native VLAN traffic is untagged; do not describe it as tagged.
- Do not assume a switch supports every trunking command or all VLAN ranges.
- Keep the trunk between switches distinct from a router-on-a-stick subinterface link.

## Output requirements
- Trunk link records with explicit policy fields.
- Router subinterface records where applicable.
- Validation findings for mismatches.
- Compatibility status per endpoint.

## Failure conditions
- Encapsulation mismatch or unsupported encapsulation.
- Native VLAN mismatch.
- Allowed VLAN list references a missing VLAN.
- Trunk endpoint is an access port.
- Evidence for required commands is `unknown`.

## Acceptance tests
- A trunk with matching dot1q and native VLAN passes.
- A native VLAN mismatch fails.
- A trunk carrying a nonexistent VLAN fails.
- An access port used as a trunk endpoint fails.

## References
- `guides/switching/vlan-and-trunking.md`
- `validations/switching/SW-002-trunk-encapsulation-match.md`
- `validations/switching/SW-003-native-vlan-match.md`
