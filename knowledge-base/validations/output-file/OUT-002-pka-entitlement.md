# OUT-002 - `.pka` output entitlement

- Severity: error
- Scope: generation jobs requesting `pka`.
- Input: authenticated account entitlements and requested outputs.
- Preconditions: the job requests the `pka` format.
- Algorithm: resolve entitlements server-side; `pka_generation` must be present. Reject with `PLAN_UPGRADE_REQUIRED` before generation when absent. Never silently convert to `.pkt`.
- Output: decision, feature, error code, upgrade destination.
- Suggested fix: upgrade the plan or request `.pkt` explicitly.

## Tests
1. Upgraded account with `pka_generation` requests pka: pass.
2. Free account requests pka: fail with `PLAN_UPGRADE_REQUIRED`.
3. Client self-grants the entitlement: fail.
4. Free account requests both formats: fail before generation.
5. Upgraded account requests both formats: pass.
