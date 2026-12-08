# AI CSR Simulation

A local customer-service prompt playground with a monochrome React interface and a FastAPI backend. You play the human customer; the AI plays the CSR. **Flight cancellation is the only built-in scenario.** Enable stackable modules, choose their conditions, inspect the compiled prompt, and chat in a frozen conversation. There is no evaluation or scoring functionality.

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

The Draft sidebar has three areas, top to bottom: **1 Scenario** (the facts of the case), **2 CSR Policy** (one Markdown document shared by every condition) and **3 Behavioral Modules** in prompt order. Each module card has **Up/Down arrow buttons**; the first and last modules have the unavailable direction disabled. The order is stored in each module's `order` field, so it persists with the draft, saved configurations, exports and frozen conversations, and the backend assembles the prompt in exactly that order (role preamble, scenario and task context, CSR policy, then enabled modules top to bottom). **View Prompt** shows the same order.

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

There is no real airline integration, reservation engine, authentication, shared database, or participant assignment. Rebooking confirmations are simulated and depend on prompt adherence. Modules and their independence are not behaviorally validated. Response speed buffers a completed reply until the selected delay has elapsed; model/network latency and background tabs can exceed it. The launcher uses local Vite development mode; the production build alone does not deploy or host the backend.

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

Browser checks use fresh contexts and intercept chat requests; screenshots/test exports stay in ignored `.run/`. See [verification results](docs/verification.md).

## Unified CSR policy (2026-11-19)

Policy says what the CSR is allowed or required to do; behavioral modules say how it communicates. The configuration therefore has three layers:

| Layer | What it holds | Where it is edited |
|---|---|---|
| Scenario and task context | The case record: customer, reservation, flight status, the available option and its simulated outcome | **1 Scenario** |
| CSR policy | Rules and constraints, as one Markdown document (`policyText`) | **2 CSR Policy** |
| Behavioral modules | Self-reference, competence language, emotional language, small talk, response speed | **3 Behavioral Modules** |

**Scenario** has three fields: **Scenario name**, **Customer task** (the customer's role, situation and goal, shown to the person playing the customer and not sent to the CSR) and **Case record** (one Markdown document with the facts, available options and simulated outcomes of this case, sent to the CSR as written). The scenario also carries a **private customer background** (shown only to the person playing the customer) and **resolution criteria** (researcher reference); both stay in the configuration and its exports, neither has a field on the screen, and neither is ever sent to the CSR. The case record states what is true in this case, including the condition under which an outcome exists (confirmation UA-9934 only after explicit agreement); general rules such as identification, consent and not inventing options stay in the CSR Policy and are not repeated in the record.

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

The flight scenario adapts [VC-CSR-training's flight cancellation source at revision d61daa8](https://github.com/cmu-teleperformance-research/VC-CSR-training/blob/d61daa878ec4fc5cacf5c05986ef819e1ea777b2/backend/prompts/scenarios/flight_cancellation.txt) for a human customer and AI CSR. Policies are fictional, not statements of current airline rules. [Design decisions](docs/design-decisions.md) explain the adaptation and snapshot compatibility. [Module evidence](docs/module-evidence.md) retains academic citations and limitations; supplied PDFs and private research documents are not distributed. See also the [API contract](docs/api-contract.md) and [optional manual observations](docs/manual-behavior-check.md).
