# Deploy a private demonstration on Render

This repository deploys one Docker web service: Vite builds the website, and FastAPI serves the built files and `/api` on the same HTTPS origin. The container runs as an unprivileged user, with one Uvicorn worker listening on `0.0.0.0:$PORT` (local fallback: `10000`). Authentication covers the website, assets, API and API documentation. Only `GET /healthz` is public; its response is `{"status":"ok"}` and does not check the model provider. The intended demo profile is Terra / 2048 output tokens / 45 seconds, with reasoning and sampling parameters omitted exactly as in the application adapter.

## Account setup and deployment

1. Sign in to GitHub and make the reviewed deployment branch available in your own repository. Never upload `backend/.env`, API keys, researcher exports or private reference files. The build context uses an allowlist in `.dockerignore`.
2. Sign in to [Render](https://dashboard.render.com/), choose **New > Blueprint**, connect that GitHub repository, and select the branch containing this `render.yaml`. Choose a new service name if a service with the default name already exists. Review the proposed resources before creating them. The template requests one **Free** Docker web service; check the account's current plan availability and charges in the dashboard.
3. Enter `OPENAI_API_KEY` and `CSAT_DEMO_PASSWORD` when prompted; the Blueprint explicitly sets `OPENAI_MODEL=gpt-5.6-terra`. Use a dedicated provider project/key with limited permissions. Confirm Terra is available to that project without substituting a different model for only one experiment arm; access has not been tested. Generate the demo password with your password manager: at least 24 random characters, including at least 12 distinct characters. The username defaults to `researcher`.
4. Create the Blueprint. Wait for the initial build and deployment, then open the service's **HTTPS** `onrender.com` address. Your browser prompts for the demo username and password and sends those credentials on same-origin requests. Share credentials privately with intended demo users; do not put credentials in a URL, frontend environment variable, source file or screenshot.
5. Confirm the browser shows the app after sign-in. In a fresh private window, `/`, `/api/health`, `/docs` and `/openapi.json` must require sign-in. `/healthz` should reveal only status. Viewing the website and compiling prompts do not call the model. Sending a chat message does call the configured provider and can incur charges.

Render prompts for `sync: false` variables during initial Blueprint creation. For later secret changes, use the service's **Environment** settings and redeploy. Automatic deployment is disabled; use **Manual Deploy > Deploy latest commit** for reviewed updates. Keep **one instance**, disable autoscaling and leave the Docker start command unchanged. See [Render's Blueprint reference](https://render.com/docs/blueprint-spec).

The Docker service builds from the repository root using `Dockerfile`; leave the root directory unset. If using **New > Web Service** instead, select the same repository and branch, choose **Docker**, set health check path `/healthz`, and enter every environment variable below before deployment. No separate static site, CORS setup, build command or start-command override is needed. See [Render Docker builds](https://render.com/docs/docker) and its [FastAPI binding example](https://render.com/docs/deploy-fastapi).

## Server environment

| Variable | Demo value / meaning |
| --- | --- |
| `CSAT_DEPLOYMENT` | `production`; refuses startup if the gate is absent or too weak. `local` is for private local development only. |
| `CSAT_DEMO_USERNAME` | `researcher`; nonempty, no colon. |
| `CSAT_DEMO_PASSWORD` | Secret, randomly generated, 24-256 characters with at least 12 distinct characters. Any nonempty password enables the gate and demo limits. |
| `OPENAI_API_KEY` | Server-only provider credential. |
| `OPENAI_MODEL` | `gpt-5.6-terra`, matching the experiment; project access is unverified. |
| `OPENAI_TIMEOUT_SECONDS` | `45`; valid range 1-120 seconds. |
| `OPENAI_MAX_OUTPUT_TOKENS` | `2048` explicitly in the Blueprint to match the experiment and original app; includes reasoning. Valid range 16-8192. Generic production fallback stays 512 if omitted, so preserve the explicit value. |
| `CSAT_CHAT_PER_MINUTE` | `6` shared attempts in a rolling 60-second window; range 1-1000. |
| `CSAT_CHAT_PER_DAY` | `100` shared attempts in a rolling 24-hour window; range 1-10000. |
| `CSAT_MAX_CONCURRENT` | `2` simultaneous provider calls; range 1-20. |
| `CSAT_MAX_PROMPT_CHARACTERS` | `20000` characters in the compiled instructions; range 1-120000. |
| `CSAT_MAX_HISTORY_CHARACTERS` | `20000` characters across history plus the new message; range 1-120000. |
| `PORT` | Supplied by Render; container fallback is `10000`. |

The limits apply before provider calls. Invalid or unauthorized requests do not reach the provider. Admitted attempts consume quota even if the provider fails; failures never trigger automatic retries. Too many requests return `429` with `Retry-After`, and oversize prompts/history return `413`. Inputs are not silently truncated. Existing request-body and individual-message limits still apply. Headers claiming a different client IP cannot bypass the shared quotas. Authenticated browser writes from a different host are rejected before provider calls; the app uses the same host for its website and API.

## Operational limits

This is a small, password-gated demo, not an account system. All users share credentials and budgets. Browser Basic authentication has no reliable application logout; close the private browsing session when finished, and rotate the password to revoke access. Use HTTPS for every remote visit. Render terminates HTTPS before the container's internal HTTP listener; do not expose the container's HTTP port directly on the internet.

Quotas live in one process. Restarts, redeploys and sleeping/resuming instances can reset them; overlapping deployment instances can temporarily each have their own quota. Multiple workers or autoscaling multiply the available budget. Keep one worker and one instance. These limits reduce exposure but are not a guaranteed spending ceiling: configure provider-side project limits/alerts and review their enforcement behavior, monitor usage, and revoke the dedicated key when the demo ends. Output tokens and input characters are different units; character limits do not predict exact token costs.

The app does not log passwords, API keys or request bodies. Container access logging is disabled. Configuration metadata in `/api/health` is authenticated; `/healthz` readiness does not establish provider connectivity. Provider errors are sanitized. Chats and configurations remain in each browser's local storage, so another browser or device does not share them; users should export data they want to retain.

## Local container check

With Docker running, build from the repository root:

```sh
docker build -t ai-csr-simulation-demo .
docker run --rm -p 127.0.0.1:10000:10000 --env-file backend/.env -e CSAT_DEPLOYMENT=production ai-csr-simulation-demo
```

Set a strong password in the untracked `backend/.env` first. Omit provider credentials to verify the gate, website and compilation without paid calls. Open `http://127.0.0.1:10000` for this loopback-only check. The backend dependencies use `uv sync --frozen --no-dev`; the frontend uses `npm ci`. The uv binary is pinned to a versioned official image following [uv's Docker guidance](https://docs.astral.sh/uv/guides/integration/docker/). Docker tags for Node/Python can receive updates; record image digests if byte-for-byte base image reproducibility is required.

## Gated local-browser smoke check

After starting a password-gated backend and, optionally, Vite, set `CSAT_GATED_BACKEND_URL`, `CSAT_GATED_WEB_URL`, `CSAT_DEMO_USERNAME` and `CSAT_DEMO_PASSWORD` in the test process environment, then run `node scripts/gated-browser-smoke.mjs`. It checks protected routes, minimal public health, same-origin/proxied compilation and browser session creation. It sends no chat/model requests. The Vite proxy preserves the original Host so the server can validate the browser Origin. Test credentials should be temporary and not reused for deployment.
