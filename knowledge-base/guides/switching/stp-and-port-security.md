# Guide: Switching, STP, and port security

## Scope
Layer 2 switching concepts, loop prevention, and access-port hardening in Packet Tracer.

## Documented Packet Tracer behavior
- Switching support includes VLANs, 802.1Q, trunking, VTP, DTP, STP, RSTP, multilayer switching, EtherChannel, LACP, PAgP, and IP CEF.
- STP, RSTP, and multilayer switching are marked with substantial modeling limitations in the official help.
- Switch IOS is a simplified model, not a full Cisco IOS implementation.

Sources: `SRC-PT-HELP-001`, `SRC-PT-FAQ-001`.

## Design rules

1. Every access port belongs to exactly one VLAN.
2. Every trunk has explicit encapsulation, allowed VLANs, and native VLAN.
3. Both ends of a trunk must agree on encapsulation and native VLAN.
4. Redundant Layer 2 paths require a loop-prevention strategy. Do not assume the spanning-tree variant or timers of a given model; record evidence.
5. EtherChannel, LACP, and PAgP are model-dependent; verify per device before use.
6. Do not assume VTP is safe. Prefer transparent or off mode unless a deliberate VTP domain design is required.
7. Port security, if used, needs an explicit maximum MAC count, violation action, and address-learning policy.

## Port security record

```yaml
device: SW1
interface: Fa0/1
enabled: true
max_mac: 1
violation: restrict
sticky: false
evidence_status: unknown
test_ids: []
```

## Loop-risk analysis
Model the Layer 2 graph per VLAN. A cycle in the active topology is a risk unless a loop-prevention mechanism is evidenced. Report the cycle path and the VLANs it affects.

## Generator implications
- Unknown STP or port-security support blocks automatic configuration.
- A successful ping is not proof of a correct spanning-tree topology.
- Do not claim convergence behavior without a simulation test.

## Related
- `skills/vlan-design/SKILL.md`
- `skills/trunking/SKILL.md`
- `guides/switching/vlan-and-trunking.md`
- `validations/switching/SW-004-switching-loop-risk.md`
