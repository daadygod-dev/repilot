# Knowledge-base audit

Audit of the artifacts found in the three supplied archives before consolidation, plus the state after merging. Status vocabulary: `complete`, `partial`, `missing`, `conflicting`, `unverified`.

- Audit date: 2026-12-15
- Inputs: `packet-tracer-knowledge-base-v0.1.zip`, `packet-tracer-knowledge-base-v0.3.zip` (internal root `packet-tracer-knowledge-base-v0.2`), `packet-tracer-knowledge-base-opencode-starter.zip`
- Archives preserved in: `archives/`

## Relationship between the supplied versions

| Archive | Entries | Role |
|---|---:|---|
| v0.1 | 23 | Base knowledge base |
| v0.3 | 9 | Delta labeled v0.2 inside the archive: compatibility, entitlements, version matrix |
| opencode-starter | 57 | Consolidated superset of v0.1 + v0.2 delta + v0.3 commercial policy + agent instructions |

Every file in the v0.1 set and the v0.2 delta appears byte-identical in the starter, except `manifest.yaml`, which differs in all three. The starter is therefore the authoritative newest snapshot, not a fourth independent specification.

## Artifact audit

| Artifact | Purpose | Status | Evidence | Dependencies | Next action |
|---|---|---|---|---|---|
| `README.md` | Scope and first milestone | `partial` | Says "v0.1" although later content exists | Manifest | Rewritten for the consolidated version |
| `manifest.yaml` (v0.1) | Base metadata | `partial` | Version 0.1.0, target version null | - | Merged |
| `manifest.yaml` (v0.2) | Versioned compatibility targets | `partial` | 8.2.2, 9.0.0, 9.0.1 all `to_be_tested` | Version matrix | Merged |
| `manifest.yaml` (starter) | Combined metadata | `conflicting` | Says `0.2.0` while including v0.3 commercial content | README, changelog | Resolved to 0.4.0 in the consolidated manifest |
| `AGENTS.md` | Agent instructions | `partial` | Product scope and commercial rules only | Architecture | Expanded with architecture, evidence and working rules |
| `STARTER-PROVENANCE.md` | Merge provenance | `complete` | Lists the three inputs | Archives | Preserved |
| `README-OPENCODE.md` | OpenCode quick start | `partial` | Provider-specific workflow | AGENTS.md | Preserved; the KB itself stays provider-independent |
| `docs/architecture.md` | Data flow and trust boundaries | `partial` | No commercial or evidence architecture | Skills, schemas | Kept; commercial and QA architecture added elsewhere |
| `docs/versioning-policy.md` | KB and Packet Tracer versioning | `complete` | Exact-version policy, commercial separation | Manifest | Preserved |
| `docs/knowledge-base-audit-template.md` | Audit template | `partial` | Template only, no audit | - | This file is the completed audit |
| `skills/requirements-analysis` | Requirements skill | `complete` | Procedure, failure conditions, acceptance tests | Network-request schema | Preserved |
| `skills/topology-design` | Topology skill | `complete` | Preconditions and rules | Topology schema, device catalogue | Preserved |
| `skills/ip-addressing` | IPv4/IPv6 skill | `partial` | IPv4 procedure; IPv6 policy deferred | Subnetting guide | Preserved; IPv6 remains open |
| `skills/packet-tracer-compatibility` | Compatibility skill | `complete` | Evidence rules | Version matrix, device records | Preserved |
| Other required skills | Device selection, VLAN, trunking, static routing, OSPF, DHCP, NAT/PAT, ACL, wireless, configuration generation, export readiness | `missing` | - | Guides, validations | Added |
| `guides/addressing/ipv4-subnetting.md` | Subnetting reference | `partial` | Concepts and generator rules | Addressing skill | Preserved; planning guide added |
| `guides/packet-tracer/simulator-model-and-limitations.md` | Simulator limitations | `partial` | Principles, no protocol-level evidence | Source register | Expanded with officially documented protocol limitations |
| `guides/switching/vlan-and-trunking.md` | VLAN/trunk guide | `partial` | Concepts and rules | Switch device records | Preserved; switching/STP guide added |
| Other required guides | Packet Tracer behavior, device limitations, addressing, routing, services, wireless, file formats, version compatibility | `missing` | - | Skills, sources | Added |
| `validations/addressing/IP-001-duplicate-ip.md` | Duplicate IPv4 | `complete` | Rule and tests | Topology schema | Preserved |
| `validations/addressing/IP-002-subnet-membership.md` | Subnet membership | `complete` | Rule and tests | Topology schema | Preserved |
| `validations/topology/TOP-001-link-endpoints-exist.md` | Link endpoints exist | `complete` | Rule and tests | Topology schema | Preserved |
| `validations/topology/TOP-002-interface-capacity.md` | Interface capacity | `partial` | Rule exists; device capacity data absent | Device catalogue | Preserved; blocked by unknown catalogue |
| Other required validations | Switching, routing, services, device capabilities, interface compatibility, configuration, output constraints | `missing` | - | Schemas, catalogue | Added |
| `devices/device-record.schema.json` | Device record contract | `complete` | JSON Schema | - | Extended with optional presence/notes fields |
| `devices/compatibility-record-template.yaml` | Per-version template | `complete` | Template | Version matrix | Preserved |
| `devices/README.md` | Catalogue policy | `complete` | Anti-guessing policy | - | Preserved |
| Device catalogue records | Routers, switches, PCs, servers, wireless devices, other | `missing` | No records existed | Device schema, sources | Category-level records added with `unknown` capabilities |
| `compatibility/compatibility-test-plan.md` | 8.x/9.x test plan | `complete` | Dimensions and record fields | Version matrix | Preserved |
| `compatibility/version-matrix.yaml` | Exact-version matrix | `partial` | Three versions, all `not_tested`; no `.pkt`/`.pka` split | - | Extended with separate output statuses |
| `schemas/network-request.schema.json` | Request contract | `complete` | JSON Schema | - | Preserved |
| `schemas/topology.schema.json` | Topology contract | `complete` | JSON Schema | - | Preserved |
| `schemas/validation-report.schema.json` | Report contract | `complete` | JSON Schema | - | Preserved |
| `schemas/feature-entitlements.yaml` | Entitlement contract | `complete` | Feature map | Commercial docs | Preserved |
| Commercial accounting schemas | Plan config, generation job, reservation, usage ledger | `missing` | - | Commercial specs | Added |
| `commercial/output-format-entitlements.md` | `.pkt`/`.pka` plan rules | `complete` | Enforcement and API contract | Entitlement schema | Preserved |
| `commercial/release-gates.md` | `.pka` release gates | `complete` | Checklist | Compatibility evidence | Preserved |
| `commercial/generation-credits-and-entitlements.md` | Credit policy | `partial` | Requirements only; no state machine or ledger contract | Accounting schemas | Preserved; detailed specification added |
| `sources/source-register.md` | Source register and evidence policy | `partial` | Five sources, no retrieval dates, no device sources | Guides | Preserved; retrieval notes added |
| `tests/TESTING.md` | Testing policy | `complete` | Unit, integration, acceptance policy | - | Preserved |
| `tests/entitlement-test-cases.yaml` | Entitlement cases | `partial` | Six format-entitlement cases; no credit cases | Entitlement schema | Preserved; credit suite added |
| `tests/fixtures/ip-001-cases.json` | IP-001 fixture | `complete` | Three cases | IP-001 | Preserved |
| Other fixtures | Topology positive/negative, validation cases | `missing` | - | Validations | Added |
| Automated QA | YAML/JSON/schema/reference checks | `missing` | No runner existed | All artifacts | Added `tests/qa/run_kb_checks.py` |
| `changelog.md` | Change history | `missing` | - | - | Added |
| `archives/` | Original archive retention | `missing` | ZIPs sat beside the KB | - | Added with SHA256 provenance |

## Conflicts and resolutions

1. **Manifest version conflict.** The starter manifest declared `0.2.0` while containing v0.3 content. Resolution: consolidated manifest is `0.4.0`; the changelog records the history.
2. **README version mismatch.** The README said v0.1 while the starter held later content. Resolution: rewritten to `0.4.0`.
3. **v0.3 archive with a v0.2 root.** Resolution: treated as the v0.2 delta; documented in the consolidation report.
4. **No standalone v0.2 ZIP.** Resolution: v0.2 content was recovered from the v0.3 archive and the starter; no content was invented.
5. **Technical output list vs commercial entitlement.** `supported_outputs: [pkt, pka]` means both formats are in the product's technical scope; `.pka` still requires an upgraded-plan entitlement. Both statements are preserved and distinguished in the manifest.
6. **Device schema category `printer`.** The schema allows it, but no Packet Tracer printer category is documented in the supplied sources. No printer record was created.

## Dependency map

- Skills depend on `schemas/` and `devices/`.
- Validations depend on `schemas/topology.schema.json` and device capability records.
- Compatibility depends on the version matrix and device records.
- Commercial specifications depend on `schemas/feature-entitlements.yaml`, plan configuration, generation job, reservation, and usage-ledger schemas.
- Tests depend on validations, commercial specifications, and fixtures.

## Remaining unverified work

See `docs/unverified-capabilities.md`. No Packet Tracer acceptance test has been executed; no device interface, CLI command, `.pkt` behavior, or `.pka` behavior is verified.

## Phase 2 re-audit (2026-12-15)

### Baseline reproduction

- The reported baseline was reproduced: 15 skills, 14 guides, 24 validation rules, 48 validation cases, 13 device records, 9 JSON Schemas, and 16/16 structural QA check groups.
- After the Phase 2 additions, the tree has 11 JSON Schemas and the QA runner has 17 check groups (the original 16 plus semantic consistency). 17/17 pass. See `docs/test-report.md`.

### Claude audit findings

The seven findings from the previous independent audit were **not supplied** in this workspace or conversation, and no audit file was found. They cannot be reconciled without inventing them. This item remains open pending the audit text.

### Findings from this re-audit

| ID | Finding | Status | Blocking |
|---|---|---|---|
| F1 | External seven-finding audit is unavailable | Open; input required | For that task only |
| F2 | Version metadata disagreed across README, manifest, and changelog | Resolved: single 0.5.0 version, checked by QA-17 | No |
| F3 | No changelog, audit, or decision register existed | Resolved in 0.4.0 | No |
| F4 | Device catalogue was empty | Partially resolved: 13 category records plus the exact 9.0.1 model inventory; per-model capabilities remain `unknown` | Yes for generation |
| F5 | No Packet Tracer compatibility evidence | Open: no acceptance test; 8.x unavailable; 9.0.0 and 9.0.1 help trees differ | Yes |
| F6 | Commercial policy was prose only | Resolved at specification level; runtime not implemented; numeric decisions open | Yes before billing |
| F7 | No automated QA | Resolved: 17 check groups, 5 reference-executed validation rules; 19 rules remain specification-only | No |
| F8 | File generation was unproven | Open: official IPC API identified; no ExApp proof of concept; `.pka` creation via IPC explicitly limited | Yes |
| F9 | Third-party offline codecs exist | Documented and rejected for commercial use absent legal clearance | No |
| F10 | Packet Tracer 9.0.0 and 9.0.1 are installed; 8.x is not | Recorded; only 9.0.1 help was characterized | Yes for 8.x claims |

### Remaining issues

1. No `.pkt` or `.pka` has been generated or opened.
2. No device interface, module behavior, or CLI command has been verified.
3. No 8.x evidence exists.
4. The Activity Wizard cannot be fully driven through IPC.
5. Commercial authorization from Cisco is unresolved.
6. All credit allowance, cost, reset, and refund values remain product decisions.
7. The external audit findings are still needed.
