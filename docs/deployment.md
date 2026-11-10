# Deployment (Render) and access protection

The project ships as **one Docker web service**: the FastAPI backend serves the API under `/api/*` and the
built React frontend for every other path. One public URL, same-origin API calls, no CORS, and the OpenAI
key lives only in the service's environment. The local launcher (`scripts/Start.ps1`, Vite proxy) is
unchanged and runs without a password.

| File | Purpose |
| --- | --- |
| `Dockerfile` | Multi-stage build: Node 22 builds `frontend/dist`; Python 3.13 + uv installs `backend/uv.lock`; uvicorn binds `0.0.0.0:$PORT`; container health check on `/healthz`. |
| `.dockerignore` | Keeps `.env`, virtualenvs, node_modules, `.run/`, backups and references out of the image. |
| `render.yaml` | Render Blueprint: free Docker web service, one instance, health check `/healthz`, all environment variables. |
| `backend/csat_backend/security.py` | Researcher session cookie (HMAC-signed, HttpOnly, SameSite=Lax, Secure), login throttle. |
| `backend/csat_backend/limits.py` | Rolling budgets for paid model calls. |
| `backend/csat_backend/participants.py` | Server-side participant sessions (frozen configuration + transcript). |

## What is protected

| Surface | Protection |
| --- | --- |
| `/healthz` | Public readiness probe for Render; returns only `{"status":"ok"}`. |
| `/api/auth/session`, `/api/auth/login`, `/api/auth/logout` | Public; login is throttled (`CSAT_LOGIN_ATTEMPTS_PER_MINUTE` failed attempts per rolling minute, then HTTP 429). |
| `/api/health`, `/api/defaults`, `/api/compile`, `/api/chat`, `/api/validate-import`, `/api/limits`, `/api/participant-sessions*` | **Researcher session required** (HTTP 401 otherwise). Enforced by a FastAPI dependency on the server, independent of the UI. |
| `/api/participant/<token>` and `/api/participant/<token>/chat` | Public, but only valid for an unexpired, unrevoked 192-bit random link token created by a researcher. Responses contain the customer brief, customer-only background and transcript only: never the prompt, condition, model name or latency. The request body is `{message}`; any configuration or history field is rejected (HTTP 422). |
| Static files (`/`, `/participant/...`, `/assets/*`) | Public. The bundle contains no secrets; without a session every data request returns 401 and the researcher UI shows the sign-in screen. |
| Every model call | Admitted by the budget first (see Cost protection). The OpenAI key is never returned by any endpoint; `/api/health` reports presence only. |

The researcher password is compared in constant time and never logged or echoed. The session cookie is
signed with `CSAT_SESSION_SECRET` (or a per-process random secret when unset, which signs everyone out on
restart) and expires after `CSAT_SESSION_HOURS`. Set `CSAT_REQUIRE_AUTH=true` in any public deployment so the
service refuses to start without a password.

Known limits of this lightweight scheme: one shared password for the team (rotate it to revoke access),
no per-user accounts or audit log, and the sign-in screen is the only UI for expired sessions (the app shows
"Researcher sign-in required" on 401 and a reload returns to the sign-in screen).

## Participant isolation

Researchers create participant links from **Menu > Participant sessions…**. The server compiles and freezes
the current draft, stores it with the requested model, and returns `/participant/<token>`. Participants
open that link, see only their case information and the chat, and can send up to the session's message
limit until the link expires (`CSAT_PARTICIPANT_HOURS`) or the researcher revokes it. The transcript lives on
the server; the researcher downloads it as an export bundle and reviews it with **Menu > Import JSON**.
Browser local storage is not used by the participant view at all.

Limits: links are capabilities, not identities (anyone holding a live link can chat); sessions are kept in
server memory, so they disappear on restart, redeploy or free-instance sleep; download transcripts you want
to keep. Participants' first message is counted when the server accepts it, so a provider failure does not
consume the message budget.

## Cost protection

All model calls (researcher chat and participant chat) pass through one in-memory admission budget:

| Variable | Default (local) | Render value | Meaning |
| --- | --- | --- | --- |
| `CSAT_CHAT_PER_MINUTE` | 20 | 10 | Shared admitted calls per rolling minute. |
| `CSAT_CHAT_PER_DAY` | 300 | 150 | Shared admitted calls per rolling 24 hours: the global usage limit for internal testing. |
| `CSAT_CHAT_PER_MINUTE_PER_CLIENT` | 8 | 6 | Per conversation (researcher) or per link (participant) per rolling minute; stops rapid repeated submissions. |
| `CSAT_MAX_CONCURRENT` | 2 | 2 | In-flight model calls. |
| `CSAT_MAX_PROMPT_CHARACTERS` | 40000 | 40000 | Compiled prompt cap for chat and participant sessions (preview still compiles). |
| `OPENAI_TIMEOUT_SECONDS` | 45 | 90 | Provider deadline per call; no automatic retries. |
| `OPENAI_MAX_OUTPUT_TOKENS` | 2048 | 2048 | Output cap including reasoning tokens. |

Existing bounds remain: 2 MiB request bodies (10 MiB for import), 100 history messages / 120,000 characters,
20,000 characters per message. Limits reply with HTTP 429 (or 413) and a `Retry-After` header; the messages
name no secrets. Every admitted attempt counts, including provider failures, so retries are never free.
`GET /api/limits` (researcher) shows the current counters.

**Limitations:** counters are per process. They reset on restart, redeploy and free-instance sleep, and
are not shared between instances or workers; keep `numInstances: 1` and one uvicorn worker. Counts are
calls, not tokens, so configure a provider-side spending limit as the real ceiling.

## Environment variables

| Variable | Required | Where | Notes |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | For chat | Render dashboard (secret) | Never committed; never sent to the browser. |
| `OPENAI_MODEL` | For chat | Render dashboard | Exact model id the key can access (locally `gpt-5.6-terra`). Changing it requires new conversations and new participant links. |
| `CSAT_RESEARCHER_PASSWORD` | Yes (public deploy) | Render dashboard (secret) | 16+ random characters shared with the team only. |
| `CSAT_SESSION_SECRET` | Recommended | Render generates it (`generateValue: true`) | Keeps sign-ins valid across restarts. |
| `CSAT_REQUIRE_AUTH` | Yes (public deploy) | `render.yaml` (`true`) | Fail closed without a password. |
| `CSAT_COOKIE_SECURE` | No | `render.yaml` (`always`) | `auto` marks the cookie Secure on https requests; Render terminates TLS, so `always` is explicit. |
| `CSAT_SESSION_HOURS`, `CSAT_LOGIN_ATTEMPTS_PER_MINUTE` | No | defaults 12, 10 | Session lifetime; failed-login throttle. |
| `CSAT_CHAT_*`, `CSAT_MAX_*`, `CSAT_PARTICIPANT_*` | No | `render.yaml` | See Cost protection and Participant isolation. |
| `CSAT_STATIC_DIR` | Single-service layout | Dockerfile (`/app/frontend/dist`) | Directory containing `index.html`; startup fails fast if missing. |
| `CSAT_CORS_ORIGINS` | Split layout only | Render dashboard | Comma-separated full origins. Leave unset here. |
| `VITE_CSAT_API_BASE` | Split layout only | Frontend build environment | Absolute API origin baked into the frontend; unset means same-origin `/api`. |
| `PORT` | Set by Render | — | The container binds `0.0.0.0:$PORT`. |

Without a key and model the deployed app still loads, signs researchers in, compiles prompts and reports
"Model not configured"; chat returns HTTP 503 and never fabricates replies.

## Deploy with the Blueprint (account owner steps)

1. Push the branch to GitHub (`.gitignore` already excludes `.env`, `.run/`, `backups/`, `dist/`, references).
2. Render dashboard: **New → Blueprint**, select the repository and the branch, confirm the `csat-prompt-stack` service.
3. When prompted, enter `OPENAI_API_KEY`, `OPENAI_MODEL` and a freshly generated `CSAT_RESEARCHER_PASSWORD`
   (for example `python -c "import secrets;print(secrets.token_urlsafe(24))"`). `CSAT_SESSION_SECRET` is generated by Render.
4. Wait for the build (3–5 minutes). Render marks the service live once `GET /healthz` returns 200.
5. Verify (next section), then share the URL and, separately, the password with the team.

Manual alternative: **New → Web Service**, runtime *Docker*, root directory `.`, health check path `/healthz`,
then add the same environment variables.

Free-plan notes: the instance sleeps after about 15 minutes idle; the first request afterwards can take up to a
minute, and sleeping clears in-memory sessions, counters and participant links. There is no persistent disk.
No paid upgrade is required for internal testing.

## Verification checklist after deploy

```text
GET  /healthz                      -> 200 {"status":"ok"}            (no sign-in)
GET  /api/health                   -> 401 {"detail":"Researcher sign-in required."}
GET  /                             -> 200 html; the page shows "Researcher sign-in"
POST /api/auth/login (wrong)       -> 401; 10 wrong attempts in a minute -> 429
POST /api/auth/login (correct)     -> 200, Set-Cookie csat_session; HttpOnly; Secure; SameSite=lax
GET  /api/health (with cookie)     -> 200 {"configured":true,...}
sign in, View Prompt, New conversation, send one message -> reply with "Actual model" (one paid call)
Menu > Participant sessions > Create link; open the link in a private window -> case info + chat, no sign-in
refresh /participant/<token>       -> transcript still present
Menu > Sign out                    -> sign-in screen; /api/health -> 401 again
```

The same checks were run locally against the built image with a temporary password
(`docker build -t csat-prompt-stack:local .`; `docker run -p 127.0.0.1:18080:10000 -e PORT=10000 -e CSAT_REQUIRE_AUTH=true
-e CSAT_RESEARCHER_PASSWORD=... csat-prompt-stack:local`); see `docs/verification.md` and `scripts/ui-tasks-smoke.mjs`.

## Split layout (optional)

If the frontend must be a Render **Static Site** instead: build command `cd frontend && npm ci && npm run build`,
publish directory `frontend/dist`, build env `VITE_CSAT_API_BASE=https://<api-service>.onrender.com`, and a
rewrite rule `/* → /index.html`. On the API service set `CSAT_CORS_ORIGINS=https://<static-site>.onrender.com`
and omit `CSAT_STATIC_DIR`. The frontend sends credentials cross-origin and the API allows credentials for the
listed origins only. The single-service layout above is simpler and is the tested path.

## Security notes

- Credentials are read only from the backend process environment or `backend/.env`; the frontend bundle contains
  no key or password and the API never echoes them (`tests/test_auth.py`, `tests/test_deployment.py`).
- The public URL is protected by one shared password. Anyone who obtains it can trigger paid calls within the
  configured budgets; rotate it if it leaks and set a provider-side spending limit.
- Participant links grant chat access only, within their message limit and lifetime.
- Conversation data for researchers lives in each browser; participant transcripts live in server memory until downloaded.
