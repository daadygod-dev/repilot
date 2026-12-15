# Open decisions

Product decisions that must be made by the product owner. No value has been invented anywhere in this knowledge base.

| ID | Decision | Why it matters | Blocking | Current status |
|---|---|---|---|---|
| OD-001 | Free-plan monthly generation-credit allowance | Defines the free tier | Yes, before billing launch | Open |
| OD-002 | Paid-plan monthly allowance | Defines paid plans | Yes, before billing launch | Open |
| OD-003 | Credit cost of one `.pkt` generation | Needed for reservations | Yes, before billing launch | Open |
| OD-004 | Credit cost of one `.pka` generation | Needed for reservations | Yes, before billing launch | Open |
| OD-005 | Whether regeneration/revision consumes credits | Affects fairness and ledger design | Yes | Open |
| OD-006 | Monthly reset method: calendar month or signup anniversary | Affects balance and reset job | Yes | Open |
| OD-007 | Paid-plan overage policy | Affects exhaustion behavior | Yes | Open |
| OD-008 | Paid-plan rollover policy | Affects balance carry-over | No | Open |
| OD-009 | Failed-job refund policy | Required for finalization rules | Yes | Open |
| OD-010 | Plan names and prices | Commercial packaging | Yes, before billing launch | Open |
| OD-011 | Which exact Packet Tracer releases to prioritize for acceptance testing | Drives evidence work | No | Open |
| OD-012 | Written Cisco authorization for the intended commercial workflow | Legal release gate | Yes, before commercial release | Open |
| OD-013 | File-generation path: in-app ExApp/Script Module, server-hosted Packet Tracer, or text-only fallback | Determines architecture and licensing | Yes, before exporter work | Open |
| OD-014 | Cisco engagement model: written approval, partnership, or OEM | Determines what may be shipped commercially | Yes | Open |
| OD-015 | Whether `.pka` is in the first release or authored manually with the Activity Wizard | IPC cannot fully create activities | Yes, before `.pka` scope is committed | Open |
| OD-016 | Who owns and licenses the Packet Tracer test environment | Required for acceptance testing | No, but before L4 tests | Open |
| OD-017 | Whether the product ships as an in-app extension or a hosted service | Affects deployment, security, and licensing | Yes | Open |
| OD-018 | Whether any third-party reverse-engineered tooling may be used | Legal and maintainability risk | Yes, if ever proposed | Open; recommendation is no |

Until a decision is recorded, the corresponding manifest field stays `null` and the implementation must block or use an explicitly configured value from the product owner.
