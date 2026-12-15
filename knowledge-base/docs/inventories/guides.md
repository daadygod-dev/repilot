# Technical guides inventory

Status: 14 guides. Packet Tracer-specific statements are limited to what the official help documents; everything else is marked unknown or not tested.

| # | Guide | Path | Covers |
|---|---|---|---|
| 1 | IPv4 subnetting | `guides/addressing/ipv4-subnetting.md` | Prefix arithmetic, capacity, membership checks |
| 2 | Addressing planning | `guides/addressing/addressing-planning.md` | Gateways, static ranges, DHCP ranges, allocation policy |
| 3 | Simulator model and limitations | `guides/packet-tracer/simulator-model-and-limitations.md` | Medium-fidelity model, documented protocol list, modeling limits, device-count limit |
| 4 | Device limitations | `guides/packet-tracer/device-limitations.md` | Per-device evidence requirements and catalogue policy |
| 5 | VLAN and trunking | `guides/switching/vlan-and-trunking.md` | VLANs, access ports, trunks, documented switching support |
| 6 | Switching, STP, port security | `guides/switching/stp-and-port-security.md` | Loops, spanning-tree caveats, port security records |
| 7 | Static routing | `guides/routing/static-routing.md` | Route records, reachability, loops |
| 8 | OSPF | `guides/routing/ospf.md` | Areas, router IDs, adjacency parameters |
| 9 | DHCP | `guides/services/dhcp.md` | Pools, exclusions, relay, leases |
| 10 | NAT and PAT | `guides/services/nat-pat.md` | Address roles, translation types, budgets |
| 11 | ACLs | `guides/security/acls.md` | Semantics, ordering, direction, wildcard masks |
| 12 | Wireless | `guides/wireless/wireless.md` | SSIDs, security, association, simulation limits |
| 13 | File formats | `guides/file-formats/pkt-and-pka.md` | Documented `.pkt`/`.pka`/`.pkz` facts and unknowns |
| 14 | Version compatibility | `guides/compatibility/version-compatibility.md` | Exact-version policy, documented backward/forward behavior |

## Coverage against the product requirement

Packet Tracer behavior, device limitations, subnetting, addressing, switching, routing, network services, wireless, file formats, and version compatibility are covered.

## Evidence caveat

Guides are engineering references, not proof of Packet Tracer behavior. Per-device claims require catalogue evidence and tests.
