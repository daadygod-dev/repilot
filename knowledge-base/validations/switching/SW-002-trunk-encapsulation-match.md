# SW-002 - Trunk encapsulation matches at both ends

- Severity: error
- Scope: every trunk link.
- Input: validated topology object plus trunk policy records.
- Preconditions: both endpoints are declared as trunks.
- Algorithm: compare encapsulation values at both ends; both must be identical and supported by device evidence. Flag an access/trunk mix.
- Output: link ID, endpoint interfaces, encapsulation values, evidence status.
- Suggested fix: set the same supported encapsulation on both ends.

## Tests
1. Both ends dot1q: pass.
2. One end dot1q, other end ISL: fail.
3. One end trunk, other end access: fail.
4. Encapsulation not evidenced for the model: fail (blocked).
5. Both ends dot1q on a supported model: pass.
