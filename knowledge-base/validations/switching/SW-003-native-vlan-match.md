# SW-003 - Native VLAN matches on trunks

- Severity: error
- Scope: every trunk link.
- Input: trunk policy records.
- Preconditions: native VLAN is declared at both ends.
- Algorithm: compare native VLAN IDs; flag mismatch. Also flag a native VLAN that is not in the allowed list or that carries user traffic without policy.
- Output: link ID, both native VLAN IDs, allowed list.
- Suggested fix: align native VLAN policy at both ends.

## Tests
1. Native VLAN 99 at both ends: pass.
2. Native VLAN 99 vs 1: fail.
3. Native VLAN missing at one end: fail.
4. Native VLAN not in allowed list: fail.
5. Native VLAN matches and is allowed: pass.
