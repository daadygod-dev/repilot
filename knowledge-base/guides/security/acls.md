# Guide: ACLs

## Scope
Standard, extended, and named ACL design for Packet Tracer topologies.

## Documented Packet Tracer support
The official help lists ACLs (standard, extended, and named). Per-device support, wildcard behavior, and named-ACL support remain unverified.

Source: `SRC-PT-HELP-001`.

## Semantics
- Rules are evaluated top-down; the first match wins.
- Every ACL ends with an implicit deny.
- A standard ACL matches source only.
- An extended ACL matches source, destination, protocol, and ports.
- Wildcard masks invert the bits that must match.

## Design rules
1. Write intent as flows first: source, destination, protocol, port, action.
2. Choose the weakest ACL type that expresses the policy.
3. Order rules from most specific to general.
4. Add explicit permits and denies for critical flows.
5. Apply close to the source for standard ACLs and as close to the destination as practical for extended ACLs.
6. Verify direction (`in`/`out`) relative to the interface.
7. Validate wildcard masks arithmetically.
8. Keep NAT match ACLs separate from security ACLs.
9. Do not assume numbered-ACL ranges, named ACLs, or `established` behavior are identical to real IOS.

## Flow evaluation table

```yaml
flows:
  - id: FLOW-001
    source: "192.0.2.0/24"
    destination: "198.51.100.10/32"
    protocol: tcp
    port: 443
    expected: permit
    matched_rule: 10
```

## Verification
- Design-time: shadowing, unreachable rules, wrong direction, wildcard arithmetic.
- Runtime: test packets through the topology; only after a Packet Tracer test.

## Related
- `skills/acl/SKILL.md`
- `validations/configuration/CFG-001-configuration-reference-integrity.md`
