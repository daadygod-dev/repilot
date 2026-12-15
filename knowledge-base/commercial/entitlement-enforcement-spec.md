# Entitlement enforcement

Status: **specification only**. No runtime enforcement exists in this knowledge base.

Related: `commercial/output-format-entitlements.md`, `schemas/feature-entitlements.yaml`, `schemas/entitlement-decision.schema.json`, `validations/output-file/OUT-001-pkt-entitlement.md`, `validations/output-file/OUT-002-pka-entitlement.md`.

## 1. Trust model

- The browser, mobile app, CLI, and any client-supplied plan name, balance, reset date, or entitlement flag are **untrusted input**.
- The authoritative sources are the authenticated account record and the billing system's verified entitlement state.
- Enforcement happens on the server before expensive work begins.

## 2. Decision order

For every generation request:

1. Authenticate the caller and resolve the account.
2. Load the plan and entitlements from server records.
3. Validate the request shape and target Packet Tracer version.
4. For each requested output format, check the matching entitlement.
5. If any requested format is unentitled, reject the whole request (no partial success unless the API documents and the user accepted partial output).
6. Check the credit balance and operation cost.
7. Atomically reserve credits.
8. Create the generation job with the reservation reference.
9. Record the entitlement decision in the audit log.
10. Start generation.

A failure at 4 or 6 creates no job and consumes no credits.

## 3. Format mapping

| Requested format | Required entitlement | Free plan | Upgraded plan |
|---|---|---|---|
| `pkt` | `pkt_generation` | Included | Included |
| `pka` | `pka_generation` | Not included | Included |

`.pka` being technically in scope does not mean it is entitled. A paid entitlement does not mean the `.pka` is technically valid or compatible.

## 4. Decision record

Every decision is recorded with: decision_id, account_id, requested outputs, per-format granted flag, reason code, plan snapshot reference, timestamp, and correlation ID. Do not store secrets or unnecessary personal data.

## 5. Client behavior

- The client may hide or disable `.pka`, but that is UX only.
- A direct API call bypassing the UI must be rejected identically.
- Never silently convert `.pka` to `.pkt`; ask the user to choose `.pkt` or upgrade.
- Preserve the user's topology so an upgrade can be retried without rebuilding.

## 6. Plan changes

- A plan change takes effect from the billing system's verified state.
- Entitlement changes must be idempotent and auditable.
- Downgrades must not retroactively invalidate completed jobs.
- In-flight jobs keep the entitlement decision captured at creation.

## 7. Error contract

```json
{
  "error": {
    "code": "PLAN_UPGRADE_REQUIRED",
    "feature": "pka_generation",
    "message": "PKA activity-file generation requires an upgraded plan."
  }
}
```

Stable codes: `PLAN_UPGRADE_REQUIRED`, `INSUFFICIENT_GENERATION_CREDITS`, `GENERATION_CREDIT_RESERVATION_FAILED`, `IDEMPOTENCY_KEY_REUSE`.

## 8. Security requirements

- Never log bearer tokens, secrets, or full payment data.
- Reject client-supplied entitlement claims.
- Authorize every request independently; do not rely on a previous UI state.
- Rate-limit and audit repeated denials.

## 9. Required tests

See `tests/entitlement-test-cases.yaml` (ENT-001 to ENT-006) and `tests/credit-accounting-test-cases.yaml` (entitlement ordering and server-trust cases).
