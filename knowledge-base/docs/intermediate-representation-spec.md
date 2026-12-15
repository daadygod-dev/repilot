# Intermediate Representation (IR) specification

- Date: 2026-12-15
- IR version: `1.0`
- Schema: `schemas/generation-ir.schema.json`
- Status: specification; no compiler implemented

## 1. Purpose

The IR is the canonical, provider-independent description of a Packet Tracer project between design and export. It captures the approved topology, addressing, services, configuration references, validation state, compatibility state, and commercial decision references.

## 2. Principles

1. **Provider independent:** no model name, prompt, token, or vendor field.
2. **Explicit:** every unknown is `null` or an open question, never a silent default.
3. **Referential:** every object reference resolves inside the IR.
4. **Canonical:** deterministic serialization for hashing and diffing.
5. **Validated:** only a validated IR reaches the exporter.
6. **Immutable after export:** revisions create a new generation ID.
7. **Versioned:** `ir_version` follows semantic versioning.

## 3. Top-level object

```json
{
  "ir_version": "1.0",
  "generation_id": "GEN-...",
  "target": {
    "packet_tracer_version": "9.0.1",
    "output_formats": ["pkt"],
    "compatibility_profile_id": "CP-9.0.1"
  },
  "request": {
    "request_id": "REQ-...",
    "requirements_ref": "REQ-OBJ-...",
    "assumptions": [],
    "open_questions": []
  },
  "sites": [],
  "devices": [],
  "links": [],
  "segments": [],
  "addressing": {"ipv4_networks": []},
  "services": {"dhcp_pools": [], "nat_rules": [], "acls": [], "routing": {"static_routes": [], "ospf_processes": []}, "wireless": []},
  "validation": {"report_id": "...", "status": "pass", "blocking_rule_ids": [], "findings_count": 0},
  "commercial": {"entitlement_decision_id": "...", "credit_reservation_id": null},
  "provenance": {"created_at": "2026-12-15T00:00:00Z", "generator": "...", "source_llm_provider": null, "notes": []}
}
```

The schema is authoritative. This example is illustrative and omits required arrays.

## 4. Object model

### 4.1 Target
- `packet_tracer_version`: exact `MAJOR.MINOR.PATCH`.
- `output_formats`: non-empty unique subset of `pkt`, `pka`.
- `compatibility_profile_id`: reference to a version-specific evidence profile.

### 4.2 Request
- `request_id`: stable ID of the user request.
- `requirements_ref`: reference to the approved requirements object.
- `assumptions`, `open_questions`: non-blocking assumptions and unresolved items. A blocking open question prevents validation approval.

### 4.3 Site
Logical grouping for multi-site topologies. Fields: `id`, `name`, optional `location`.

### 4.4 Device
- `id`: unique in the IR.
- `site_id`: existing site or `null`.
- `catalogue_id`: device ID from `devices/`.
- `display_name`: Packet Tracer device name.
- `role`: router, switch, multilayer switch, access point, server, host, etc.
- `model_name`: exact Packet Tracer model or `null` if not yet selected.
- `interfaces`: ordered list.

### 4.5 Interface
- `id`: unique, e.g. `D1-G0/0`.
- `name`: exact interface name from the catalogue.
- `media`: copper, fiber, serial, wireless, etc.
- `mode`: `routed`, `access`, `trunk`, or `unused`.
- `ipv4`: `{address, prefix_length}` or `null`.
- `vlan_id`: access/native VLAN or `null`.
- `connected_link_id`: one link or `null`.
- `module_id`: source module or `null`.
- `compatibility_status`: status for this interface in the exact version.

### 4.6 Link
- `id`, `a_device`, `a_interface`, `b_device`, `b_interface`, `media`, `link_type`.
- Both endpoints must resolve and each interface may appear in at most one link.
- `link_type`: `ethernet`, `serial`, `wireless`, `console`, `other`.

### 4.7 Segment
- `id`, `name`, `kind` (`vlan`, `subnet`, `wan`, `other`).
- `vlan_id`, `ipv4_prefix`, `ipv4_gateway` (nullable).
- Optional `device_ids` for membership.

### 4.8 Addressing
- `ipv4_networks`: list of `{segment_id, prefix, gateway, dhcp_range, exclusions}`.
- Every interface IPv4 address must belong to exactly one network.
- Prefixes must not overlap.

### 4.9 Services
- DHCP pools, NAT rules, ACLs, static routes, OSPF processes, wireless SSIDs.
- Each service references existing devices/interfaces and carries a `compatibility_status`.

### 4.10 Validation
- `report_id` references a `validation-report` object.
- `status`: `pass`, `pass_with_warnings`, `fail`.
- `blocking_rule_ids`: must be empty for export.
- `findings_count`: integer.

### 4.11 Commercial
- `entitlement_decision_id`: required before export.
- `credit_reservation_id`: required before generation for the selected operation.
- No plan names, prices, or allowances are stored in the IR.

### 4.12 Provenance
- `created_at` UTC.
- `generator` name/version.
- `source_llm_provider`: always `null`; the IR must not depend on a provider.
- `notes`: human notes, never configuration.

## 5. Invariants

1. Every device ID, interface ID, link ID, segment ID, and service ID is unique.
2. Every `site_id`, `device_id`, `interface_id`, `segment_id`, `connected_link_id`, and service reference resolves.
3. An interface appears in at most one link.
4. A link endpoint interface exists on the referenced device.
5. Interface IPv4 addresses are inside their segment prefix.
6. Segment prefixes do not overlap.
7. Every VLAN reference resolves to a declared VLAN.
8. Every configuration reference resolves to a device/interface/service.
9. `target.packet_tracer_version` is exact and present in the compatibility matrix.
10. `provenance.source_llm_provider` is `null`.
11. Validation status is not `fail` and `blocking_rule_ids` is empty before export.
12. Entitlement covers every format in `target.output_formats`.
13. A credit reservation exists for the operation cost before export.

## 6. Lifecycle

```
draft -> validated -> approved -> reserved -> exported -> accepted -> archived
                   \-> rejected
```

- `draft`: compiler output.
- `validated`: static rules complete; report attached.
- `approved`: compatibility and commercial gates allow export.
- `reserved`: credits reserved atomically.
- `exported`: artifact produced with hash.
- `accepted`: Packet Tracer acceptance test recorded.
- `archived`: immutable record.
- `rejected`: any stage that fails; the reason is retained.

Transitions are audited. An exported IR is never mutated.

## 7. Canonical serialization

- JSON with object keys sorted lexicographically.
- Arrays ordered by documented semantics (devices by ID, links by ID, interfaces by declaration order).
- Explicit nulls retained.
- UTF-8, no trailing whitespace.
- SHA-256 of the canonical bytes is the IR hash.

## 8. Versioning

- Major: breaking structural change.
- Minor: additive fields with backward-compatible defaults documented in the spec.
- Patch: clarification or constraint without shape change.
- The exporter declares supported IR major versions and rejects others.

## 9. Relationship to the topology schema

`schemas/topology.schema.json` is a subset used by early validators: devices, links, segments. The IR adds sites, addressing services, configuration references, validation, commercial references, and provenance. A topology can be converted to IR, but the IR is not interchangeable with the topology schema.

## 10. Error handling

- Compilation errors return a list of JSON-pointer paths and stable codes.
- Unknown fields are rejected (`additionalProperties: false`).
- Missing required fields are errors, not defaults.
- Cross-reference failures are reported with both the referencing and the missing ID.

## 11. Acceptance

- The IR fixture `tests/fixtures/ir-minimal-valid.json` validates against the schema.
- A negative fixture with a dangling link must fail schema or reference validation.
- The QA runner validates the fixture; no IR compiler exists yet.

## 12. Non-goals

- Packet Tracer file serialization.
- Configuration text formatting.
- LLM prompting.
