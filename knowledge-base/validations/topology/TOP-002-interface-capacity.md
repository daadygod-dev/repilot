# TOP-002 — Interface connection capacity

- Severity: error
- Algorithm: count links attached to each interface and compare with the device catalogue's allowed connection capacity.
- Preconditions: exact device catalogue record exists.
- If catalogue record is missing or capacity is unknown: block generation with a compatibility finding; do not guess.

## Tests
1. One link on a single-connection interface: pass.
2. Excess links on an interface: fail.
3. Unknown interface capacity: fail (blocked).
