# Versioning policy

- The knowledge base has its own semantic version, independent of Packet Tracer.
- Every device, interface, command and feature compatibility claim is keyed by exact Packet Tracer version.
- Major-family labels (8.x, 9.x) are discovery/grouping labels only.
- New Packet Tracer releases start as `unknown` / `not_tested`.
- Changes to a guide or skill that alter generation behavior require updated fixtures and tests.
- Never silently upgrade an old project to a newer Packet Tracer compatibility profile.
- Store the target Packet Tracer version in every generation job and export manifest.


## Commercial plan access

The generator's plan entitlements are separate from Packet Tracer version compatibility. `.pkt` generation is included in the basic tier; `.pka` generation requires an upgraded platform plan. See `commercial/output-format-entitlements.md`. A user having the required plan does not imply that a `.pka` output is compatible or validated for every Packet Tracer release.
