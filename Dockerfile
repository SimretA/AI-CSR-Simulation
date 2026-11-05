# Single-service image for Render (or any container host): the FastAPI backend serves the built frontend.
# The browser only ever talks to this origin; the OpenAI key stays in the server's environment.

# --- Stage 1: build the frontend -------------------------------------------------------------
FROM node:22-alpine AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# tsconfig includes vite.config.ts and the test setup, so devDependencies are required for `tsc -b`.
RUN npm run build

# --- Stage 2: runtime --------------------------------------------------------------------------
FROM python:3.13-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.10.4 /uv /bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/csat_backend/ ./csat_backend/
COPY shared/ /app/shared/
COPY --from=frontend /build/frontend/dist /app/frontend/dist
ENV PATH="/app/backend/.venv/bin:$PATH" CSAT_STATIC_DIR=/app/frontend/dist PORT=8000
EXPOSE 8000
RUN useradd --create-home --uid 10001 app && chown -R app:app /app
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/health',timeout=4)"
# Render injects PORT; bind every interface inside the container.
CMD ["sh", "-c", "exec uvicorn csat_backend.app:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log --proxy-headers --forwarded-allow-ips='*'"]
