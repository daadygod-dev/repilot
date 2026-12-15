# IP-003 - Overlapping IPv4 subnets

- Severity: error
- Scope: IPv4 prefixes assigned to distinct segments or routed interfaces.
- Input: validated topology object with segment prefixes and interface addresses.
- Preconditions: two or more IPv4 prefixes are present.
- Algorithm: normalize each prefix with Python `ipaddress`; flag any pair where one network contains the other's network address or broadcast address, or where `overlaps()` is true.
- Ignore: identical prefixes on the same segment object declared once.
- Output: one finding per overlapping pair, listing both segment IDs, prefixes, and the overlapping range.
- Suggested fix: renumber one segment or split the requirement into disjoint prefixes with user approval.

## Tests
1. Two disjoint prefixes: pass.
2. A /24 and a /25 inside it: fail.
3. Identical prefix on the same segment: pass (single object).
4. Identical prefix on two different segments: fail.
5. Adjacent but non-overlapping prefixes: pass.
