# OUT-001 - `.pkt` output entitlement

- Severity: error
- Scope: generation jobs requesting `pkt`.
- Input: authenticated account entitlements and requested outputs.
- Preconditions: the job requests the `pkt` format.
- Algorithm: resolve entitlements server-side from trusted records; `pkt_generation` must be present. Client-supplied plan claims are ignored.
- Output: decision, entitlement reference, error code if denied.
- Suggested fix: restore the entitlement or request a supported format.

## Tests
1. Account with `pkt_generation` requests pkt: pass.
2. Account without `pkt_generation` requests pkt: fail.
3. Client claims the entitlement but server records lack it: fail.
4. Request for both formats on a free account: fail before generation.
