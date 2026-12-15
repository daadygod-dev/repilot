# Packet Tracer 8.x / 9.x compatibility test plan

## Supported product families
The product requirement is to support both Packet Tracer 8.x.x and 9.x.x.

This is a family-level product commitment, not a claim that every release, device,
command, protocol, or file feature is already verified.

## Initial exact-version targets
- 8.2.2: representative 8.x baseline.
- 9.0.0: initial 9.x baseline.
- 9.0.1: additional 9.x patch-level target.

Add exact versions as customers request them and as test environments become available.
Do not infer compatibility for 8.0, 8.1, 8.2.0, 8.2.1 or future 9.x releases.

## Test dimensions
For each exact version, record:
1. Application launches and reports expected version.
2. Device model exists in the palette.
3. Exact interface names and counts.
4. Module availability and slot behavior.
5. Feature/protocol availability on each relevant device.
6. CLI command acceptance and resulting running configuration.
7. `.pkt` file opens, saves, closes and reopens.
8. Links, device placement and interface assignments persist.
9. Simulation behavior and end-to-end connectivity.
10. `.pka` activity opens and assessment/checking behavior works, if PKA is in scope.

## Test record fields
- test_id
- Packet Tracer exact version/build
- OS and architecture
- device model
- feature or file behavior
- setup steps
- expected result
- actual result
- evidence artifact/log/screenshot
- tester and date
- status: pass / fail / blocked

## Release gate
A release may claim support for an exact version only after required test suites pass.
For family-level marketing, publish the exact tested versions prominently and qualify
untested releases as not yet verified.
