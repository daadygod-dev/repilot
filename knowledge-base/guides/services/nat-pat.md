# Guide: NAT and PAT

## Scope
Static NAT, dynamic NAT, and PAT/overload for Packet Tracer topologies.

## Documented Packet Tracer support
The official help lists NAT (static, dynamic, inside/outside, and overload) and NATv6. It does not prove NAT support on every router, multilayer switch, or security appliance.

Source: `SRC-PT-HELP-001`.

## Terms
- **Inside local**: private address of an inside host.
- **Inside global**: public address representing the inside host.
- **Outside global**: public address of an outside host.
- **Outside local**: outside host as seen from inside (often equal to outside global).
- **PAT/overload**: many inside hosts share one public address using port translation.

## Design rules
1. Label each participating interface `inside` or `outside` exactly once.
2. Match inside traffic with a precise ACL or prefix list.
3. Choose static, dynamic, or overload explicitly.
4. Verify the public address budget.
5. Define return routing.
6. Do not overlap inside and outside address space without an explicit design.
7. Keep NAT match ACLs separate from security ACLs.
8. Do not claim NAT is a firewall.

## Example record

```yaml
device: R1
inside_interfaces: ["G0/0"]
outside_interfaces: ["G0/1"]
type: overload
match_acl: NAT-INSIDE
public_pool: ["198.51.100.2"]
static_mappings: []
evidence_status: unknown
```

## Verification
- Design-time: interface roles, match set, pool budget, overlap.
- Runtime: inside host reaches outside host and the translation table shows the expected entry; only after a Packet Tracer test.

## Related
- `skills/nat-pat/SKILL.md`
- `validations/services/SVC-003-nat-interface-roles.md`
