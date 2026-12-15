# SW-001 - Access port references an existing VLAN

- Severity: error
- Scope: switch access ports.
- Input: validated topology object plus VLAN plan.
- Preconditions: an interface is declared as an access port.
- Algorithm: the port's `vlan_id` must exist in the VLAN plan and must not be a trunk-allowed-only VLAN.
- Output: device, interface, referenced VLAN ID.
- Suggested fix: create the VLAN or change the port assignment.

## Tests
1. Access port references an existing VLAN: pass.
2. Access port references a missing VLAN: fail.
3. Access port has no VLAN ID: fail.
4. Trunk port is evaluated by trunk rules, not this rule: pass (not applicable).
