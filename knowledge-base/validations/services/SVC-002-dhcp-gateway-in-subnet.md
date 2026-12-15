# SVC-002 - DHCP default gateway is inside the pool subnet

- Severity: error
- Scope: DHCP pools with a default router option.
- Input: DHCP plan and segment prefixes.
- Preconditions: a pool declares a gateway.
- Algorithm: the gateway must be a usable host address inside the pool's network/mask and must not be inside the dynamic range unless explicitly reserved.
- Output: pool ID, gateway, prefix, reason.
- Suggested fix: correct the gateway or the pool prefix.

## Tests
1. Gateway inside the subnet: pass.
2. Gateway outside the subnet: fail.
3. Gateway inside the dynamic range: fail.
4. Gateway equals the network address: fail.
5. Pool without a gateway on an isolated segment: pass with warning.
