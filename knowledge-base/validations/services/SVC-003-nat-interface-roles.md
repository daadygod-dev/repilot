# SVC-003 - NAT interface roles are consistent

- Severity: error
- Scope: devices performing NAT.
- Input: NAT plan.
- Preconditions: at least one NAT rule exists.
- Algorithm: every participating interface has exactly one role (`inside` or `outside`); no interface has both; at least one inside and one outside interface exist; inside and outside prefixes do not overlap unless explicitly designed.
- Output: device, interface, role(s), reason.
- Suggested fix: correct roles or the address plan.

## Tests
1. One inside and one outside interface: pass.
2. Same interface labeled inside and outside: fail.
3. No outside interface: fail.
4. Overlapping inside and outside subnets: fail unless design flag set.
5. Two inside interfaces and one outside: pass.
