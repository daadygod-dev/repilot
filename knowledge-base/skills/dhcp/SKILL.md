---
name: packet-tracer-dhcp
description: Design DHCP pools, exclusions, relay, and client configuration for a Packet Tracer topology. Use when the requirements include automatic IPv4 addressing.
---

# Skill: DHCP

## Objective
Produce a DHCP plan whose pools match the addressing plan, whose gateways are valid, and whose server placement and relay path are explicit.

## Required inputs
- Addressing plan and VLAN/gateway plan.
- Requirements: which segments use DHCP, static exclusions, lease policy, DNS domain, relay needs.
- Device catalogue records for servers, routers, switches, or dedicated DHCP-capable devices.

## Procedure
1. Identify every Layer 3 segment that uses DHCP and its subnet, mask, gateway, and DNS server.
2. Choose the DHCP server location: dedicated server, router, multilayer switch, or wireless router, based only on evidenced support.
3. Create one pool per segment with a stable name.
4. Set network, mask, default router, DNS server, and excluded ranges explicitly.
5. Exclude infrastructure addresses: gateways, server addresses, switch management, and static hosts.
6. If the server is not on the segment and the device is not a DHCP-capable router, define a relay (`ip helper-address`) and validate its reachability.
7. Ensure pools do not overlap and do not include addresses outside their subnet.
8. Define client behavior: DHCP or static, and how a client receives a lease.
9. Record lease-time and renewal policy only if the requirements provide it; otherwise mark it as an assumption.
10. Check command support per device; unknown support blocks generation.

## Rules
- A pool's default router must be a usable host address inside the pool's subnet.
- Do not assign the gateway, network, or broadcast address as a lease.
- Do not create overlapping pools.
- Do not assume every Packet Tracer server or router offers DHCP; verify in the catalogue.
- Do not assume relay works without evidence.
- Static address requirements override DHCP ranges.

## Output requirements
- Pool records: name, segment, network, mask, gateway, DNS, exclusions, lease time.
- Server placement and relay path.
- Client assignment table.
- Compatibility findings.

## Failure conditions
- Pool overlaps another pool or a static range.
- Gateway outside the pool subnet.
- DHCP requested but no evidenced server role.
- Relay required but no evidenced relay support.
- Missing DNS policy when the requirements demand one.

## Acceptance tests
- A pool matching its segment passes.
- Overlapping pools fail.
- A gateway outside the subnet fails.
- A static server address inside a dynamic range fails.
- Unknown DHCP support on the selected server blocks generation.

## References
- `guides/services/dhcp.md`
- `validations/services/SVC-001-dhcp-pool-overlap.md`
- `validations/services/SVC-002-dhcp-gateway-in-subnet.md`
