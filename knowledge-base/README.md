# Packet Tracer Knowledge Base

Consolidated knowledge base for a Cisco Packet Tracer network-file generator.

Version `0.5.0` consolidates the v0.1 base, the v0.2 compatibility delta (shipped inside the v0.3 archive), and the v0.3 commercial-entitlement files, and adds the Packet Tracer compatibility research, file-generation feasibility analysis, generation architecture, and IR specification. Original archives are preserved in `archives/`.

## Scope

- Target environment: Cisco Packet Tracer only.
- Outputs: `.pkt` network files and `.pka` activity files. The export implementation is a separate engineering milestone.
- Excludes live device provisioning, real-hardware deployment, and cloud lab automation.
- Do not assume real Cisco IOS commands or features are supported by Packet Tracer.

## Status vocabulary

- `verified`: tested by this project in the declared Packet Tracer version.
- `documented`: supported by an identified source but not independently tested.
- `unsupported`: known not to be supported for this target.
- `unknown`: insufficient evidence; do not generate automatically.
- `not_tested`: a target exists but no test has been executed.

No Packet Tracer acceptance test has been executed in this knowledge base. Every version, device interface, CLI command, and file behavior is therefore `not_tested` or `unknown` unless a record says otherwise.

## Architecture

- `docs/`: architecture, versioning, audit, consolidation report, inventories, test report, open decisions.
- `skills/`: task instructions for an AI agent.
- `guides/`: technical reference material and explicit limitations.
- `devices/`: Packet Tracer device catalogue records.
- `compatibility/`: exact-version compatibility matrix and test plan.
- `schemas/`: machine-readable contracts.
- `validations/`: deterministic validation rule specifications.
- `commercial/`: plan entitlements, credits, accounting, and release gates.
- `sources/`: source register and evidence policy.
- `tests/`: fixtures, test case suites, and automated QA.
- `archives/`: original ZIPs and SHA256 provenance.

## Commercial-use gate

Cisco's Packet Tracer Supplemental End User License Agreement states that Packet Tracer and related documentation may be used for simulations in connection with Cisco Networking Academy, or for other purposes approved by Cisco in writing. Obtain qualified legal review and written Cisco authorization applicable to the intended commercial workflow before launch. This repository is an engineering knowledge base, not legal advice.

## Quick start

1. Read `AGENTS.md`.
2. Read `docs/knowledge-base-audit.md` and `docs/consolidation-report.md`.
3. Review open product decisions in `docs/open-decisions.md`.
4. Run the QA suite: `python tests/qa/run_kb_checks.py`.
5. Review `docs/test-report.md` for the last executed results.

## First implementation milestone

1. Choose an exact Packet Tracer version and record it in `manifest.yaml`.
2. Manually create a tiny two-PC/one-switch topology in Packet Tracer.
3. Record device model identifiers, ports, links, addressing, and successful tests.
4. Implement topology and IPv4 validators against the fixtures.
5. Only then implement file serialization/export and verify the resulting files in Packet Tracer.

## No claims of successful export

This knowledge base defines knowledge, validation, compatibility, and commercial contracts. It does not contain a `.pkt`/`.pka` serializer and does not claim that a generated file can already be opened by Packet Tracer.
