# TOP-004 - Segment VLAN reference

- Severity: error
- Scope: segments and interfaces that reference a VLAN.
- Input: validated topology object with segments and VLAN IDs.
- Preconditions: at least one VLAN-referencing object exists.
- Algorithm: collect declared VLAN IDs from segments of kind `vlan`; every interface `vlan_id` and every segment `vlan_id` must resolve to one declared VLAN.
- Output: referencing object, missing VLAN ID.
- Suggested fix: declare the VLAN or correct the reference.

## Tests
1. Interface references a declared VLAN: pass.
2. Interface references an undeclared VLAN: fail.
3. Segment of kind `vlan` has no VLAN ID: fail.
4. Segment of kind `subnet` has no VLAN ID: pass.
5. Two segments declare the same VLAN ID for the same purpose: pass if the VLAN is one broadcast domain.
