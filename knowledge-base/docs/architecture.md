# Knowledge-base architecture

## Data flow
User request
  -> requirements-analysis skill
  -> network-request schema
  -> compatibility check against device catalogue and evidence
  -> topology-design skill
  -> topology schema
  -> deterministic validators
  -> configuration generation
  -> Packet Tracer serialization/export
  -> open-and-test acceptance suite
  -> downloadable artifact + validation report

## Trust boundaries
- LLM: interpretation and proposal generation.
- Schemas: shape/type constraints.
- Device catalogue: allowed Packet Tracer device and interface capabilities.
- Validators: deterministic engineering checks.
- Packet Tracer acceptance tests: final evidence that artifact opens and behaves as expected.

## Export gate
Do not export when:
- schema validation fails;
- any blocking validation error exists;
- required feature compatibility is unknown or unsupported;
- target Packet Tracer version is unset;
- export implementation has not passed its artifact tests.

## Commercial decision path

Generation request
  -> authenticated account
  -> server-side entitlement check (`.pkt`, `.pka`)
  -> credit balance check against versioned operation cost
  -> atomic reservation + idempotency record + ledger entry
  -> generation job
  -> success: finalize; failure/cancel: refund per policy
  -> monthly reset (idempotent per period)

See `commercial/entitlement-enforcement-spec.md` and `commercial/credit-accounting-spec.md`.

## Evidence and QA path

Knowledge artifacts
  -> schema checks
  -> deterministic validators
  -> compatibility checks against exact-version device records
  -> Packet Tracer acceptance tests (not yet executed)
  -> published evidence

Structural QA is executed by `tests/qa/run_kb_checks.py`; results are recorded in `docs/test-report.md`. Structural QA is not Packet Tracer acceptance testing.
