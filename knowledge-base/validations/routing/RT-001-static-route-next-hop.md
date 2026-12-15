# RT-001 - Static route next hop is reachable

- Severity: error
- Scope: static routes with an explicit next-hop address.
- Input: validated topology object plus routing plan.
- Preconditions: a static route declares a next hop.
- Algorithm: the next hop must belong to a directly connected subnet of the owning device, or be resolvable recursively through a route whose next hop is directly connected. Flag unreachable and self-referencing next hops.
- Output: device, destination prefix, next hop, reason.
- Suggested fix: use a reachable next hop or fix addressing.

## Tests
1. Next hop on a connected subnet: pass.
2. Next hop outside every connected subnet and not resolvable: fail.
3. Next hop resolves recursively through a default route: pass with warning.
4. Next hop equals the device's own interface address: fail.
5. Exit-interface-only route: not applicable.
