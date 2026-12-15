---
name: packet-tracer-acl
description: Design and validate standard, extended, and named ACLs for a Packet Tracer topology. Use when traffic filtering or NAT match criteria are required.
---

# Skill: ACLs

## Objective
Produce ACLs with explicit intent, correct direction and placement, and deterministic ordering that can be validated independently.

## Required inputs
- Topology, addressing plan, and security requirements.
- Traffic policy: allowed and denied flows, source, destination, protocol, ports.
- Router, multilayer-switch, or security-appliance catalogue records with ACL evidence.

## Procedure
1. Convert each requirement into an explicit flow: source prefix, destination prefix, protocol, port, permit or deny.
2. Choose ACL type: standard (source only), extended (5-tuple), or named.
3. Write rules in deterministic order; remember that the first match wins and there is an implicit deny.
4. Add explicit deny and permit rules for critical flows instead of relying on the implicit deny silently.
5. Choose interface and direction for each ACL application: inbound or outbound.
6. Verify the ACL is applied in the correct direction relative to the traffic path.
7. Distinguish ACLs used for security from ACLs used for NAT matching or route filtering.
8. Test each flow against the ordered rules by hand or with a validator.
9. Check per-device ACL support, wildcard mask support, and named ACL support; unknown support blocks generation.

## Rules
- Do not use a standard ACL where destination matters.
- Do not apply an ACL to the wrong interface or direction.
- Wildcard masks are not subnet masks; validate them explicitly.
- ACL order is semantic: never sort rules alphabetically or by ID without a policy decision.
- An ACL used for NAT must not be reused blindly as a security policy.
- Do not claim traffic is blocked or permitted without a simulation or acceptance test.

## Output requirements
- Flow policy table.
- ACL records: name/number, type, ordered rules, application point, direction, purpose.
- Flow evaluation table: expected permit/deny per flow.
- Compatibility findings.

## Failure conditions
- A required flow is denied by an earlier rule.
- ACL applied in the wrong direction.
- Wildcard mask invalid.
- ACL type unsupported or unknown on the device.
- A deny-all implicit result contradicts the requirements.

## Acceptance tests
- A permitted flow matches an earlier permit rule and passes.
- A flow shadowed by an earlier deny rule is reported.
- Wrong-direction application is detected.
- Standard ACL used for a destination-sensitive policy is rejected.
- Unknown named-ACL support blocks generation.

## References
- `guides/security/acls.md`
- `guides/packet-tracer/device-limitations.md`
- `validations/configuration/CFG-001-configuration-reference-integrity.md`
