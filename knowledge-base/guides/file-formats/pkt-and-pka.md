# Guide: `.pkt` and `.pka` file formats

## Purpose
Define what is documented about Packet Tracer file formats, what the generator may rely on, and what must remain an explicit unknown.

## Documented facts
- Packet Tracer creates `.pkt` network simulation files and `.pka` activity files.
- A `.pka` activity file contains multiple `.pkt` networks: at minimum an initial network and an answer network, which can be exported separately through the Activity Wizard.
- `.pkz` is a packaged activity archive that can include a `.pka`/`.pkt` plus images and other companion files.
- Packet Tracer does not support forward compatibility of save files: a file saved by a newer version may not open in an older version.
- Backward compatibility is limited: older files generally load in newer releases, but behavior is not guaranteed, especially for scripted or web-content devices created before 7.3.0.

Sources: `SRC-PT-FAQ-001`.

## What is not documented here
The byte-level container structure, compression, encryption, and internal schema of `.pkt`/`.pka` files are proprietary and not specified in the supplied sources. Do not reverse-engineer or invent them in this knowledge base. The serializer is a separate engineering milestone with its own legal and technical review.

## Generator contract
A generated artifact record must include:

```yaml
artifact_id: ...
output_format: pkt | pka
packet_tracer_version: "9.0.1"
source_topology_id: ...
validation_report_id: ...
entitlement_decision_id: ...
credit_reservation_id: ...
file_hash: null          # filled after serialization
acceptance_test_ids: []  # filled only after opening in Packet Tracer
```

## Rules
- Never claim a file opens in Packet Tracer without an acceptance test.
- Never claim cross-version compatibility; record the exact version that produced the file and the version that opened it.
- Keep initial and answer networks distinct for `.pka`.
- Do not embed credentials or secrets in artifacts or reports.
- Treat a schema-valid artifact as structurally promising, not functional.

## Related
- `docs/architecture.md`
- `compatibility/version-matrix.yaml`
- `skills/export-readiness/SKILL.md`
