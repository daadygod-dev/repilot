# TOP-003 - Unique identifiers

- Severity: error
- Scope: device, interface, link, segment, and VLAN identifiers within one topology.
- Input: validated topology object.
- Preconditions: identifiers are declared.
- Algorithm: build a namespace per object type; flag duplicates. Interface identity is the pair (device ID, interface name); the same interface name may exist on different devices.
- Output: object type, duplicate ID, and every location where it appears.
- Suggested fix: assign a stable unique ID and update references.

## Tests
1. All device IDs distinct: pass.
2. Two devices share an ID: fail.
3. Same interface name `G0/0` on two different devices: pass.
4. Two interfaces on one device share a name: fail.
5. Two links share an ID: fail.
