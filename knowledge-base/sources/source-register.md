# Source register

| ID | Source | Publisher | Intended use | Initial status | URL |
|---|---|---|---|---|---|
| SRC-PT-LICENSE-001 | Cisco Packet Tracer Software Offer Description / SEULA | Cisco | Commercial-use and license gate | Must be reviewed by counsel; written authorization required for other purposes | https://www.cisco.com/c/dam/en_us/about/doing_business/legal/seula/cisco-packet-tracer-software.pdf |
| SRC-PT-HELP-001 | Packet Tracer Help: Introduction | Cisco Packet Tracer help | Simulator purpose and modeling limitations | Reference | https://tutorials.ptnetacad.net/help/default/intro.htm |
| SRC-PT-FAQ-001 | Packet Tracer FAQ / Troubleshooting | Cisco Packet Tracer help | IOS model and device capability limitations | Reference; confirm against target release | https://tutorials.ptnetacad.net/help/default/faqTroubleShoot.htm |
| SRC-PT-TUT-001 | Packet Tracer Tutorials | Cisco Packet Tracer tutorials | Topology creation, configuration and UI workflows | Reference | https://tutorials.ptnetacad.net/tutorials72.htm |
| SRC-PT-DS-001 | Cisco Packet Tracer Data Sheet | Cisco | Initial protocol discovery only | Older document; not a current per-device compatibility guarantee | https://www.cisco.com/c/dam/en_us/training-events/netacad/course_catalog/docs/Cisco_PacketTracer_DS.pdf |
| SRC-PT-HELP-901 | Packet Tracer 9.0.1 installed help | Cisco | Device/module inventory, CLI command trees, Activity Wizard, IPC pages | Read locally on 2026-12-15 | https://tutorials.ptnetacad.net/help/default/ (local: `C:\Program Files\Cisco Packet Tracer 9.0.1\help\default`) |
| SRC-PT-IPC-HELP-001 | Packet Tracer IPC help | Cisco | ExApp IPC overview, Java Framework, PTMP, TCP port 39000 | Read on 2026-12-15 | https://tutorials.ptnetacad.net/help/default/ipc.htm |
| SRC-PT-IPC-API-001 | Packet Tracer Extensions API reference 8.1.0 | Cisco | IPC class/method reference: file open/save, ActivityFile, ActivityWizard, NetworkFile, SystemFileManager | Read on 2026-12-15 | https://tutorials.ptnetacad.net/help/default/IpcAPI/annotated.html |
| SRC-PT-SCRIPT-001 | Script Modules help | Cisco | Embedded ECMAScript engine, `.pki` interface declarations, delegates | Read on 2026-12-15 | https://tutorials.ptnetacad.net/help/default/scriptModules_scriptEngine.htm |
| SRC-PT-SAMPLES-901 | Packet Tracer 9.0.1 shipped sample files | Cisco | Technology-tagged `.pkt`/`.pka` examples (293 `.pkt`, 6 `.pka`) | Inventoried on 2026-12-15; file contents not inspected | `C:\Program Files\Cisco Packet Tracer 9.0.1\saves` |
| SRC-PT-PTFORGE-001 | PTForge documentation | r4chan842 (third party) | Independent example of automation through the official IPC API; MIT license; early development | Read on 2026-12-15; not endorsed | https://r4chan842.github.io/PTForge/introduction.html |
| SRC-PT-PYEX-001 | pt-python-examples | bfranske (third party) | Unofficial Python ExApp examples over PTMP | Read on 2026-12-15; author states they are basic and not thoroughly checked | https://github.com/bfranske/pt-python-examples |
| SRC-PT-PKTFORMAT-001 | packet-tracer-pkt-format | aacanadaa (third party) | Offline `.pkt`/`.pka` codec built by reverse engineering | Read on 2026-12-15; legal and reliability risk; not endorsed | https://github.com/aacanadaa/packet-tracer-pkt-format |

## Evidence policy
1. Record the exact source URL, title, publisher, retrieval date and relevant section for each technical claim.
2. Record the Packet Tracer version and exact device model used in every hands-on compatibility test.
3. A protocol appearing in a general feature list does not prove support on every device.
4. Real IOS documentation is not proof of Packet Tracer support.
5. When sources conflict, mark the claim `unknown`, record the conflict, and test it.
6. Do not copy proprietary Cisco documentation wholesale into this repository. Store concise original summaries and citations, and review reuse rights.
7. Keep license evidence separate from technical capability evidence.

## Retrieval log

| Source ID | Retrieved | Result |
|---|---|---|
| SRC-PT-HELP-001 | 2026-12-15 | Introduction page read. Extracted the medium-fidelity statement, device categories, supported protocol summary, and the list of entries with substantial modeling limitations. |
| SRC-PT-FAQ-001 | 2026-12-15 | FAQ read. Extracted simplified IOS model, device-count limit, `.pka` containing multiple `.pkt` networks, and backward/forward file compatibility behavior. |

Other registered sources were not retrieved during this consolidation and keep their initial status.
