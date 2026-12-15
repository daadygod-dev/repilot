# Remaining blockers

- Date: 2026-12-15
- Status: open

## Legal and access

1. **Cisco authorization.** Commercial use and distribution of a Packet Tracer generator require written Cisco authorization or a partnership. The exporter stays refusing until then.
2. **Deployment model.** In-app ExApp, server-hosted Packet Tracer, or a text-only fallback is undecided (`OD-013`, `OD-014`, `OD-017` in the knowledge base).
3. **`.pka` scope.** IPC-controlled Activity Wizard creation is explicitly not supported by the Extensions API. `.pka` may require manual activity authoring (`OD-015`).

## Technical evidence

4. **No Packet Tracer acceptance test.** No `.pkt` or `.pka` was opened or generated.
5. **No ExApp proof of concept.** The IPC file operations are documented but not exercised.
6. **Packet Tracer 8.x unavailable.** 8.x compatibility remains `not_tested`. The 9.0.0 and 9.0.1 help trees also differ, so 9.0.1 evidence is not transferred to 9.0.0.
7. **Device capabilities unknown.** The catalogue has documented category and model presence, but no verified interface names, modules, or CLI commands per model.
8. **Acceptance harness absent.** Automated L4/L5 testing needs an authorized Packet Tracer instance driven through IPC.

## Product decisions

9. **Credit values unset.** Allowance, `.pkt`/`.pka` costs, reset method, overage, and refund policy remain open. No default is invented in code or schema.
10. **Billing runtime not implemented.** The commercial specifications exist, but this phase did not build billing.

## Engineering limits in this phase

11. **Requirements parser is a subset.** It recognizes device counts, subnets, VLANs, OSPF areas, DHCP, output formats, and Packet Tracer versions. It does not derive links, interfaces, gateways, DHCP servers, or OSPF router IDs; those become open questions.
12. **Evidence-dependent rules skip.** `TOP-002`, `SW-002`, `SW-003`, `RT-003`, `DEV-001`, `IF-001`, `CFG-001`, `OUT-001`, and `OUT-002` need evidence or plans that the default IR does not carry.
13. **Exporter is a boundary only.** It returns `not_authorized`, `unsupported`, or `not_implemented`. This is intentional.

## External input still needed

14. The seven findings from the previous independent audit were not supplied, so they could not be reconciled. This is recorded in `knowledge-base/docs/knowledge-base-audit.md`.
