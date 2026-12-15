# SW-004 - Switching loop risk

- Severity: warning (error when no loop-prevention evidence exists for a redundant path)
- Scope: Layer 2 graph per VLAN.
- Input: validated topology object with links between switches plus STP evidence records.
- Preconditions: at least two Layer 2 paths exist between two switches in the same VLAN.
- Algorithm: build an undirected graph per VLAN; detect cycles. If a cycle exists, require an evidenced loop-prevention mechanism (STP/RSTP/EtherChannel policy). Without evidence, escalate to error.
- Output: VLAN ID, cycle path, link IDs, loop-prevention evidence status.
- Suggested fix: remove the redundant link or provide evidenced loop prevention.

## Tests
1. Simple chain, no cycle: pass.
2. Triangle of switches in one VLAN with no STP evidence: fail.
3. Triangle with documented STP: pass with warning.
4. Redundant links in different VLANs that do not share a broadcast domain: pass.
5. Cycle spanning two VLANs with trunk overlap: fail.
