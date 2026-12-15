# Unverified capabilities

Every item below lacks executed Packet Tracer evidence. Statuses use the project vocabulary. This register must shrink only when a reproducible test is recorded.

## Versions and outputs

| Capability | Status | Evidence needed |
|---|---|---|
| Packet Tracer 8.2.2 overall support | `not_tested` | Full compatibility test plan run on 8.2.2 |
| Packet Tracer 9.0.0 overall support | `not_tested` | Full compatibility test plan run on 9.0.0 |
| Packet Tracer 9.0.1 overall support | `not_tested` | Full compatibility test plan run on 9.0.1 |
| `.pkt` open/save/reopen round trip | `not_tested` | File artifact plus reopen evidence per version |
| `.pka` activity open, scoring, reset | `not_tested` | Activity artifact plus assessment evidence per version |
| `.pkt` serializer/export implementation | `not_tested` | Not implemented; separate engineering milestone |
| `.pka` serializer/export implementation | `not_tested` | Not implemented; separate engineering milestone |

## Device catalogue

All 13 catalogue records have documented category presence only. Exact model names, interface inventory, slots, modules, and feature support are `unknown` until inspected in a specific Packet Tracer release.

- Routers
- Switches
- Multilayer switches
- Hubs
- Bridges
- PCs (desktop hosts)
- Laptops
- Servers
- Wireless access points
- Wireless routers
- Clouds
- DSL/cable modems
- ASA security appliances

## CLI and feature behaviour

| Area | Status | Notes |
|---|---|---|
| VLAN and access-port configuration | `unknown` | Command support per switch model unverified |
| 802.1Q trunking | `unknown` | Both-ends behaviour unverified |
| STP / RSTP | `unknown` | Official help marks substantial modeling limitations |
| Static routing | `unknown` | Router model CLI unverified |
| OSPF (single and multi-area) | `unknown` | Listed in help; per-device support unverified |
| DHCP server/client/relay | `unknown` | Service scope unverified |
| NAT/PAT | `unknown` | Interface roles unverified |
| Standard/extended/named ACLs | `unknown` | Placement and direction unverified |
| Wireless (802.11 a/b/g/n) | `unknown` | Official help marks substantial modeling limitations |
| IPv6 | `unknown` | Official help marks substantial modeling limitations |
| Inter-VLAN routing | `unknown` | Router-on-a-stick and multilayer switching unverified |

## Commercial logic

The credit accounting, reservation, idempotency, ledger, reset, refund, and entitlement rules are **specified** in `commercial/` with JSON Schemas and test cases. They are **not implemented or executed** in this knowledge base. Test case files are specifications, not passing runtime tests.

## What is verified

Nothing in this knowledge base is `verified`. A capability may become `verified` only with a recorded Packet Tracer version, OS, device model, steps, expected and actual results, and an evidence artifact.

## Phase 2 additions (2026-12-15)

- Packet Tracer 9.0.1 ships a documented model inventory (16 routers, 9 switches, end devices, wireless, security, WAN). The model names are `documented`; every interface, module, CLI command, and feature behavior remains `unknown` or `not_tested`.
- Packet Tracer 9.0.0 and 9.0.1 help trees differ (14 files only in 9.0.1; 259 differing). 9.0.1 evidence is not applied to 9.0.0.
- No Packet Tracer 8.x inventory exists. All 8.x capabilities remain `unknown`/`not_tested`.
- The official Packet Tracer Extensions API (IPC) is documented, including `fileSaveAs`/`fileSaveToBytes` and `ActivityFile`. No ExApp was built or executed, so `.pkt` generation is not demonstrated.
- The API reference states that IPC-controlled Activity Wizard creation is not supported. Full `.pka` generation through IPC is therefore unverified and likely limited.
- Third-party offline `.pkt`/`.pka` codecs exist but are reverse-engineered; they are not accepted for commercial use without legal clearance.
