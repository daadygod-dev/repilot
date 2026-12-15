---
name: packet-tracer-wireless
description: Design wireless segments, SSIDs, security, and associations for a Packet Tracer topology. Use when access points, wireless routers, or wireless clients are required.
---

# Skill: Wireless

## Objective
Produce a wireless plan that states SSID, security, channel/band assumptions, association policy, and the wired integration point without overstating Packet Tracer's wireless fidelity.

## Required inputs
- Requirements: wireless coverage, number of SSIDs, security type, guest isolation, client count.
- Topology and addressing plan for the wired distribution side.
- Access-point and wireless-router catalogue records with compatibility evidence.

## Procedure
1. Identify wireless segments and the wired VLAN or subnet each maps to.
2. Define each SSID: name, purpose, security (for example WPA2-PSK or open), and whether it is guest or internal.
3. Define client association policy: which clients join which SSID.
4. Choose access point or wireless router placement from evidenced catalogue records.
5. Define the wired uplink: trunk or access port, and the VLAN or subnet for each SSID where supported.
6. Define DHCP or static addressing for wireless clients.
7. Record channel and band assumptions; do not claim real RF coverage from a simulation.
8. Check model support for each SSID, security mode, and band. Unknown support blocks generation.
9. Record the limitations of the wireless model in the output report.

## Rules
- Packet Tracer wireless is a simulation; do not claim real-world coverage, interference, or throughput.
- Do not assume a model supports multiple SSIDs, every security type, or both bands.
- Do not expose a guest SSID to internal VLANs without an explicit policy.
- Association is not authentication proof; record both SSID policy and client credentials.
- 802.11 a/b/g/n are documented in the official help with substantial modeling limitations; newer standards are not assumed.

## Output requirements
- SSID table: name, purpose, security, VLAN/subnet, DHCP reference.
- Access point records: device, uplink interface, SSIDs, band/channel assumptions.
- Client association table.
- Compatibility findings and simulation limitations.

## Failure conditions
- SSID without a wired integration point.
- Security mode unsupported or unknown.
- Guest and internal traffic share a subnet without policy.
- More SSIDs or clients than the evidenced device limit.
- Wireless client has no addressing path.

## Acceptance tests
- An SSID mapped to one VLAN and one DHCP pool passes.
- A guest SSID mapped to the internal subnet is flagged.
- An unsupported security mode blocks generation.
- A wireless client without an addressing path is reported.

## References
- `guides/wireless/wireless.md`
- `guides/packet-tracer/device-limitations.md`
- `validations/services/SVC-002-dhcp-gateway-in-subnet.md`
