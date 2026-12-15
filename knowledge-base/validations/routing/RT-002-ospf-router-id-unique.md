# RT-002 - OSPF router ID is unique

- Severity: error
- Scope: all OSPF speakers in one OSPF domain.
- Input: OSPF process records.
- Preconditions: at least two speakers exist.
- Algorithm: collect router IDs per process/domain; flag duplicates. Also flag a router ID of 0.0.0.0 and an ID that is not a valid 32-bit IPv4 address.
- Output: duplicated router ID and every device using it.
- Suggested fix: assign a unique stable router ID, preferably a loopback address.

## Tests
1. Distinct router IDs: pass.
2. Two routers share 1.1.1.1: fail.
3. Router ID 0.0.0.0: fail.
4. Same ID in two independent OSPF domains with no overlap: pass.
5. Two processes on one router share an ID: pass with warning.
