# Device catalogue policy

Do not populate this catalogue by guessing from real Cisco product specifications.

For each Packet Tracer model, inspect the actual device in the target Packet Tracer release and record:
- exact model name as shown in the application;
- available physical interfaces and interface names;
- modular slots and compatible modules;
- feature support by model/version;
- source IDs and reproducible test IDs.

A record with `unknown` status is not eligible for automatic generation.

## Current state

`devices/catalogue/` contains category-level records for the device categories documented in the official Packet Tracer help: routers, switches, multilayer switches, PCs, laptops, servers, access points, wireless routers, ASA appliances, DSL/cable modems, clouds, hubs, and bridges.

Each record documents only that the category exists. Exact models, interfaces, modules, and features are `unknown`. This is intentional: no capability may be invented.

## Evidence fields

`device-record.schema.json` supports optional `presence`, `notes`, and `test_ids` fields in addition to the original required fields. `presence` describes whether the category or model is documented or verified; `compatibility_status` describes overall generation eligibility.

