# TOP-001 — Link endpoints exist

- Severity: error
- Algorithm: every link's `a_device`, `b_device`, `a_interface`, and `b_interface` must resolve to declared topology objects.
- Output: link ID and unresolved endpoint.

## Tests
1. Valid link: pass.
2. Unknown device: fail.
3. Unknown interface: fail.
