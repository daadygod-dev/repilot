---
name: packet-tracer-export-readiness
description: Decide whether a generated topology and configuration may be exported as .pkt or .pka. Use as the final gate before serialization.
---

# Skill: Export readiness

## Objective
Apply every technical, compatibility, validation, and entitlement gate before a file may be serialized and delivered.

## Required inputs
- Completed configuration generation report.
- Validation report (`schemas/validation-report.schema.json`).
- Compatibility report for the exact Packet Tracer version and every used device/feature.
- Commercial entitlement decision for the requested output format.
- Credit reservation reference for the generation job.

## Procedure
1. Confirm the requested output is `pkt` or `pka` and that the account holds the matching entitlement. `.pka` requires the upgraded-plan entitlement.
2. Confirm a credit reservation exists and the job is idempotent.
3. Confirm the target Packet Tracer version is set and appears in the compatibility matrix.
4. Confirm every device and feature used has `verified` or disclosed `documented` status; no `unknown`, `unsupported`, or `not_tested` capability may be exported automatically.
5. Confirm the validation report has no `error` findings and that warnings are explicitly accepted by policy.
6. Confirm the configuration report has no skipped required feature.
7. Confirm output-file constraints: target version, output type, file naming, and no cross-version claim.
8. Emit one decision: `allow`, `allow_with_disclosures`, or `block`, with reasons and missing evidence.
9. On block, do not serialize; preserve the user's request for retry after upgrade or remediation.
10. On allow, attach the disclosures that must accompany the download.

## Rules
- A paid entitlement is necessary but not sufficient; technical gates still apply.
- A file opening successfully is not proof of functional correctness.
- Never convert a requested `.pka` silently into `.pkt`.
- Never bypass the gate because the user is paid.
- Never claim an export is verified without a Packet Tracer acceptance test.

## Output requirements
- Gate decision with reason codes.
- Entitlement reference and reservation reference.
- Compatibility disclosures.
- Validation summary.
- Required post-export acceptance test plan.

## Failure conditions
- Missing entitlement.
- Missing or failed reservation.
- Unknown or unsupported device/feature.
- Blocking validation finding.
- Missing target version.
- Output type not in technical scope.

## Acceptance tests
- A free user requesting `.pka` is blocked with `PLAN_UPGRADE_REQUIRED`.
- An upgraded user with an unknown device is still blocked technically.
- A clean job with disclosures is allowed with disclosure text.
- Duplicate submission with the same idempotency key returns the same decision.

## References
- `commercial/output-format-entitlements.md`
- `commercial/release-gates.md`
- `validations/output-file/OUT-001-pkt-entitlement.md`
- `validations/output-file/OUT-002-pka-entitlement.md`
- `validations/output-file/OUT-003-target-version-declared.md`
