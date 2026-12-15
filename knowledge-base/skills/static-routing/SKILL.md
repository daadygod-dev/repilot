---
name: packet-tracer-static-routing
description: Design and validate IPv4/IPv6 static and default routes for a Packet Tracer topology. Use when the requirements call for static routing.
---

# Skill: Static routing

## Objective
Produce a complete, loop-free static routing plan whose next hops are reachable and whose prefixes do not conflict.

## Required inputs
- Topology and addressing plan.
- Routing requirements: which prefixes must be reachable from which devices, and default-route policy.
- Router catalogue records and compatibility evidence for the target Packet Tracer version.

## Procedure
1. List every routed prefix and the devices that must reach it.
2. Prefer directly connected routes; add static routes only for remote prefixes.
3. Choose next-hop style: exit interface, next-hop address, or both. Require a documented rationale.
4. For each static route: destination prefix, mask, next hop, administrative distance, owner device, and purpose.
5. Verify the next-hop address belongs to a directly connected subnet or is otherwise resolvable.
6. Add one default route only where the requirements define an upstream or edge path.
7. Detect conflicting or duplicate routes to the same prefix with different next hops.
8. Build a reachability matrix: source device to destination prefix.
9. Check for routing loops in the static graph.
10. Confirm command support for the router model; unknown support blocks generation.

## Rules
- Never use a next-hop address outside all connected subnets unless recursive lookup is explicitly designed and validated.
- Do not use a default route to hide missing specific routes inside the simulated network.
- Do not mix IPv4 and IPv6 semantics.
- Keep administrative distance explicit when multiple sources exist.
- Do not claim connectivity without a simulation or Packet Tracer acceptance test.

## Output requirements
- Route records per device.
- Reachability matrix.
- Loop analysis.
- Compatibility findings.
- Open questions for unreachable required prefixes.

## Failure conditions
- Required prefix has no route.
- Next hop is unreachable.
- Static loop exists.
- Conflicting route policy is unresolved.
- Router command support is unknown.

## Acceptance tests
- A route with a reachable next hop passes.
- A route with a next hop outside every connected subnet fails.
- A two-router loop is detected.
- A missing route for a required prefix is reported, not silently defaulted.

## References
- `guides/routing/static-routing.md`
- `validations/routing/RT-001-static-route-next-hop.md`
- `validations/addressing/IP-003-overlapping-subnets.md`
