# Agent instructions

You are completing this existing Cisco Packet Tracer knowledge base. Read `README.md`, `manifest.yaml`, `docs/knowledge-base-audit.md`, and all existing files before editing. Preserve existing useful content and decisions. Do not rewrite the project from scratch.

## Product scope

This product only generates Cisco Packet Tracer `.pkt` network files and `.pka` activity files. It does not provide live network lab automation, real-hardware provisioning, or cloud lab deployment.

- Target families: Packet Tracer 8.x.x and 9.x.x.
- Compatibility is tracked per exact Packet Tracer version, device, feature, and test evidence.
- Never mark untested behavior as verified.
- Never fabricate a Cisco reference, device capability, or CLI command.

## Commercial rules

- `.pkt` generation is available on the free plan subject to monthly generation credits.
- Free accounts receive a fixed, configurable monthly allowance. When it is exhausted, generation stops until the monthly reset or a paid upgrade.
- `.pka` generation requires an upgraded-plan entitlement.
- Paid allowances, costs, overage, and rollover are configurable product decisions.
- Enforce entitlements and credits server-side; reserve atomically; require idempotency keys; keep a usage ledger; define failed-job refunds.
- Do not invent credit allowances or prices.

## Architecture

The knowledge base is organized into `docs/`, `skills/`, `guides/`, `validations/`, `devices/`, `compatibility/`, `schemas/`, `commercial/`, `sources/`, and `tests/`.

- `skills/`: task instructions for an AI agent.
- `guides/`: technical reference material and explicit limitations.
- `devices/`: machine-readable Packet Tracer device catalogue records.
- `schemas/`: contracts for requests, topology, validation reports, commercial accounting, and device records.
- `validations/`: deterministic rule specifications.
- `tests/`: fixtures, test cases, and the automated QA runner.
- `sources/`: source register and evidence policy.

## Evidence status vocabulary

`verified` (tested in the declared Packet Tracer version), `documented` (supported by an identified source but not independently tested), `unsupported`, `unknown`, `not_tested`.

A record with `unknown` or `not_tested` status is not eligible for automatic generation.

## Working rules

1. Work incrementally and keep the project usable after every step.
2. Do not delete original archives; they live in `archives/`.
3. Do not start building the frontend or the actual `.pkt`/`.pka` serializer in this knowledge base.
4. Keep the knowledge base independent of any particular LLM provider.
5. Update `changelog.md` and `docs/test-report.md` when artifacts change.
6. Run `python tests/qa/run_kb_checks.py` after edits and report actual results only.
7. Stop and record a decision in `docs/open-decisions.md` when a product decision is required; do not invent an answer.
