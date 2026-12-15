# Generation credits and plan entitlements

## Free plan
- Every free account receives a fixed, configurable monthly generation-credit allowance.
- When the balance reaches zero, all new generation jobs are blocked until the next monthly reset or a successful paid-plan upgrade.
- Unused credits do not roll over unless a future policy explicitly enables rollover.
- Do not hard-code allowance or operation costs in skills or prompts.

## Paid plan
Paid allowances, output entitlements, overage and rollover are configurable. Paid does not mean unlimited unless the selected plan explicitly says so.

## Credit accounting
- Define versioned costs for `.pkt`, `.pka`, and any billable regeneration/revision operations.
- Authenticate the user and load plan, entitlements, balance and reset time from trusted server-side records.
- Check output entitlement and sufficient balance before creating a generation job.
- Atomically reserve credits before generation to prevent concurrent overspending.
- Finalize reservations on success; release/refund failed or cancelled jobs according to a published policy.
- Use idempotency keys and an auditable usage ledger.
- Never trust plan, balance, reset date or entitlements sent by the browser.

## Monthly reset
Store timestamps in UTC. Product owner must choose calendar-month or signup-anniversary resets. Reset processing must be idempotent and preserve usage history. Display remaining credits and next reset date.

## API errors
- `INSUFFICIENT_GENERATION_CREDITS`: insufficient balance; return a server-calculated next reset timestamp.
- `PLAN_UPGRADE_REQUIRED`: requested format is not included in the account's plan.
- `GENERATION_CREDIT_RESERVATION_FAILED`: atomic reservation failed; no job starts.

## Decisions required before launch
Free monthly allowance; `.pkt` and `.pka` costs; whether revisions consume credits; reset method; paid allowances/overage; failed-job refund policy.
