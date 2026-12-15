# IP-004 - Gateway belongs to its subnet

- Severity: error
- Scope: default gateway addresses for Layer 3 segments.
- Input: validated topology object with segment prefixes and gateway assignments.
- Preconditions: a segment declares both a prefix and a gateway.
- Algorithm: parse both with Python `ipaddress`; the gateway must be a usable host address inside the prefix and must not equal the network or broadcast address.
- Ignore: segments with no gateway when no off-segment traffic is required.
- Output: segment ID, prefix, gateway, and reason.
- Suggested fix: assign a gateway from the segment's usable host range.

## Tests
1. Gateway inside the prefix: pass.
2. Gateway outside the prefix: fail.
3. Gateway equals the network address: fail.
4. Gateway equals the broadcast address: fail.
5. Segment with no gateway and no off-segment requirement: pass.
