# Credit accounting, reservations, and ledger

Status: **specification only**. This knowledge base contains no runtime billing implementation. All numeric values are product decisions and are deliberately unset.

Related: `commercial/generation-credits-and-entitlements.md`, `commercial/entitlement-enforcement-spec.md`, `schemas/credit-reservation.schema.json`, `schemas/usage-ledger.schema.json`, `schemas/generation-job.schema.json`, `tests/credit-accounting-test-cases.yaml`.

## 1. Scope

Defines the server-side rules for:

- credit accounting;
- atomic reservations;
- idempotency;
- the append-only usage ledger;
- monthly resets;
- failed-job refunds;
- reconciliation.

Non-goals: payment processing, pricing, tax, invoicing, and UI design.

## 2. Records

| Record | Key | Mutability |
|---|---|---|
| `Account` | account_id | Mutable profile only |
| `Plan` | plan_id | Versioned configuration |
| `Entitlement` | account_id + feature | Mutable by verified billing events |
| `CreditBalance` | account_id | Mutable, guarded |
| `Reservation` | reservation_id | State machine |
| `LedgerEntry` | entry_id | Append-only |
| `GenerationJob` | job_id | State machine |
| `ResetPeriod` | account_id + period_id | Idempotent marker |

## 3. Invariants

1. `CreditBalance.available >= 0` at all times.
2. Every balance change has exactly one corresponding ledger entry.
3. Ledger entries are never updated or deleted.
4. A reservation is created at most once per idempotency key.
5. A job consumes at most one reservation.
6. A reservation is refunded at most once.
7. Entitlements and balances are loaded from server-side records, never from the client.
8. All timestamps are UTC.
9. Numeric allowances and costs come from versioned plan configuration.

## 4. Reservation lifecycle

States: `reserved` -> `consumed` | `released` | `expired`.

```text
reserve()  -> reserved
success    -> consumed
failure    -> released  (refund, per policy)
cancel     -> released  (refund, per policy)
timeout    -> expired   (then released/reconciled)
```

Forbidden transitions: `consumed -> released` without an explicit adjustment policy; `released -> consumed`; `expired -> consumed`.

## 5. Atomic reservation algorithm

The reservation and the balance debit must commit in one transaction. The idempotency record must be inserted in the same transaction or checked under a unique constraint.

```text
BEGIN
  existing = SELECT * FROM reservation WHERE account_id = :a AND idempotency_key = :k
  IF existing EXISTS:
      IF existing.request_hash != :h: RETURN 409 IDEMPOTENCY_KEY_REUSE
      COMMIT; RETURN existing            -- replay, no new debit
  row = SELECT balance FROM credit_balance WHERE account_id = :a FOR UPDATE
  IF row.balance < :cost: ROLLBACK; RETURN 402 INSUFFICIENT_GENERATION_CREDITS
  INSERT reservation(id, account_id, job_id, amount=:cost, status='reserved', key=:k, hash=:h)
  UPDATE credit_balance SET balance = balance - :cost WHERE account_id = :a AND balance >= :cost
  IF rows_affected != 1: ROLLBACK; RETURN 409 GENERATION_CREDIT_RESERVATION_FAILED
  INSERT ledger_entry(type='reserve', amount=-:cost, balance_after=row.balance-:cost, reservation_id=...)
COMMIT
```

Rules:
- A conditional `UPDATE ... WHERE balance >= cost` is the final guard even with row locking.
- Never read-modify-write the balance without a transaction and a guard.
- Reservation TTL is configurable; expired reservations are reconciled by a job that also writes a ledger entry.

## 6. Idempotency

- Key scope: account plus operation.
- Store: key, request hash, response reference, created_at.
- Replay with the same key and same payload returns the original result, no new debit.
- Replay with the same key and a different payload returns `409 IDEMPOTENCY_KEY_REUSE`.
- Keys are never reused across accounts.
- Retention period is a product decision.
- Duplicate HTTP retries, timeouts, and worker restarts must all be safe.

## 7. Usage ledger

Entry types and sign convention:

| Type | Sign | Meaning |
|---|---|---|
| `grant` | + | Allowance or purchased credits |
| `reserve` | - | Hold for a job |
| `consume` | 0 or - | Finalize a hold (the debit was already reserved) |
| `refund` | + | Release a failed/cancelled hold |
| `reset` | + | Monthly renewal grant |
| `adjustment` | +/- | Audited manual correction |
| `expire` | + | Expired reservation reconciliation |

Each entry records: entry_id, account_id, job_id, reservation_id, type, amount, balance_after, occurred_at (UTC), idempotency_key, period_id, note, and actor for adjustments. Entries are immutable; corrections are new entries.

`consume` must not debit twice. The reserve entry already reduced the balance; consumption changes the reservation state and records the final outcome.

## 8. Monthly reset

- Period key: calendar month (`YYYY-MM`) or signup-anniversary period. **Product decision: OD-006.**
- Reset job is idempotent per account and period: a unique `(account_id, period_id, type='reset')` marker.
- Run in UTC after the period boundary.
- No rollover by default (`rollover: false`). If rollover is enabled by plan configuration, the grant adds to the remaining balance; otherwise the balance is set to the new allowance.
- Outstanding reservations survive a reset: the balance is the grant minus existing holds, or the reset is deferred until holds settle. Choose one rule in implementation and test it. Recommended: compute the new balance as `grant - active_holds`.
- Usage history is preserved; the reset never deletes ledger entries.
- The API returns remaining credits and the next reset timestamp.

## 9. Failed and cancelled jobs

- On `failed`: release the reservation with a `refund` entry unless the published policy says a failure is billable. **Product decision: OD-009.**
- On `cancelled`: same policy.
- Refund is guarded by the reservation state transition, so a duplicate worker message cannot double-refund.
- On `succeeded`: mark the reservation `consumed`, write a `consume` entry with amount 0 (no second debit), and attach the ledger references to the job.
- A job in an unknown state is never auto-refunded; it is quarantined for reconciliation.

## 10. Concurrency and reconciliation

- Concurrent jobs race only through the guarded transaction.
- A periodic reconciliation compares `CreditBalance` with the sum of ledger entries; any mismatch opens an incident and freezes new reservations for that account.
- Orphaned reservations older than the TTL are expired with a ledger entry.
- Duplicate ledger entries for the same `(reservation_id, type)` are rejected by a unique constraint.

## 11. API error contract

| Code | HTTP | When |
|---|---:|---|
| `INSUFFICIENT_GENERATION_CREDITS` | 402 | Balance below the operation cost; include the server-calculated next reset timestamp |
| `PLAN_UPGRADE_REQUIRED` | 403 | Format not entitled |
| `GENERATION_CREDIT_RESERVATION_FAILED` | 409 | Atomic reservation lost a race; no job starts |
| `IDEMPOTENCY_KEY_REUSE` | 409 | Same key, different payload |
| `RESERVATION_EXPIRED` | 409 | The hold expired before finalization |
| `ACCOUNT_RECONCILIATION_HOLD` | 423 | Ledger mismatch; reservations frozen |

## 12. Configuration values

None are set in this knowledge base. Allowance, operation costs, rollover, overage, and refund policy are listed in `docs/open-decisions.md`. Test fixtures may use clearly labeled synthetic numbers for arithmetic only; they are not product policy.

## 13. Required test coverage

See `tests/credit-accounting-test-cases.yaml`. Minimum: reservation success, insufficient balance, concurrent overspend, idempotent replay, conflicting idempotency key, successful job finalization, failed-job refund, no double refund, monthly reset idempotency, reset preserving holds, ledger immutability, entitlement ordering, and server-side trust.
