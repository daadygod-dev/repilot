# SVC-001 - DHCP pools do not overlap

- Severity: error
- Scope: all DHCP pools and dynamic ranges.
- Input: DHCP plan.
- Preconditions: two or more pools or a pool plus a static range exist.
- Algorithm: compare each pool's usable range with every other pool range and with static host addresses; flag intersections.
- Output: pool IDs, overlapping range.
- Suggested fix: shrink or renumber one pool.

## Tests
1. Two pools on disjoint subnets: pass.
2. Two pools share an address: fail.
3. A static server address falls inside a pool range: fail.
4. Pool range extends outside its own subnet: fail.
5. Two pools on the same subnet with disjoint ranges: pass with warning.
