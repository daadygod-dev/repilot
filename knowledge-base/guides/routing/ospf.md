# Guide: OSPF

## Scope
Single-area and multi-area OSPF design for Packet Tracer topologies, with evidence rules.

## Documented Packet Tracer support
The official help lists single-area OSPF and multi-area OSPF among supported routing protocols. It does not prove OSPF support on every router or multilayer-switch model, and OSPFv3 is not assumed.

Source: `SRC-PT-HELP-001`.

## Core concepts
- **Router ID**: unique 32-bit identifier per OSPF process.
- **Area**: a logical grouping; non-backbone areas must reach area 0 through an ABR.
- **Adjacency**: requires matching area, network type, hello/dead timers, authentication, and MTU expectations.
- **Cost**: derived from interface bandwidth by default; can be adjusted.
- **Passive interface**: advertises the network without forming adjacencies on host-facing ports.
- **DR/BDR**: election on multi-access segments.

## Design rules
1. One unique router ID per speaker in the domain.
2. One area per interface.
3. Every non-backbone area must have an ABR path to area 0.
4. Network statements must not accidentally include interfaces in the wrong area.
5. Mark edge and host-facing interfaces passive.
6. Keep authentication explicit if required.
7. Do not mix OSPFv2 and OSPFv3 assumptions.
8. Record per-device command support as `unknown` until tested.

## Expected-adjacency record

```yaml
device_a: R1
device_b: R2
link: L1
area: 0
network_type: broadcast
hello: 10
dead: 40
auth: none
expected_state: full
evidence_status: not_tested
```

## Verification expectations
- Design-time: area consistency, unique IDs, matching parameters, expected route table.
- Runtime: neighbor adjacency and route installation, only after a Packet Tracer acceptance test.

## Known limits
Packet Tracer uses a simplified OSPF model. Convergence, LSA behavior, and edge cases may differ from real routers. Do not claim production-equivalent behavior.

## Related
- `skills/ospf/SKILL.md`
- `validations/routing/RT-002-ospf-router-id-unique.md`
- `validations/routing/RT-003-ospf-area-consistency.md`
