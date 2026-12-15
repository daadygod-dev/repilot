# Guide: Wireless

## Scope
Wireless segments in Packet Tracer: access points, wireless routers, SSIDs, security, and client association.

## Documented Packet Tracer support
The official help lists 802.11 a/b/g/n wireless with substantial modeling limitations, plus wireless access points and wireless routers as device categories.

Sources: `SRC-PT-HELP-001`.

## What the simulation does and does not model
- It can model association between a client and an access point, SSIDs, and common security modes exposed by the device GUI.
- It is not a radio-frequency simulator. Do not claim coverage maps, interference, throughput, or roaming behavior.
- Do not assume support for newer standards (for example 802.11ac/ax) unless a specific release documents it.

## SSID record

```yaml
ssid: CORP-WIFI
purpose: internal
security: "wpa2-psk"        # exact modes must be captured from the device GUI
vlan_id: 20
subnet: "192.0.2.0/24"
dhcp_pool: DHCP-VLAN20
guest: false
evidence_status: unknown
```

## Design rules
1. Every SSID maps to a wired integration point: VLAN or subnet.
2. Guest SSIDs must not share an internal subnet without policy.
3. Client addressing must be defined: DHCP or static.
4. Security mode must be one the device actually exposes.
5. Do not exceed a device's SSID count without evidence.
6. Record channel and band as assumptions, not measured facts.
7. Association is not authentication proof.

## Verification
- Design-time: SSID-to-VLAN mapping, DHCP path, security mode declared, guest isolation.
- Runtime: client associates, receives an address, and reaches intended destinations; only after a Packet Tracer test.

## Related
- `skills/wireless/SKILL.md`
- `guides/packet-tracer/device-limitations.md`
