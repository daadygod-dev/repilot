# CFG-001 - Configuration reference integrity

- Severity: error
- Scope: generated configuration plans.
- Input: configuration plan records.
- Preconditions: configuration generation has produced a plan.
- Algorithm: every referenced device, interface, VLAN, ACL, pool, route, and NAT rule must resolve to an object in the validated plans; every generated section must trace to a source requirement or plan record; no orphan or duplicate section is allowed.
- Output: configuration line or section, unresolved reference.
- Suggested fix: correct the reference or regenerate from validated objects.

## Tests
1. All references resolve: pass.
2. Interface reference missing from topology: fail.
3. ACL applied but never defined: fail.
4. Duplicate interface section: fail.
5. Every section has provenance: pass.
