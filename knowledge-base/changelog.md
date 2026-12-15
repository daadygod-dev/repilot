# Changelog

The knowledge base has its own semantic version, independent of Packet Tracer versions.

## 0.5.0 - 2026-12-15

Packet Tracer verification and generation-feasibility phase.

- Reproduced the structural QA baseline and added a 17th semantic cross-file check group (version consistency, entitlement vocabulary, schema required/property integrity, fixture device references, governance paths, duplicate YAML keys, validation-rule references, source-ID uniqueness).
- Captured the installed Packet Tracer 9.0.1 model inventory from official local help: 16 router models, 9 switch models, end devices, wireless, security, WAN, and interconnection devices.
- Recorded 9.0.1 capability evidence records without upgrading any status to `verified`.
- Documented the official Packet Tracer Extensions API (IPC/PTMP) and its file operations (`fileSaveAs`, `fileSaveToBytes`), `ActivityFile` support, and the explicit limitation that IPC-controlled Activity Wizard creation is not supported.
- Assessed third-party tooling and rejected reverse-engineered offline codecs for commercial use absent legal clearance.
- Added the generation architecture, IR specification (`schemas/generation-ir.schema.json`), exporter result schema, acceptance-testing plan, generation roadmap, and new open decisions.
- Added IR positive/negative fixtures; IR referential integrity is executed by the QA runner.
- No `.pkt` or `.pka` was generated. No Packet Tracer acceptance test was executed.
- Addendum: the offline engineering core was implemented in `app-core/` (version 0.1.0) with 209 passing tests. It does not export Packet Tracer files; the exporter boundary refuses to write. See `app-core/docs/test-report.md`.

## 0.4.0 - 2026-12-15

Consolidation release.

- Audited `packet-tracer-knowledge-base-v0.1.zip`, `packet-tracer-knowledge-base-v0.3.zip` (which contained a `v0.2` root), and `packet-tracer-knowledge-base-opencode-starter.zip`.
- Merged the v0.1 base, the v0.2 compatibility delta, and the v0.3 commercial-entitlement content into one tree.
- Preserved the original archives and recorded SHA256 hashes in `archives/ARCHIVE-PROVENANCE.txt`.
- Resolved the manifest version conflict: the starter manifest said `0.2.0` although it included v0.3 content. The consolidated manifest is `0.4.0`.
- Expanded the architecture to `docs/`, `skills/`, `guides/`, `validations/`, `devices/`, `compatibility/`, `schemas/`, `commercial/`, `sources/`, and `tests/`.
- Added the full skill set for requirements, topology, addressing, device selection, VLANs, trunking, static routing, OSPF, DHCP, NAT/PAT, ACLs, wireless, configuration generation, compatibility, and export readiness.
- Added technical guides for Packet Tracer behavior and limitations, addressing, switching, routing, services, security, wireless, file formats, and version compatibility.
- Added validation rule specifications with positive and negative test cases.
- Added a device catalogue of documented Packet Tracer device categories. Exact models, interfaces, modules, and features remain `unknown` until inspected in a real Packet Tracer release.
- Added commercial specifications and JSON Schemas for credit accounting, atomic reservations, idempotency, usage ledger, monthly resets, failed-job refunds, and server-side entitlement checks.
- Added an automated QA runner (`tests/qa/run_kb_checks.py`) covering YAML/JSON validity, schema compliance, unique IDs, references, skill-to-guide links, validation test coverage, compatibility consistency, entitlement/credit cases, and positive/negative fixtures.
- Executed QA: 16 of 16 check groups passed on 2026-12-15, including 19 reference-validator cases. No Packet Tracer acceptance test was executed. Results: `docs/test-report.md`.

## 0.3.0 - unsourced

- Added commercial output-format entitlements and `.pka` release gates.
- Added the monthly generation-credit and plan-entitlement policy.

## 0.2.0 - unsourced

- Added the 8.x/9.x exact-version compatibility policy, target version matrix, and compatibility test plan.
- Added the feature-entitlement schema and output-format entitlement test cases.
- Added the device compatibility record template and versioning policy.

## 0.1.0 - unsourced

- Initial starter: architecture, schemas, four skills, three guides, four validation rules, fixtures, source register, and testing policy.
