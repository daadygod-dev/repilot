# IP-001 — Duplicate IPv4 address

- Severity: error
- Scope: IPv4 addresses assigned to active Layer 3 interfaces in the same routing domain.
- Input: validated topology object.
- Ignore: interfaces with no IPv4 address.
- Detect: two or more active interfaces assigned the same IPv4 address in the same routing domain.
- Output: one finding per duplicated address group, listing every conflicting device/interface.
- Suggested fix: assign unique addresses from the intended subnet.

## Tests
1. Two interfaces with different addresses: pass.
2. Two interfaces with the same address in the same routing domain: fail.
3. Unassigned interface alongside one assigned interface: pass.
4. Same address in separate routing domains: policy-dependent; do not flag until routing-domain semantics are explicit.
5. Malformed address: fail schema/input validation, not IP-001.
