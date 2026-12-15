# Guide: Packet Tracer device limitations

## Why this guide exists
Packet Tracer uses simplified device and protocol models. A real Cisco datasheet or IOS command reference is not evidence that a Packet Tracer model supports the same feature.

## Documented facts (from official Packet Tracer help)

- Packet Tracer supports a small subset of features found on Cisco devices; its routers and switches use simplified IOS models.
- Device categories include routers, switches, hosts (server, desktop, laptop), hubs, bridges, wireless access points, wireless routers, clouds, ASA security appliances, and DSL/cable modems.
- The number of devices is limited by available memory, and very large networks degrade the experience.
- The supported protocol list includes LAN, switching, TCP/IP, routing, security, QoS, and WAN families, but several entries are marked with substantial modeling limitations: CSMA/CD, 802.11 a/b/g/n, STP, RSTP, multilayer switching, TCP, UDP, IPv4, IPv6, PPP, Frame Relay, and NBAR.

Sources: `SRC-PT-HELP-001`, `SRC-PT-FAQ-001`.

## What this means for the generator

1. Model capability per exact Packet Tracer version and device, not per product family.
2. Treat interface names and counts as catalogue data captured from the application.
3. Treat CLI command acceptance as a separately tested capability.
4. Prefer a small verified feature set over a broad unverified one.
5. Never infer support from the protocol list alone; it does not prove per-device support.
6. Never infer support from real Cisco IOS documentation.

## Evidence record for a device feature

```yaml
device_id: PT-...
packet_tracer_version: "9.0.1"
feature_id: ospf.single_area
status: unknown        # verified | documented | unsupported | unknown | not_tested
source_ids: []
test_ids: []
notes: "Requires hands-on inspection in the target release."
```

## Status rules

- `verified`: reproducible test evidence exists for the exact version and device.
- `documented`: an identified source supports it, but this project has not tested it.
- `unsupported`: known not to work for the target.
- `unknown`: insufficient evidence; block automatic generation.
- `not_tested`: a target exists but no test was executed.

## Device catalogue policy
Do not populate device records by guessing from Cisco product specifications. Inspect the device in Packet Tracer and record the exact model name, interfaces, slots, modules, and features.
