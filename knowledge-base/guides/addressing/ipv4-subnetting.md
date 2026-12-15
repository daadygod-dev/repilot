# Guide: IPv4 subnetting for generated topologies

## Required concepts
- IPv4 address and prefix length;
- network and broadcast addresses;
- usable host capacity;
- subnet overlap;
- default gateway;
- interface-to-subnet membership.

## Generator rules
1. Use Python `ipaddress` as the arithmetic authority in the backend.
2. Keep requested prefixes immutable unless the user approves a change.
3. Check host capacity before assigning addresses.
4. Check every assigned address against its subnet.
5. Check overlap across routed interfaces and VLAN interfaces.
6. Report the exact device/interface involved in each conflict.

## Capacity arithmetic

- total addresses in a prefix: 2^(32 - prefix_length)
- ordinary IPv4 usable hosts: total - 2 (network and broadcast)
- /31 point-to-point links: 2 addresses, special-purpose (RFC 3021)
- /32 host routes: 1 address, not a subnet

Capacity must be checked against required hosts plus infrastructure addresses (gateway, DHCP server, management) before allocation.

## Membership checks

1. Parse the address and prefix with Python `ipaddress`.
2. Reject an address that is not in the intended subnet.
3. Reject network or broadcast addresses for ordinary host interfaces.
4. Do not treat an unassigned interface as a duplicate-address error.
5. Report the exact device/interface for each conflict.

## Non-goals
This guide does not define an organization's preferred address allocation convention. That convention must be configurable and recorded as a policy. See `guides/addressing/addressing-planning.md` for the allocation model.
