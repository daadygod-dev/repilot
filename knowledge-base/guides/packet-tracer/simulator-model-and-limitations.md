# Guide: Packet Tracer simulator model and limitations

## Core principle
Packet Tracer is a simulation environment with simplified device and protocol models. It is not a full implementation of every feature available on physical Cisco devices.

## Generator implications
- Treat Packet Tracer compatibility as a first-class data field.
- Maintain compatibility per Packet Tracer version, device model and feature.
- Do not use real IOS command references as the sole source of command support.
- Prefer a small verified feature set over a broad unverified one.
- Label simulation limitations in generated reports.

## Required evidence for a feature
A feature record should include:
- feature ID and human-readable name;
- target Packet Tracer version;
- device model(s);
- compatibility status;
- source IDs;
- test fixture ID and result, when tested;
- notes on known limitations.

## Documented protocol support and modeling limits

The official Packet Tracer help describes a medium-fidelity simulation with simplified device and protocol models. Its supported protocol summary includes:

- **LAN:** Ethernet (including CSMA/CD), 802.11 a/b/g/n wireless, PPPoE.
- **Switching:** VLANs, 802.1Q, trunking, VTP, DTP, STP, RSTP, multilayer switching, EtherChannel, LACP, PAgP, IP CEF.
- **TCP/IP:** HTTP, HTTPS, DHCP, DHCPv6, Telnet, SSH, TFTP, DNS, TCP, UDP, IPv4, IPv6, ICMP, ICMPv6, ARP, IPv6 ND, FTP, SMTP, POP3, VoIP (H.323).
- **Routing:** static, default, RIPv1, RIPv2, EIGRP, single-area OSPF, multi-area OSPF, BGP, inter-VLAN routing, redistribution.
- **Other:** ACLs (standard, extended, named), CDP, NAT (static, dynamic, inside/outside, overload), NATv6, NetFlow.
- **WAN:** HDLC, SLARP, PPP, Frame Relay.
- **Security:** IPsec, GRE, ISAKMP, NTP, AAA, RADIUS, TACACS, SNMP, SSH, Syslog, CBAC, zone-based policy firewall, IPS.
- **QoS:** Layer 2 QoS, Layer 3 DiffServ QoS, FIFO hardware queues, priority queuing, custom queuing, weighted fair queuing, MQC, NBAR.

Entries marked with an asterisk in the official help carry **substantial modeling limitations**: CSMA/CD, 802.11 a/b/g/n, STP, RSTP, multilayer switching, TCP, UDP, IPv4, IPv6, PPP, Frame Relay, and NBAR.

A protocol appearing in this list does not prove support on every device or exact version. The FAQ also states that Packet Tracer supports only a small subset of features found on Cisco devices and uses simplified IOS models.

## Device-count limit

The number of devices is bounded by available memory; large networks degrade performance. The generator must treat topology size as a compatibility dimension rather than assuming unlimited devices.

## Sources
See `sources/source-register.md`, especially SRC-PT-HELP-001 and SRC-PT-FAQ-001. Both were retrieved on 2026-12-15.
