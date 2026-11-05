# Deployment (Render)

The project ships as **one Docker web service**: the FastAPI backend serves the API under `/api/*` and the
built React frontend for every other path. One public URL, same-origin API calls, no CORS, and the
OpenAI key lives only in the service's environment. The local launcher (`scripts/Start.ps1`, Vite proxy)
is unchanged.

Files:

| File | Purpose |
| --- | --- |
| `Dockerfile` | Multi-stage build: Node 22 builds `frontend/dist`; Python 3.13 + uv installs `backend/uv.lock`; uvicorn binds `0.0.0.0:$PORT`. |
| `.dockerignore` | Keeps `.env`, virtualenvs, node_modules, `.run/`, backups and references out of the image. |
| `render.yaml` | Render Blueprint: free Docker web service, health check `/api/health`, environment variables. |
| `backend/csat_backend/settings.py` | New optional settings `CSAT_STATIC_DIR` and `CSAT_CORS_ORIGINS`. |
| `backend/csat_backend/app.py` | Serves the static build with an `index.html` fallback (so `/participant` survives refresh) and optional CORS. |

## Environment variables

| Variable | Required | Where | Notes |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | For chat | Render dashboard (secret) | Never committed; never sent to the browser. `/api/health` only reports presence. |
| `OPENAI_MODEL` | For chat | Render dashboard | Exact model id the key can access (locally `gpt-5.6-terra`). Changing it requires new conversations. |
| `OPENAI_TIMEOUT_SECONDS` | No | `render.yaml` (90) | 1–120. Reasoning models may need more than the local default of 45. |
| `OPENAI_MAX_OUTPUT_TOKENS` | No | `render.yaml` (2048) | 16–8192, includes reasoning tokens. |
| `CSAT_STATIC_DIR` | Single-service layout | `render.yaml` / Dockerfile (`/app/frontend/dist`) | Directory containing `index.html`; startup fails fast if it is missing. |
| `CSAT_CORS_ORIGINS` | Split layout only | Render dashboard | Comma-separated full origins, e.g. `https://csat-ui.onrender.com`. Leave unset for the single-service layout. |
| `VITE_CSAT_API_BASE` | Split layout only | Frontend build environment | Absolute API origin baked into the frontend at build time. Unset means same-origin `/api`. |
| `PORT` | Set by Render | — | The container binds `0.0.0.0:$PORT`. |

Without a key and model the deployed app still loads, compiles prompts, and reports "Model not configured";
chat returns HTTP 503 and never fabricates replies.

## Deploy with the Blueprint

1. Push this repository to GitHub/GitLab (the `.gitignore` already excludes `.env`, `.run/`, `backups/`, `dist/`).
2. In the Render dashboard choose **New → Blueprint**, select the repository, and confirm the `csat-prompt-stack` service.
3. When prompted for `OPENAI_API_KEY` and `OPENAI_MODEL`, paste the values (both are `sync: false`, so they are never read from the repo).
4. Wait for the first build (about 3–5 minutes). Render marks the service live once `GET /api/health` returns 200.
5. Open `https://<service-name>.onrender.com/`. Share that URL with the team; `/participant` is the participant view.

Manual alternative (no Blueprint): **New → Web Service**, runtime *Docker*, root directory `.`,
health check path `/api/health`, then add the same environment variables.

Free-plan notes: the instance sleeps after about 15 minutes idle and the first request afterwards can take
up to a minute; there is no persistent disk, which is fine because all research data stays in the browser's
local storage (export regularly). No paid upgrade is needed.

## Verification checklist after deploy

```text
GET  /api/health      -> 200 {"status":"ok","configured":true,"apiKeyPresent":true,"requestedModel":"...","providerVerified":false}
GET  /                -> 200 text/html (researcher workspace loads, modules and Base prompt visible)
GET  /participant     -> 200 text/html (participant view loads; refresh keeps working)
GET  /api/defaults    -> 200 JSON
POST /api/compile     -> 200 (View Prompt shows sections)
chat message          -> a reply with "Actual model" in Response details (paid call)
```

The same checks were run locally against the built image (`docker build -t csat-prompt-stack:local .`,
`docker run -p 127.0.0.1:18080:10000 -e PORT=10000 csat-prompt-stack:local`); see `docs/verification.md`.

## Split layout (optional)

If the frontend must be a Render **Static Site** instead: build command `cd frontend && npm ci && npm run build`,
publish directory `frontend/dist`, build env `VITE_CSAT_API_BASE=https://<api-service>.onrender.com`, and a
rewrite rule `/* → /index.html`. On the API service set `CSAT_CORS_ORIGINS=https://<static-site>.onrender.com`
and omit `CSAT_STATIC_DIR`. The single-service layout above is simpler and is the tested path.

## Security notes

- Credentials are read only from the backend process environment or `backend/.env`; the frontend bundle
  contains no key and the API never echoes it (`tests/test_deployment.py`, `tests/test_api.py`).
- The public URL has **no authentication**. Anyone with the link can use the researcher workspace and
  trigger paid model calls. Share it only within the team and rotate the key if it leaks. The participant
  view is an interface separation, not an access control (see README).
- Conversation data lives in each visitor's browser, not on the server.
