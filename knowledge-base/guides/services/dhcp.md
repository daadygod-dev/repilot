# Guide: DHCP

## Scope
DHCP server, relay, and client design for Packet Tracer topologies.

## Documented Packet Tracer support
The official help lists DHCP and DHCPv6 in the TCP/IP protocol set. It does not prove DHCP server support on every device type, nor relay behavior on every router.

Source: `SRC-PT-HELP-001`.

## Components
- **DHCP server**: owns pools and leases.
- **DHCP client**: requests a lease.
- **Relay agent**: forwards requests across a router when the server is on another segment (`ip helper-address`).
- **Pool**: network, mask, default router, DNS, exclusions, lease time.

## Pool record

```yaml
pool_id: DHCP-VLAN10
segment_id: SEG-VLAN10
network: "192.0.2.0"
mask: "255.255.255.0"
gateway: "192.0.2.1"
dns: ["192.0.2.53"]
range: ["192.0.2.100", "192.0.2.200"]
exclusions: ["192.0.2.1-192.0.2.99"]
lease_seconds: null   # only if requirements specify
server_device: SRV1
relay: null
evidence_status: unknown
```

## Rules
1. One pool per Layer 3 segment.
2. Pool range must be inside the segment prefix.
3. Default router must be a usable address inside the segment.
4. Exclude gateways, servers, and switch management addresses from dynamic ranges.
5. Pools must not overlap.
6. Static hosts must fall outside dynamic ranges.
7. A relay requires reachable server addressing from the relay's perspective.
8. Do not invent a lease time; leave it unset until the requirements decide it.
9. Do not assume DHCP snooping or option 82 support.

## Verification
- Design-time: pool arithmetic, exclusions, relay reachability, no overlap.
- Runtime: client receives the expected address, gateway, and DNS; only after a Packet Tracer test.

## Related
- `skills/dhcp/SKILL.md`
- `validations/services/SVC-001-dhcp-pool-overlap.md`
- `validations/services/SVC-002-dhcp-gateway-in-subnet.md`
