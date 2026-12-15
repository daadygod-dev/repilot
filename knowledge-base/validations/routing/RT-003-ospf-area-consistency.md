# RT-003 - OSPF area consistency

- Severity: error
- Scope: OSPF-enabled interfaces and adjacencies.
- Input: OSPF process records and topology links.
- Preconditions: OSPF is configured on at least one interface.
- Algorithm: each interface belongs to exactly one area; both ends of an adjacency must agree on area; every non-backbone area must have an ABR path to area 0.
- Output: interface, area(s), link, reason.
- Suggested fix: correct the area assignment or add an ABR path.

## Tests
1. Both ends of a link in area 0: pass.
2. Interface assigned to two areas: fail.
3. Area mismatch across a link: fail.
4. Area 1 with no ABR path to area 0: fail.
5. Area 1 through an ABR with a backbone link: pass.
