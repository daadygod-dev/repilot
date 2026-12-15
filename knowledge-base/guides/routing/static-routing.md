# Guide: Static routing

## Scope
IPv4 and IPv6 static and default routes in a Packet Tracer topology.

## Concepts
- A directly connected route needs no static entry.
- A static route maps a destination prefix to a next hop, an exit interface, or both.
- A default route (`0.0.0.0/0` or `::/0`) is a least-specific route and must not hide missing specifics inside the simulated network.
- Administrative distance decides among sources when multiple routes exist.
- Recursive lookup requires the next hop to be resolvable through another route.

## Design procedure
1. Enumerate required prefixes and reachability pairs.
2. For each router, identify directly connected prefixes.
3. Add specific static routes for remote prefixes.
4. Use a next hop inside a connected subnet, or a directly connected exit interface with documented rationale.
5. Add a default route only at an edge with a defined upstream.
6. Check every next hop resolves.
7. Detect duplicate or conflicting routes to the same prefix.
8. Build the reachability matrix.
9. Check for loops in the static graph.

## Route record

```yaml
device: R1
destination: "198.51.100.0/24"
next_hop: "192.0.2.2"
exit_interface: "G0/0"
admin_distance: 1
purpose: "reach branch LAN"
evidence_status: unknown
```

## Packet Tracer limits
Router CLI support is model-dependent and simplified. Static routing appears in the documented protocol list, but per-device command support is unverified. Never mark a static route as working without a Packet Tracer test.

## Related
- `skills/static-routing/SKILL.md`
- `validations/routing/RT-001-static-route-next-hop.md`
- `docs/unverified-capabilities.md`
