# Testing policy

## Unit tests
- Every validation rule must have positive, negative and boundary tests.
- Test malformed inputs separately from engineering-rule failures.
- Use stable fixture IDs and expected findings.

## Integration tests
- Validate AI-produced JSON against JSON Schema/Pydantic models.
- Run deterministic validators against the same object.
- Verify configuration generation consumes only validated topology objects.

## Packet Tracer acceptance tests
For each supported Packet Tracer release:
1. Create a small known-good topology manually in Packet Tracer.
2. Record model names, interface names, links and configuration.
3. Generate/export the equivalent artifact using the implementation.
4. Open it in the target Packet Tracer release.
5. Check topology integrity and run explicit connectivity/service tests.
6. Save screenshots, test logs, version, OS and artifact hash as evidence.

A schema-valid file is not automatically a valid Packet Tracer file. A file that opens is not automatically a functionally correct network.

## Knowledge-base QA runner

Run from the knowledge-base root:

```powershell
python tests/qa/run_kb_checks.py --write-report docs/test-report.md
```

What the runner executes:

- JSON and YAML parse checks for every file.
- JSON Schema self-validity and instance conformance for device records and topology fixtures.
- Unique IDs for validation rules, skills, devices, and test cases.
- Referenced path and source-ID resolution.
- Skill-to-guide and skill-to-validation reference resolution.
- Positive and negative test case coverage for every validation rule.
- Manifest/version-matrix/file-format-matrix consistency.
- Entitlement and credit test case completeness.
- Positive and negative fixture declarations.
- Reference validators for `IP-001`, `IP-003`, `TOP-001`, `TOP-003`, and `TOP-004` against fixtures.
- Manifest layout, unresolved product decisions, required skills, validation spec structure, and evidence honesty.

What it does not execute:

- Packet Tracer itself.
- `.pkt`/`.pka` serialization, opening, or assessment.
- Device interface or CLI behavior.
- Backend validators that have no reference implementation yet.
- Billing or entitlement runtime code.

The runner writes actual results to `docs/test-report.md`. Never edit that report to claim a test passed; re-run the runner instead.

## Test case suites

- `tests/validation-test-cases.yaml`: 48 cases across 24 validation rules.
- `tests/entitlement-test-cases.yaml`: 6 output-format entitlement cases.
- `tests/credit-accounting-test-cases.yaml`: 14 credit/accounting specifications with synthetic arithmetic values.
- `tests/fixtures/index.yaml`: fixture expectations and the list of reference-executed rules.
