# Guide: Addressing planning

## Purpose
Turn a topology's segments into a complete IPv4 addressing plan with gateways, static ranges, DHCP ranges, and infrastructure addresses.

## Inputs
- Topology segments and VLANs.
- User-supplied networks, prefixes, and exclusions.
- Host capacity requirements per segment.
- DHCP and static-host policy.

## Allocation model

For each Layer 3 segment record:

```yaml
segment_id: SEG-...
purpose: "staff-vlan-10"
vlan_id: 10
ipv4_prefix: "192.0.2.0/24"
gateway: "192.0.2.1"
infrastructure: ["192.0.2.1", "192.0.2.2"]
dhcp_range: ["192.0.2.100", "192.0.2.200"]
static_hosts: ["192.0.2.10"]
exclusions: []
allocation_policy: "gateway-first-host; infrastructure low; DHCP high"
```

## Rules

1. Preserve user-supplied prefixes exactly unless the user approves a change.
2. Use Python's `ipaddress` module as the arithmetic authority in implementation; this guide is not an arithmetic shortcut.
3. Verify host capacity before assigning.
4. Never assign the network or broadcast address to an ordinary IPv4 host.
5. Keep one gateway per segment unless a redundancy design is explicitly required and supported.
6. Do not overlap prefixes between routed segments.
7. Do not overlap DHCP ranges with static infrastructure addresses.
8. Reserve the gateway and infrastructure addresses before dynamic pools.
9. Record the allocation policy; do not hard-code a private convention as universal.
10. Treat management addresses, loopbacks, and point-to-point /31 or /30 links as distinct segment types.

## Capacity check

For a prefix length `p`:
- total addresses = 2^(32-p)
- usable IPv4 host addresses = total - 2 (network and broadcast), except /31 and /32 special cases.
- usable addresses must be at least the number of required hosts plus infrastructure.

## Overlap and membership checks
- Every interface address must belong to its configured prefix.
- Every pair of subnets must be disjoint.
- Every DHCP range must be inside its segment and exclude infrastructure.

## Evidence and limits
Address arithmetic is general networking knowledge and is testable deterministically. Packet Tracer's handling of gateway configuration, DHCP ranges, and interface addressing remains `unknown` until tested per device and version.

## Related
- `skills/ip-addressing/SKILL.md`
- `guides/addressing/ipv4-subnetting.md`
- `validations/addressing/IP-002-subnet-membership.md`
- `validations/addressing/IP-003-overlapping-subnets.md`
- `validations/addressing/IP-004-gateway-in-subnet.md`
