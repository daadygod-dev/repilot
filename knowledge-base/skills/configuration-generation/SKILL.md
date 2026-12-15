---
name: packet-tracer-configuration-generation
description: Convert a validated topology, addressing plan, and feature plan into deterministic Packet Tracer device configuration text. Use only after all blocking validations pass.
---

# Skill: Configuration generation

## Objective
Generate reproducible CLI configuration for each device from validated objects, never from free-form prose or an unvalidated LLM guess.

## Required inputs
- Topology object that passed schema and engineering validations.
- Addressing plan, VLAN/trunk plan, routing plan, services plan, ACL plan.
- Device catalogue records and command-level compatibility evidence for the exact Packet Tracer version.
- Target output type: `.pkt` or `.pka`.

## Procedure
1. Refuse to generate if any blocking validation finding exists.
2. Refuse to generate if the target Packet Tracer version is unset.
3. Build a per-device configuration model from validated objects only.
4. Emit deterministic sections in a fixed order: hostname, service passwords policy, interfaces, VLANs, trunks, Layer 3, routing, DHCP/services, NAT, ACLs, wireless, line settings, save.
5. Use exact interface names from the device catalogue. Never synthesize an interface name.
6. Use only commands whose feature record is `verified` or `documented`; disclose `documented` commands as pending runtime verification.
7. Keep configuration idempotent: re-running must produce identical text for identical input.
8. Attach a trace from each generated line back to its source requirement or plan record.
9. Produce a configuration report with device, sections, skipped features, and blockers.
10. Do not serialize to `.pkt`/`.pka` in this step.

## Rules
- Never invent a CLI command or assume real IOS syntax is accepted.
- Never generate for `unknown` or `unsupported` capabilities.
- Never include credentials in plain text in reports; use placeholders and secret references.
- Keep `.pkt` and `.pka` generation paths separate.
- A successful text generation is not proof the device accepts it.

## Output requirements
- Per-device configuration text.
- Line-level provenance map.
- Skipped-feature report with reasons.
- Compatibility disclosures.
- Validation report reference.

## Failure conditions
- Blocking validation error.
- Missing device or interface record.
- Unknown command support.
- Target version unset.
- Requested feature not represented in any plan.

## Acceptance tests
- Identical input yields identical output.
- An unknown interface name blocks generation.
- A documented-but-unverified command is disclosed.
- A blocking validation stops generation.
- No secret value appears in generated reports.

## References
- `docs/architecture.md`
- `validations/configuration/CFG-001-configuration-reference-integrity.md`
- `guides/compatibility/version-compatibility.md`
