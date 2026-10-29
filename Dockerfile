FROM node:22-bookworm-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/src ./src
COPY shared/defaults.json /build/shared/defaults.json
RUN npm run build

FROM python:3.12-slim-bookworm AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/local/bin/uv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-cache --no-install-project

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CSAT_DEPLOYMENT=production \
    PATH="/app/backend/.venv/bin:$PATH"
WORKDIR /app/backend
COPY --from=dependencies /app/backend/.venv /app/backend/.venv
COPY backend/csat_backend ./csat_backend
COPY shared/defaults.json /app/shared/defaults.json
COPY --from=frontend /build/frontend/dist /app/frontend/dist
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app
USER app
EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn csat_backend.app:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --no-access-log"]
