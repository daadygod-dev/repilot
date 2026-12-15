# Automated test report

- Generated: 2026-12-15 14:55 UTC
- Runner: `tests/qa/run_kb_checks.py`
- Environment: Python 3.15.0 on Windows 11
- Result: **17 passed, 0 failed**

These checks validate knowledge-base structure and a small set of reference validators.
No Packet Tracer acceptance test was executed. No `.pkt` or `.pka` file was opened.

| Check | Description | Result | Counts |
|---|---|---|---|
| QA-01 | JSON files parse | PASS | files=19 |
| QA-02 | YAML files parse | PASS | files=17 |
| QA-03 | JSON Schemas are themselves valid | PASS | schemas=11 |
| QA-04 | Instances conform to their schemas | PASS | device_records=13, topology_fixtures=4, ir_fixtures=1, exporter_fixtures=1 |
| QA-05 | Identifiers are unique | PASS | rules=24, skills=15, devices=13, test_cases=68 |
| QA-06 | Referenced paths and source IDs exist | PASS | path_refs=296, source_refs=177 |
| QA-07 | Skill-to-guide and skill-to-validation references resolve | PASS | links=44 |
| QA-08 | Every validation rule has positive and negative cases | PASS | rules=24, cases=48 |
| QA-09 | Compatibility matrices are consistent | PASS | versions=3 |
| QA-10 | Entitlement and credit test cases are complete | PASS | entitlement_cases=6, credit_cases=14 |
| QA-11 | Positive and negative fixtures are declared and valid | PASS | fixtures=5 |
| QA-12 | Reference validators execute on fixtures | PASS | executed_cases=21 |
| QA-13 | Manifest layout and unresolved product decisions are honest | PASS | layout_dirs=10 |
| QA-14 | Required skills exist with valid frontmatter | PASS | required_skills=15 |
| QA-15 | Validation specifications have required structure | PASS | rule_files=24 |
| QA-16 | No verified status without evidence | PASS | device_records=13 |
| QA-17 | Cross-file semantic consistency | PASS | yaml_files=17, rule_refs=30, source_ids=13 |

## Failures

None.

## Specified but not executed

- Packet Tracer acceptance tests for 8.2.2, 9.0.0, and 9.0.1.
- `.pkt` and `.pka` open/save/assessment tests.
- Device interface and CLI feature tests.
- Commercial accounting runtime tests: the cases in `tests/credit-accounting-test-cases.yaml` are specifications, not an implemented billing engine.
- Validation rules without a reference implementation in the QA runner: see `tests/fixtures/index.yaml` for the executed subset.

A declared test case is not a passing test. Never report unexecuted tests as passing.
