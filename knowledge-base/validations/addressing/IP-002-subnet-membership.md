# IP-002 — IPv4 address belongs to configured subnet

- Severity: error
- Preconditions: interface address and intended subnet are present.
- Algorithm: parse address and prefix with Python `ipaddress`; verify address belongs to the configured subnet.
- Additional checks: reject network and broadcast addresses for ordinary host interfaces; allow only where interface role and policy explicitly permit.
- Output: device/interface, assigned address, intended prefix and reason.

## Tests
- Valid host address in subnet: pass.
- Address outside intended subnet: fail.
- Network address assigned to ordinary host: fail.
- Broadcast address assigned to ordinary host: fail.
- Missing address: skip this rule; other completeness rules may report it.
