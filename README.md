# AI CSR Simulation

A local customer-service prompt playground with a monochrome React interface and a FastAPI backend. You play the human customer; the AI plays the CSR. **Flight cancellation is the only built-in scenario.** Enable stackable modules, choose their conditions, inspect the compiled prompt, and chat in a frozen conversation. There is no evaluation or scoring functionality.

New workspaces use the shorter, selected-condition prompt construction (experiment A), chosen for simplicity and maintainability. The [screening results](docs/prompt-comparison-results.md) did not establish A's superiority and apply only to the tested self-reference/competence combinations. Shared scenario and consent rules are unchanged. Existing drafts and frozen conversations are preserved: use **Menu > Load updated defaults** to save your current draft and adopt these defaults, then start a **new conversation**. Changing settings does not update an existing conversation.

Run locally with your own **server-side API credentials**, or use a shared password-protected demo once its owner activates the prepared Render deployment. GitHub hosts the code; it does not automatically run the application. See [deployment setup and teammate access](docs/deployment.md).

## Requirements

The setup and launcher scripts target **Windows with Windows PowerShell 5.1**. Install Git, Python **3.11 or newer**, Node.js **22.11 or newer in the 22.x line** (includes npm), and `uv`. Use the checked-in lockfiles; broader Python/Node combinations, macOS/Linux launchers have not been verified. The Render container is prepared but has not been deployed or built with a running Docker daemon. The verification record lists the exact tested versions. Microsoft Edge is needed only for browser smoke tests.

If Python is not already installed, `uv python install 3.13` installs a compatible interpreter. Obtain uv from [its installation guide](https://docs.astral.sh/uv/getting-started/installation/). Local development needs neither a database nor Docker. The optional Render deployment uses Docker.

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
OPENAI_MODEL=gpt-5.6-terra
```

Use an exact model identifier accessible to your account that supports the adapter's Responses API request. The example and Render demo profile select `gpt-5.6-terra`; account access is not verified. Keep the experiment and intended demo settings aligned. Credentials belong only in `backend/.env`, never in frontend variables, prompts, or exported JSON. Explicit process environment variables override this file. The root `.env.example` is reference-only.

Blank values allow configuration editing and prompt preview; chat requires both settings. Starting the app and checking health make no model calls. Sending or explicitly retrying a chat message can incur API charges. Configuration status shows whether values are present, not whether authentication or model access works.

## Start, stop, and shortcuts

From the repository root:

```powershell
powershell -NoProfile -File .\scripts\Start.ps1 -OpenBrowser
```

The launcher waits for both services and the API proxy, prints their URLs, and opens the frontend. Defaults are:

- Frontend: <http://127.0.0.1:5173>
- Backend health: <http://127.0.0.1:8000/api/health>
- API schema: <http://127.0.0.1:8000/docs>

It reuses verified services from this clone, remembers ports, and selects free alternatives when starting a fresh pair. **Use the printed URLs** if defaults are occupied. Runtime records and logs stay in ignored `.run/launchers/`.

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

1. Select modules with their enable switches and choose conditions **before starting a new conversation**.
2. Use **View Prompt** to inspect Draft preview and, once created, Active session.
3. Choose **New conversation**, then chat as the customer.

All built-in modules start disabled. Disabled means no explicit instruction for that dimension, not Low or a validated neutral condition. Controls cover I/We self-reference, competence language, emotional language, small talk, and response delay. Edit exposes condition prompts (High/Low, I/We) or Fast/Slow runtime delays. Advanced retains custom keys/labels, add/remove and restore. Module ordering stays in saved data and the compiler; the editor has no reorder controls. Definition, scope, applicability, exclusions and source/evidence metadata remain in saved configurations and exports; their editing fields have been removed. Source documentation remains in [module evidence](docs/module-evidence.md).

**Changes apply to a new conversation.** Each conversation freezes its configuration, compiled prompt, runtime settings, and requested model. After changing `OPENAI_MODEL`, restart the backend and create a new conversation.

If an older scenario or definition appears, use **Menu > Load updated defaults**, then **New conversation**. This saves a copy of the current draft first; saved conversations remain unchanged. Refreshing the page alone does not replace browser-saved drafts.

Current **competence language** varies explicit wording about competence, actions, and task progress. High makes these explicit; Low uses plainer wording with less narration. Both must provide equally complete, accurate, helpful assistance using the same facts, options, permissions, and consent rules. Low must not withhold solutions or deliberately fail. This is a provisional, unvalidated contrast.

## Data and limitations

Drafts, configurations, and conversations are stored in **this browser's local storage**, separated by origin (host and port). They do not sync through GitHub or across teammates/devices. Clearing site data, private browsing, or changing ports can make saved work unavailable. Use **Menu > Export all data** to save conversations and configurations as JSON; **Export configurations** excludes conversations. Use **Import JSON** to validate and add saved data. Export before clearing storage or moving to a different origin.

Exports contain messages, frozen prompts, configuration/evidence, model IDs, and timing metadata. They do not include backend API credentials. Keep exports out of Git. Sending chat transmits the conversation history and compiled instructions to the model provider. The adapter requests `store=False`; this is not a guarantee about all provider retention. Use fictional customer data.

There is no real airline integration, reservation engine, shared database, or participant assignment. The optional shared demo has server-enforced authentication and usage limits. Rebooking confirmations are simulated and depend on prompt adherence. Modules and their independence are not behaviorally validated. Response speed buffers a completed reply until the selected delay has elapsed; model/network latency and background tabs can exceed it. The launcher uses local Vite development mode; the production build alone does not deploy or host the backend.

## Prompt behavior and updated defaults

Fresh defaults compile only selected condition text from enabled language modules, alongside shared base/scenario instructions. Legacy drafts retain the original compiler behavior, including definition, scope, applicability and exclusions. Hiding fields does not change that behavior. View Prompt shows exactly what is compiled; the [field audit](docs/design-decisions.md) documents every inclusion/exclusion.

Use **Menu > Load updated defaults** to adopt the new instructions. The app validates and durably saves a separate copy of your draft first; failed validation or storage blocks replacement. Existing conversations retain their prompt/fingerprint. Reopen a saved draft to recover edits. Do not clear browser storage to update defaults.

The opening is instructed to stay neutral until the customer explains the issue; specific reservation details require a matching name or reference. Private background is excluded. Consent must precede a clearly simulated confirmation. These are model instructions, not proof of live-model compliance or a reservation transaction engine.

## Shared Render demo (prepared, not published)

`Dockerfile` and `render.yaml` prepare one service serving built frontend and `/api` on the same HTTPS origin. [Activation instructions](docs/deployment.md) cover account/repository access, service creation, one worker/instance and teammate sign-in. After a separately authorized push, select this feature branch when creating the service; this work has not been pushed.

Set server-only `OPENAI_API_KEY`, `OPENAI_MODEL`, `CSAT_DEPLOYMENT=production`, `CSAT_DEMO_USERNAME`, and a random `CSAT_DEMO_PASSWORD` (24-256 characters). Render supplies `PORT`. Optional settings: `OPENAI_TIMEOUT_SECONDS`, `OPENAI_MAX_OUTPUT_TOKENS`, `CSAT_CHAT_PER_MINUTE`, `CSAT_CHAT_PER_DAY`, `CSAT_MAX_CONCURRENT`, `CSAT_MAX_PROMPT_CHARACTERS`, `CSAT_MAX_HISTORY_CHARACTERS`. Production defaults allow 6 chat attempts/minute, 100/rolling day and 2 concurrent calls, with 20,000-character prompt/history caps and an explicit 2,048-output-token cap matching the experiment. Production refuses to start without a strong demo password.

Teammates open the HTTPS URL and enter the owner-shared demo username/password in the browser sign-in prompt. They never receive the provider API key. Sessions/configurations remain local to each browser and origin; moving from localhost to the demo does not transfer them. Export/import explicitly to move work. Budgets are shared and reset on process restart; this minimal gate is not multi-user account management. Keep one instance/worker and configure provider-side spend controls before activation.

## Developer prompt comparison (no paid calls run)

From the root, run `backend/.venv/Scripts/python.exe scripts/prompt_comparison.py` for an offline summary; add `--output local-exports/prompt-comparison-terra-003` to write exact paired prompts and request records to a new ignored directory. The preparer has no live-call mode. [Experiment plan](docs/prompt-comparison.md): 48 screening calls on `gpt-5.6-terra`, matching the intended demo: input cap 12,000 and total output cap 2,048 tokens/call. Reserve **$2.62** including possible cache-write premium; an optional repeated follow-up adds at most 40 calls/$2.19 (88 calls/$4.81 combined). Incomplete responses are recorded separately from behavioral failures. Actual token preflight and separate approval are needed before a live run. Fixture tests validate application logic only; they do not demonstrate model compliance. There are no website scoring or annotation features.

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
```

Browser checks use fresh contexts and intercept chat requests; screenshots/test exports stay in ignored `.run/`. See [verification results](docs/verification.md).

The flight scenario adapts [VC-CSR-training's flight cancellation source at revision d61daa8](https://github.com/cmu-teleperformance-research/VC-CSR-training/blob/d61daa878ec4fc5cacf5c05986ef819e1ea777b2/backend/prompts/scenarios/flight_cancellation.txt) for a human customer and AI CSR. Policies are fictional, not statements of current airline rules. [Design decisions](docs/design-decisions.md) explain the adaptation and snapshot compatibility. [Module evidence](docs/module-evidence.md) retains academic citations and limitations; supplied PDFs and private research documents are not distributed. See also the [API contract](docs/api-contract.md) and [optional manual observations](docs/manual-behavior-check.md).
