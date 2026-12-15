# File-generation feasibility: `.pkt` and `.pka`

- Date: 2026-12-15
- Question: can this product legally and maintainably generate Cisco Packet Tracer `.pkt` and `.pka` files?
- Evidence rule: documented facts are separated from project testing. No file was generated.

## 1. Executive finding

A **programmatic generation path exists only through Packet Tracer itself**, using Cisco's documented Extensions API (IPC). There is no evidence of a public, standalone Cisco SDK for writing `.pkt`/`.pka` files.

- `.pkt`: technically plausible through the official IPC API (`NetworkFile` + `AppWindow.fileSaveAs`). Not demonstrated.
- `.pka`: partially plausible. The API exposes `ActivityFile` (initial/answer/user networks, scripts, locking tree), but the reference explicitly states that IPC-controlled activity creation through the Activity Wizard is **not supported**.
- Legal status: **blocked pending Cisco authorization and legal review.** The Packet Tracer SEULA restricts use outside the Networking Academy context, and the IPC help describes ExApps in the Academy Program.
- Third-party offline codecs exist but are built by reverse engineering. They are not recommended for a commercial product.

**No `.pkt` or `.pka` was generated in this phase.** The verdict is feasibility, not capability.

## 2. What was examined

| Source | What it establishes |
|---|---|
| `SRC-PT-IPC-HELP-001` | Official IPC/ExApp extension mechanism, PTMP, Java Framework, TCP port 39000 |
| `SRC-PT-IPC-API-001` | Extensions API 8.1.0 class and method reference |
| `SRC-PT-SCRIPT-001` | Script Modules use an embedded ECMAScript engine and `.pki` declarations |
| `SRC-PT-HELP-901` | 9.0.1 Activity Wizard, device inventory, CLI trees |
| `SRC-PT-FAQ-001` | File formats, backward/forward compatibility, Activity Wizard exports |
| `SRC-PT-PTFORGE-001` | Third-party MIT automation using the official IPC API |
| `SRC-PT-PYEX-001` | Unofficial Python ExApp examples |
| `SRC-PT-PKTFORMAT-001` | Third-party reverse-engineered offline codec |

## 3. The seven questions

### 3.1 Does Cisco provide an officially supported generation or export interface?

**Yes, inside Packet Tracer.** The Extensions API documents `AppWindow` methods including `fileNew`, `fileOpen`, `fileSave`, `fileSaveAs`, `fileSaveAsNoPrompt`, `fileSaveAsPkz`, `fileSaveToBytes`, `fileOpenFromBytes`, `fileOpenFromURL`, and `fileActivityWizard`.

It is an extension interface of the Packet Tracer application, not a standalone export product. Status: `documented`; not tested.

### 3.2 Is there an officially supported SDK or API?

**There is an official Extensions API**, documented from Packet Tracer's IPC help, plus:

- a **Java Framework** API over the Packet Tracer Messaging Protocol (PTMP);
- **Script Modules** running ECMAScript/JavaScript inside Packet Tracer;
- **ExApps** registered through an encrypted `.pta` metadata file.

No standalone Cisco `.pkt`/`.pka` writer SDK was found. The API reference header identifies itself as version 8.1.0. Status: `documented`.

### 3.3 What file-format restrictions apply?

- `.pkt` is a network file (`NetworkFile`); `.pka` is an activity file (`ActivityFile`) extending it.
- A `.pka` contains multiple networks: initial, answer, user, and variable networks, plus activity instructions, locking tree, scripts, and assessment configuration.
- `.pkz` packages an activity with companion files.
- Packet Tracer does not support forward compatibility of save files; backward compatibility is limited and not guaranteed.
- The byte-level format is proprietary and not publicly specified in the sources examined. This project does not reverse-engineer it.
- A file must be opened and acceptance-tested in the target release; producing bytes is not proof of validity.

### 3.4 Does generation require Packet Tracer itself?

**For the official path: yes.** The API is hosted by the Packet Tracer process. A generator would drive a licensed Packet Tracer instance via an ExApp/Script Module, or embed Packet Tracer in an authorized deployment.

Offline generation would require the proprietary format and therefore reverse engineering. That path is excluded.

### 3.5 Do `.pkt` and `.pka` have different technical requirements?

**Yes.**

| Aspect | `.pkt` | `.pka` |
|---|---|---|
| Object | Network topology and configurations | Activity layer on top of a network |
| Networks | One | Initial, answer, user, and variable networks |
| Instructions | Not applicable | Required activity instructions |
| Assessment | Not applicable | Locking tree, scoring model, scripts |
| Activity Wizard | Not applicable | Required for full authoring |
| IPC support | File open/save documented | `ActivityFile` manipulation documented; full Activity Wizard creation explicitly **not** supported via IPC |
| Entitlement | Free plan, subject to credits | Upgraded plan entitlement |

### 3.6 Do third-party tools exist, and what are their limitations?

| Tool | Approach | License/status | Limitation |
|---|---|---|---|
| PTForge | Script Module using official IPC | MIT, third party, not endorsed by Cisco | Early development, known bugs, some features only tested outside Packet Tracer |
| `packet-tracer-pkt-format` | Offline codec by reverse engineering | Third party; legal/reliability risk | Uses a proprietary format obtained by reverse engineering; self-reported verification; not acceptable for this product without legal clearance |
| `pktctl` | MCP server over PTMP | Third party | Search-result claims only; validation reported on macOS |
| `pt-python-examples` | Unofficial Python ExApp examples | Third party; author says basic and not thoroughly checked | Demonstrates PTMP connection, not a production generator |

The existence of a third-party tool is not evidence of official support or legal acceptability.

### 3.7 Is a legal, maintainable commercial implementation feasible?

**Technically: conditionally yes. Legally: not established.**

- The official IPC path is maintainable because it uses Cisco's documented extension surface rather than a reverse-engineered codec.
- It still depends on a Packet Tracer installation and the terms under which it may be run, including server-side or SaaS deployment.
- The SEULA restricts use to Networking Academy simulations or other purposes approved in writing by Cisco. `SRC-PT-LICENSE-001`.
- ExApps are described in the help as being created by Cisco and interested groups for the Academy Program. `SRC-PT-IPC-HELP-001`.
- Commercial authorization is a release gate (`commercial/release-gates.md`, `docs/open-decisions.md`).

This is engineering analysis, not legal advice.

## 4. Options assessed

| Option | Technical feasibility | Legal risk | Maintainability | Verdict |
|---|---|---|---|---|
| A. ExApp/Script Module inside the user's Packet Tracer using official IPC | Plausible for `.pkt`; partial for `.pka` | Medium-high until Cisco approval | Good (official API) | Preferred technical path, gated on legal |
| B. Server-hosted Packet Tracer worker pool | Plausible | High (remote/multiuser/server use) | High operational cost | Do not proceed without written Cisco approval |
| C. Offline writer using a reverse-engineered format | Demonstrated by third parties | Very high | Fragile (format changes) | Rejected |
| D. Generate configuration/topology text only, user imports into PT | Straightforward | Lower but still subject to PT terms | Easy | Fallback product scope, not a file generator |
| E. Cisco partnership/OEM | Depends on Cisco | Lowest once agreed | Best long-term | Recommended legal route |

## 5. Blockers

1. No written Cisco authorization for commercial generation.
2. No confirmed commercial terms for IPC/ExApp use.
3. No proof-of-concept ExApp has been built or executed.
4. Full `.pka` authoring is not exposed through IPC; the Activity Wizard remains a manual/limited surface.
5. No `.pkt`/`.pka` acceptance test was run in 8.x or 9.x.
6. Packet Tracer 8.x is not available in this environment for verification.

## 6. What must be demonstrated next

1. Obtain written Cisco authorization or a partnership agreement.
2. Build a minimal ExApp/Script Module that creates two devices, one link, and saves a `.pkt` through `fileSaveAs`.
3. Open the saved file in the exact target Packet Tracer release and record the result.
4. Repeat for an `ActivityFile` with an initial and answer network; record exactly what IPC can and cannot configure.
5. Only then claim any generation capability.

Until those steps are recorded, the compatibility status is `not_tested` and the product must not claim that it can generate a valid Packet Tracer file.
