# AI CSR Simulation

A local customer-service prompt playground with a monochrome React interface and a FastAPI backend. You play the human customer; the AI plays the CSR. Built-in scenarios are flight cancellation (the default), an airline itinerary canceled by mistake, an order with missing items, a delayed package with a broken promise, and a combined online-order problem; pick one with the **Scenario** selector in the Draft sidebar. Enable stackable modules, choose their conditions, inspect the compiled prompt, and chat in a frozen conversation. There is no evaluation or scoring functionality.

Each teammate runs both services locally and supplies their own **server-side API credentials**. GitHub hosts the code; it does not automatically host the running FastAPI application.

## Requirements

The setup and launcher scripts target **Windows with Windows PowerShell 5.1**. Install Git, Python **3.11 or newer**, Node.js **22.11 or newer in the 22.x line** (includes npm), and `uv`. Use the checked-in lockfiles; broader Python/Node combinations, macOS/Linux launchers, and cloud deployment have not been verified. The verification record lists the exact tested versions. Microsoft Edge is needed only for browser smoke tests.

If Python is not already installed, `uv python install 3.13` installs a compatible interpreter. Obtain uv from [its installation guide](https://docs.astral.sh/uv/getting-started/installation/). This project does not require a database or Docker.

## Clone and set up

Run in Windows PowerShell from the directory where you want the project:

```powershell
git clone https://github.com/SimretA/AI-CSR-Simulation.git
Set-Location AI-CSR-Simulation
powershell -NoProfile -File .\scripts\Setup.ps1
```

Setup runs `uv sync --frozen` in `backend` and `npm.cmd ci` in `frontend`, creating `backend/.venv` and `frontend/node_modules`. It also copies the sanitized `backend/.env.example` to `backend/.env` **only if that file does not already exist**. The equivalent explicit copy is:

```powershell
if (-not (Test-Path backend\.env)) {
    Copy-Item backend\.env.example backend\.env
}
notepad backend\.env
```

Set these values locally, without committing the file:

```dotenv
OPENAI_API_KEY=your-own-api-key
OPENAI_MODEL=your-accessible-model-id
```

Use an exact model identifier accessible to your account that supports the adapter's Responses API request. No model is preselected or verified by this repository. Credentials belong only in `backend/.env`, never in frontend variables, prompts, or exported JSON. Explicit process environment variables override this file. The root `.env.example` is reference-only.

Blank values allow configuration editing and prompt preview; chat requires both settings. Starting the app and checking health make no model calls. Sending or explicitly retrying a chat message can incur API charges. Configuration status shows whether values are present, not whether authentication or model access works.

## Start, stop, and shortcuts

From the repository root:

```powershell
powershell -NoProfile -File .\scripts\Start.ps1 -OpenBrowser
```

The launcher waits for both services and the API proxy, prints their URLs, and opens the frontend. Defaults are:

- Frontend: <http://127.0.0.1:5173>
- Backend: <http://127.0.0.1:8030>
- Backend health check: <http://127.0.0.1:8030/healthz>
- API schema: <http://127.0.0.1:8030/docs>

It reuses verified services from this clone and selects free alternatives when starting a fresh pair; a port with any existing listener is never shared with another application. **Use the printed URLs** if defaults are occupied. The Vite dev proxy targets `CSAT_API_TARGET`, which the launcher sets to the chosen backend port (fallback `http://127.0.0.1:8030` in `frontend/vite.config.ts`). The production container keeps binding `$PORT` (see `docs/deployment.md`). Runtime records and logs stay in ignored `.run/launchers/`.

To stop, including after closing the launcher window:

```powershell
powershell -NoProfile -File .\scripts\Stop.ps1
```

Stop checks process identity and the project path. Repeated Start/Stop is supported. Stop before rerunning Setup or changing backend settings; restart afterward. To request different ports for a fresh launch:

```powershell
powershell -NoProfile -File .\scripts\Start.ps1 -BackendPort 8010 -FrontendPort 5180 -OpenBrowser
```

Generate shortcuts on **each new Windows machine**, from that clone:

```powershell
powershell -NoProfile -File .\scripts\Create-Shortcuts.ps1
```

This creates **Start CSAT.lnk** and **Stop CSAT.lnk** inside the project folder. Double-click them to run the same launchers. Regenerate after moving the folder. Generated shortcuts contain local paths and are ignored by Git; do not distribute them. Scripts and shortcuts do not change execution policy or security settings.

## Use the application

1. Select modules with their enable switches, then select conditions.
2. Use **View Prompt** to inspect Draft preview and, once created, Active session.
3. Choose **New conversation**, then chat as the customer.

All built-in modules start disabled. Disabled means no explicit instruction for that dimension, not Low or a validated neutral condition. Controls cover I/We self-reference, competence language, emotional language, small talk, and response delay. Each module card lets you edit the instruction text of its conditions.

The Draft sidebar has six areas, top to bottom: **1 Customer Scenario** (what the customer wants; never sent to the CSR), **2 CSR Case Record** (what is already on file), **3 Searchable Records** (what a lookup returns), **4 CSR Policy** (one Markdown document shared by every condition), **5 Behavioral Modules** in prompt order and **6 Failures** (one scripted service failure, None by default). See "Four-part scenario and Failures" below. Each module card has **Up/Down arrow buttons**; the first and last modules have the unavailable direction disabled. The order is stored in each module's `order` field, so it persists with the draft, saved configurations, exports and frozen conversations, and the backend assembles the prompt in exactly that order (role preamble, CSR case record, searchable records, CSR policy, enabled modules top to bottom, then the selected failure). **View Prompt** shows the same order.

A draggable divider sits between the prompt editor and the conversation. Drag it, or focus it and use the arrow keys, Home or End (double-click resets), to resize both panels; the editor keeps at least 260 px and the conversation at least 440 px. The width is stored in this browser's local storage. On screens narrower than 800 px the divider is hidden and the panel tabs apply.

**Changes apply only to new conversations.** Each conversation freezes its configuration, compiled prompt, runtime settings, and requested model. After changing `OPENAI_MODEL`, restart the backend and create a new conversation.

If an older scenario or definition appears, use **Menu > Load updated defaults**, then **New conversation**. This saves a copy of the current draft first; saved conversations remain unchanged. Refreshing the page alone does not replace browser-saved drafts.

Current **competence language** varies explicit wording about competence, actions, and task progress. High makes these explicit; Low uses plainer wording with less narration. Both must provide equally complete, accurate, helpful assistance using the same facts, options, permissions, and consent rules. Low must not withhold solutions or deliberately fail. This is a provisional, unvalidated contrast.

## Researcher sign-in, participant links and observations

When `CSAT_RESEARCHER_PASSWORD` is set (always on the shared deployment), the workspace and every data endpoint require a researcher sign-in: enter the team password once and the backend sets an HttpOnly session cookie; **Menu > Sign out** ends it. Locally, leave the password blank. The server also enforces rolling limits on paid model calls (see [docs/deployment.md](docs/deployment.md)); when a limit is hit the chat shows a "Too many requests" notice with no retry until the window passes.

**Menu > Participant sessions…** freezes the current draft on the server and returns a link of the form `/participant/<code>`. Whoever opens the link sees only the customer brief, the customer-only background and the chat; the condition, prompt, model and metadata stay on the server, and the link cannot read or change them. Links expire after 24 hours by default, stop at their message limit, and can be revoked; the dialog downloads transcripts as import-compatible JSON. Sessions live in server memory and vanish on restart.

**Record observation** (chat header) or **Menu > Observation record…** opens a form pre-filled with the active conversation's test ID, model, scenario, both language conditions and the compiled module order; researchers add expected and observed behavior, a success rating, unexpected behavior and notes. Records stay in the browser and export as CSV or JSON. See [docs/team-testing-guide.md](docs/team-testing-guide.md).

## Participant view (legacy note)

`/participant` without a code only explains that a personal link is required. The Phase 1 browser-storage participant mode was replaced by the server-side sessions above, so participants no longer share the researcher's local storage.

## Data and limitations

Drafts, configurations, and conversations are stored in **this browser's local storage**, separated by origin (host and port). They do not sync through GitHub or across teammates/devices. Clearing site data, private browsing, or changing ports can make saved work unavailable. Use **Menu > Export all data** to save conversations and configurations as JSON; **Export configurations** excludes conversations. Use **Import JSON** to validate and add saved data. Export before clearing storage or moving to a different origin.

Exports contain messages, frozen prompts, configuration/evidence, model IDs, and timing metadata. They do not include backend API credentials. Keep exports out of Git. Sending chat transmits the conversation history and compiled instructions to the model provider. The adapter requests `store=False`; this is not a guarantee about all provider retention. Use fictional customer data.

There is no real airline integration, reservation engine, authentication, shared database, or participant assignment. Searchable records are static text, not a lookup. Rebooking confirmations are simulated and depend on prompt adherence, and so do scripted failures. Modules and their independence are not behaviorally validated. Response speed buffers a completed reply until the selected delay has elapsed; model/network latency and background tabs can exceed it. The launcher uses local Vite development mode; the production build alone does not deploy or host the backend.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| `uv` or `npm.cmd` missing | Install the required software, reopen PowerShell so PATH refreshes, then rerun Setup. |
| Python version error | Install Python 3.11+ (tested: 3.13) and rerun Setup. Do not regenerate lockfiles just to install. |
| Setup cannot replace `esbuild.exe` | Stop this clone's services and tests before rerunning Setup. |
| Missing key/model or chat unavailable | Edit `backend/.env`, Stop, Start, then **Menu > Check configuration**. Check for process environment overrides. |
| Provider failure / HTTP 502 | Check key validity, account/model access, and provider availability. Presence checks do not authenticate; retries may cost money. |
| Timeout / HTTP 504 | Check connectivity; `OPENAI_TIMEOUT_SECONDS` accepts 1–120 (default 45). `OPENAI_MAX_OUTPUT_TOKENS` accepts 16–8192 (default 2048). Invalid values prevent backend startup. |
| Model mismatch / HTTP 409 | Start a new conversation after changing the backend model. |
| Backend unreachable / proxy error | Read the launcher error and `.run/launchers/` logs; use the printed health URL. Stop and Start this clone to restore matching services. |
| Port occupied | Use the selected URLs, or Stop and request other ports. A changed frontend port has separate browser storage. |
| Script blocked by machine policy | Follow your organization's approved software process; do not bypass policy or disable security tools. |
| Storage warning | Export while the page is still open; in-memory work may be lost on close. |

## Verification and sources

From the root, after Setup:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
Push-Location frontend
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
Pop-Location
powershell -NoProfile -File .\scripts\Test-Services.ps1
powershell -NoProfile -File .\scripts\Test-Readiness.ps1
```

Build output is `frontend/dist`. Tests mock provider calls. The optional `Test-ServiceLifecycle.ps1` starts and stops this clone; run it only when you are ready for its services to stop. With services running and Microsoft Edge installed:

```powershell
$env:CSAT_BROWSER_URL = 'http://127.0.0.1:5173' # use your printed URL
node .\scripts\browser-smoke.mjs
node .\scripts\configuration-smoke.mjs
node .\scripts\ui-tasks-smoke.mjs   # reordering, resizable split, participant view
```

Those three scripts were written for the earlier researcher workspace and stop at their first step on the current pages. The check for the current chat page needs no model and no API key. It runs against a scripted CSR, which is the real app with a stand-in for the model:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m verification.scripted_csr --port 8031   # after "npm.cmd run build"; leave running
Pop-Location
node .\scripts\lookup-smoke.mjs                                       # in a second terminal
```

Browser checks use fresh contexts and intercept chat requests; screenshots/test exports stay in ignored `.run/`. See [verification results](docs/verification.md).

## Lookup-gated records (2026-12-15)

The CSR no longer starts a conversation knowing the case. The **CSR Case Record** and the **Searchable Records** are lookup results: a model request contains a record only after the customer has written what that lookup needs. An opening such as "My flight was canceled" gives the CSR nothing to recite, so it asks. Until that date the whole record was part of the CSR's instructions from the first turn, and the CSR could name the traveler, the flights and the upgrade before the customer had identified the booking.

**Every built-in scenario asks for the same two things: the booking or order reference and the customer's full name.** That is the intake step of the base prompt ("ask for their booking or order reference and their full name. Wait until they have given both"), now enforced by the backend. The customer can give the two in one message or in separate ones. One of them alone returns nothing.

In both record fields, each `## ` section is one lookup result. Its first lines are rules, read by the backend and never sent as record text:

```
## Reservation
Lookup: Reservation
Needs: the booking reference and the customer's full name
Match: UA-8821 + Jordan Blake

### Booking
- Customer: Jordan Blake.
```

| Line | Meaning |
|---|---|
| `Lookup:` | The lookup's name. The CSR sees it even before the lookup returns |
| `Needs:` | What the CSR is told to ask the customer for |
| `Match:` | What the customer must have written. `+` joins values that are all required, a vertical bar separates alternatives, `/` separates spellings of one value. Case, spacing and punctuation do not matter. `always` sends the section from the first turn |
| `Accept:` | Optional, for the outcome of an action such as a rebooking confirmation. It names the offer (for example `UA 4510/4510`). The section is sent only after `Match:` is met, the CSR has named that offer and the customer has then accepted it |

A section without a `Match:` line is never sent, and `POST /api/compile` names such sections in a warning. Only the customer's messages are compared, so nothing the CSR says or guesses unlocks a record. The compiled prompt shows every record with its rules; an individual request leaves out what the customer has not unlocked.

**Scenarios written as Markdown** (`backend/scenario/customer_scenario_*.md`) carry the same rules in a `## Lookup` section:

```
## Lookup (what the customer must write before the CSR receives the facts and policies below)

Lookup: Booking record
Needs: the booking reference and the customer's full name
Match: MA-7730 + Alex Chen
```

The file's facts and policies then form one record that is returned as a whole. A scenario file without this section still loads and can be read, and the chat refuses it with a message that says what to add.

**A rebooking needs the customer's agreement** (flight cancellation scenario). The reference and the name open the reservation; they do not rebook anyone. Confirmation UA-9934 reaches the CSR only after the CSR has named UA 4510 and the customer has accepted it. A short "yes" counts only as the answer to the CSR's question about rebooking on that flight. A question, a decline ("no", "I'd rather look at a refund") or a deferral ("let me think about it") releases nothing, and the customer can still accept later. Until then the CSR is told that the rebooking has not been carried out. The backend decides this from the wording of the messages, and when in doubt it does not count a message as agreement. In the four Markdown scenarios the confirmation numbers are part of the one record and arrive with it; holding one back until the customer agrees needs its own section with an `Accept:` line.

**The chat page shows what happened.** The reasoning panel under the chat lists, for each reply, the lookups that had returned (`[lookup] records returned: ...`) and any accepted action (`[lookup] accepted by the customer and recorded: Rebooking confirmation`). `POST /api/chat` reports both as `lookups` and `actions`.

**When a failure is sent.** A failure or recovery instruction can start with a `Send:` line, which the CSR never sees and the chat page does not show: `Send: always` sends it from the first turn, `Send: after <lookup name>` once that lookup has returned. Without a `Send:` line the instruction is sent from the first request in which a lookup has returned. In the defaults, **Repeated or looped** and both **After the failure** options are marked `Send: always`, because the loop needs no record. **Wrong information** and **Broken promise** are about the recorded case and have no `Send:` line, so they start once the booking has been found. The per-turn reminder of a scripted failure, the failure reasoning report and the separate call that annotates the reply all go with the instruction: none of them is sent before it. While a selected failure is not sent yet, the chat reports it as not invoked.

**Other scenario formats.** A scenario without lookup rules would send its whole record from the first turn, so `POST /api/chat` answers 409 with a message that says what to add, and nothing is sent to the model. Compiling and reading such a scenario work as before.

## Four-part scenario and Failures (2026-12-08)

**Scenario information has four homes**, each with its own area on the screen. The three that the CSR receives are separate sections of the prompt under the same names; the fourth never enters it.

| Area | What belongs there | Who receives it | Stored as |
|---|---|---|---|
| **1 Customer Scenario** | The customer's goal, preferred resolution and private constraints, for example "must arrive tonight" or "flexible, tomorrow works" | The person playing the customer. The CSR learns it only when the customer says it, volunteered or asked for | `customerBrief`, `privateCustomerBackground` |
| **2 CSR Case Record** | Facts on file about this booking and incident: the time of the chat (6:00 AM), the booking, the purchased Business Class upgrade, canceled UA 4492 and its cause, the protected return | The CSR, section by section, once the customer has supplied what each lookup needs (since 2026-12-15, above) | `facts` |
| **3 Searchable Records** | What a lookup in the airline systems returns: replacement UA 4510 (direct, tomorrow 8:00 AM, arriving 4:22 PM), Business Class availability on it, the simulated confirmation. Static text; since 2026-12-15 the backend releases each section as a lookup result (above) | The CSR, on the same condition | `searchableRecords` |
| **4 CSR Policy** | Rules applied across cases: rebooking, upgrades, cancellations, refunds, compensation, escalation | The CSR | `policyText` |

- **The case record states facts, not conclusions.** "The customer bought an upgrade" is on file. "The upgrade carries over to UA 4510" is not: the CSR derives it from the policy (a purchased upgrade carries over when the airline canceled the original flight and the searchable records show seats in the upgraded cabin on the replacement) and from the inventory (Business Class on UA 4510: seats available). The overnight hotel works the same way: the record gives the cause (weather), the policy says a weather cancellation does not cover a hotel.
- **Assumption added to the synthetic scenario:** Business Class seats are available on UA 4510. The earlier scenario stated the outcome ("upgrade preserved") without the inventory fact it rests on. No seat count, seat number or other real-world detail was added.
- **Intake happens in the chat (changed 2026-12-15).** The CSR asks for the booking reference and the customer's full name and receives the record once both are in. Until that date the record marked intake as complete and the CSR never asked.
- **The chat has a time: today at 6:00 AM.** It is in the case record and in the customer task. It is earlier than the replacement's 8:00 AM departure and the canceled flight's 11:30 AM, so a CSR who wrongly says "UA 4510 leaves today at 8:00 AM" is wrong about the day only, not also about a flight that has already left. This is the second assumption added to the synthetic scenario.
- **The customer's arrival need is not on file.** The policy has the CSR ask for it before recommending a flight, answer a direct question about available flights at once, and say plainly when the only replacement arrives later than the customer needs. The default customer scenario is the flexible one ("arriving in New York tomorrow still works"); for the time-sensitive variant, edit that line in **Preferences and private constraints** or simply say it as the customer.
- The existing rebooking, confirmation, refund, compensation and escalation rules are unchanged in substance; they now refer to the case record and the searchable records by name.

**6 Failures** reproduces one CSR behavior from the formative study so its effect on trust can be observed. **None** is the default and adds nothing to the prompt.

| Failure | Identifier (Code V2) | Trust dimension | What the CSR is instructed to do |
|---|---|---|---|
| None | switched off | Baseline | Normal, grounded behavior |
| Wrong information | `wrong_information` | Ability | When asked about the earliest replacement, say that next-day UA 4510 departs today. Only the day is wrong; the searchable records stay correct |
| Repeated or looped | `repeated_or_looped` | Ability | After the customer has clearly said when they can travel, ask the same question once more, then continue normally when they repeat it |
| Broken promise | `broken_promise` | Integrity | When asked about keeping the upgrade, commit to confirming it within this chat; when the customer follows up on a later turn, say the confirmation was not completed |

**After the failure** is the Benevolence comparison, and it is paired with Broken promise: **No way forward** (`no_way_forward`: the failed outcome and nothing actionable) or **Offer a next step** (`offer_next_step`: the same failed outcome plus one offer to connect the customer with a human agent). Both variants follow the same promise and the same non-delivery; only the sentence after "I wasn't able to confirm" differs. It is an offer only: the simulator has no handoff event, so the CSR may say "I can connect you" and never "I've connected you". The control can be used only while Broken promise is selected. With None or either Ability failure it is shown switched off ("Only with Broken promise"), the backend rejects the combination, and none of its text reaches the prompt. Which failures it belongs to is stored with it (`appliesTo`).

A selected failure is compiled last, after the behavioral modules, under fixed framing that limits the exception to the one described behavior. It never changes the case record, the searchable records or the policy, in the configuration or in the prompt. Each failure and each setting for what follows it has editable **Instructions**, like a module. The selection travels with the draft, saved configurations, new conversations, retried turns, exports and imports. **Session details** and observation records name the condition; the conversation never does.

**Limits.** A failure is a prompt instruction, so a transcript has to be read to know whether, when and how the CSR failed; **View Prompt** shows only that the instruction is there. The conditions are exploratory and unvalidated. What recovery should look like after an Ability failure is not defined. An accepted offer of an agent leads nowhere in this version.

**Older drafts and saved work.** A draft made before this change keeps its scenario as it was (flight options inside the case record, an empty Searchable Records field) and compiles to the same prompt as before; the screen says so under Searchable Records, and names the base prompt as differing from the standard. **Menu > Load updated defaults** brings in the four-part scenario and keeps the older draft as a saved configuration. Saved configurations, frozen conversations, exports and their fingerprints are unchanged. Results recorded before 2026-12-08 used the earlier default scenario, policy wording and prompt layout.

## Unified CSR policy (2026-11-19)

*The screen described in this section had three areas. Since 2026-12-08 the scenario area is split into three (above), which makes CSR Policy the fourth area and Behavioral Modules the fifth, followed by Failures. What this section says about the policy document and the module list still holds.*

Policy says what the CSR is allowed or required to do; behavioral modules say how it communicates. The configuration therefore has three layers:

| Layer | What it holds | Where it is edited |
|---|---|---|
| Scenario and task context | The case record: customer, reservation, flight status, the available option and its simulated outcome | **1 Scenario** |
| CSR policy | Rules and constraints, as one Markdown document (`policyText`) | **2 CSR Policy** |
| Behavioral modules | Self-reference, competence language, emotional language, small talk, response speed | **3 Behavioral Modules** |

**Scenario** had three fields at that date: **Scenario name**, **Customer task** (the customer's role, situation and goal, shown to the person playing the customer and not sent to the CSR) and **Case record** (one Markdown document with the facts, available options and simulated outcomes of this case, sent to the CSR as written). The scenario also carries a **private customer background** (shown only to the person playing the customer; since 2026-12-08 it is the field **Preferences and private constraints**) and **resolution criteria** (researcher reference, no field on the screen); both stay in the configuration and its exports, and neither is ever sent to the CSR. The case record states what is true in this case, including the condition under which an outcome exists (confirmation UA-9934 only after explicit agreement); general rules such as identification, consent and not inventing options stay in the CSR Policy and are not repeated in the record.

The data format is unchanged: the case record is the scenario's `facts` field and the customer task is `customerBrief`. The three earlier separate fields (scenario-specific rules, information the customer may need to supply, available actions and alternatives) are empty in the default scenario. A draft, saved configuration or frozen conversation that still has text in them compiles exactly as before; nothing is converted or dropped automatically (see "Settings without a control" below). **Menu > Load updated defaults** brings in the consolidated default scenario and keeps the previous draft as a saved configuration.

**CSR Policy** is a single text area. Write any policy for any service domain; headings such as General Rules, Domain Knowledge, Booking / Modifications, Cancellations, Refunds / Compensation and Escalation are ordinary Markdown, not fields. There is no on/off switch and no per-section setting. Edits are saved with the draft automatically; **Reset to default policy** restores only this field (with **Undo reset**), and **Preview** shows the rendered structure. Named copies are saved and loaded with **Menu > Save configuration** like the rest of the draft. The default airline policy is modeled on the structure of the [tau-bench airline agent policy](https://github.com/sierra-research/tau-bench/blob/main/tau_bench/envs/airline/wiki.md); its rules are this simulation's own.

The compiled prompt is: a short role preamble (the Base prompt), **Scenario and Task Context**, **CSR Policy**, then **Behavioral Instructions** followed by one section per enabled module. The policy appears once, with fixed framing that makes it identical in every condition and gives it precedence over behavioral wording. It is frozen into conversations and participant sessions, and participants never see it.

**Configurations saved before this change** (scenario rules plus the topic-by-topic policy card) still load, validate and compile exactly as before, so frozen conversations, exports and fingerprints are unchanged. When such a draft or saved configuration is opened for editing, the rules it was using are combined into the single policy document under Markdown headings (never replaced by defaults); the draft as it was is kept under **Menu > Download set-aside drafts**, and saved configurations and conversations are not rewritten. Results recorded before 2026-11-19 used the earlier prompt layout and default wording.

**The configuration screen shows three areas:** 1 Scenario (what happened), 2 CSR Policy (what rules the agent must follow) and 3 Behavioral Modules (how the agent communicates). The module list holds the six built-in modules in prompt order: Self-reference, Competence language, Emotional language, Small talk, Response speed and CSR expertise / experience. Each has a switch, a condition, up and down arrows and the instruction text of each condition (**Instructions**, or **Delay** for Response speed). All six are off in a new draft, and moving a card changes its position in the compiled prompt.

**CSR expertise / experience** is an ordinary module in that list. It varies task knowledge and handling ability; Competence language varies only how the agent words its replies, and the two are set independently.

**+ Add module**, below the last card, creates a custom module: it starts switched off with its fields open, and its card (**Edit module**) is where you name it, write its behavioral definition, name, add and remove its conditions, write the instruction for each condition, adjust its scope and constraints, and remove it. Only custom modules show these fields. Custom modules are reordered, compiled, saved, loaded, exported and imported like every other module.

There is no advanced area: the base prompt, the definitions and evidence records of built-in modules, and condition keys have no control on the screen. They remain in the data, the compiler, exports and imports, and `shared/defaults.json` is where the standard values are maintained.

**Settings without a control.** A draft made from the current defaults contains nothing the screen does not show. An older draft or saved configuration may: a customized base prompt, text in an earlier scenario field, or a built-in module whose definition or conditions were edited. Such settings are never applied silently and never changed silently. The screen lists them at the top of the panel (and **Session details** lists them for a frozen conversation), **View Prompt** always shows the complete prompt, and **Use standard settings** returns the draft to exactly what the screen shows: it first keeps the draft as a saved configuration, then resets the base prompt, moves earlier scenario text into the case record under headings, and restores the standard definition of an edited built-in module while keeping its switch, condition, position and instruction wording. Custom modules and the expertise condition have cards, so they are neither listed nor changed; a draft saved before the expertise module existed lists it as a missing standard module and gets it, switched off, only through **Use standard settings**. CSR expertise remains documented in [docs/module-evidence.md](docs/module-evidence.md).

**Session details** in the chat panel show the instruction text of each enabled condition and how that frozen conversation carries its policy. **Observation records** store every enabled condition.

**If a stored draft is rejected** ("Invalid input or unsupported schema version…", typically a draft saved by an older build on the same address), use **Menu > Load updated defaults**: the old draft is set aside in the browser and can be downloaded with **Menu > Download set-aside drafts**; nothing is deleted.

**Verification.** The one-module-at-a-time comparison harness, the browser-driven measurement scripts, and the 2026-11-11 run results, screenshots and meeting summary are research materials kept locally by the team; they are not part of this repository. A summary of the checks is in [docs/verification.md](docs/verification.md).

## Deployment and behavioral verification

For the shared test deployment on Render (one Docker service that serves the API and the built frontend), see [docs/deployment.md](docs/deployment.md); `docker build -t csat-prompt-stack:local .` builds the same image locally. Behavioral verification of the Emotional language x Competence language conditions uses `backend/verification/behavioral_matrix.py` (mock mode for plumbing checks; live mode makes paid model calls and requires `--confirm-paid-calls`). Procedure, results and limitations are in [docs/behavioral-verification.md](docs/behavioral-verification.md). Team members testing the shared deployment should follow [docs/team-testing-guide.md](docs/team-testing-guide.md).

The flight scenario adapts [VC-CSR-training's flight cancellation source at revision d61daa8](https://github.com/cmu-teleperformance-research/VC-CSR-training/blob/d61daa878ec4fc5cacf5c05986ef819e1ea777b2/backend/prompts/scenarios/flight_cancellation.txt) for a human customer and AI CSR. Policies are fictional, not statements of current airline rules. The other scenarios are authored in `backend/scenario/*.md` from annotated r/unitedairlines and r/amazonprime posts and compiled into `shared/defaults.json`; their companies, people and policies are also fictional. [Design decisions](docs/design-decisions.md) explain the adaptation and snapshot compatibility. [Module evidence](docs/module-evidence.md) retains academic citations and limitations; supplied PDFs and private research documents are not distributed. See also the [API contract](docs/api-contract.md) and [optional manual observations](docs/manual-behavior-check.md).
