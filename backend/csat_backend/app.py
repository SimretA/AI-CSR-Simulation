"""Local API with strict validation, bounded input, and sanitized public errors."""

import asyncio
from time import perf_counter

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.types import ASGIApp, Receive, Scope, Send

from .compiler import compile_configuration
from .models import ChatRequest, ChatResponse, Compilation, Configuration, Defaults, ExportBundle, Health
from .provider import ModelProvider, OpenAIResponsesAdapter, ProviderTimeout
from .settings import BACKEND_ROOT, Settings, load_settings

BODY_LIMIT_BYTES = 2 * 1024 * 1024
IMPORT_LIMIT_BYTES = 10 * 1024 * 1024
MAX_HISTORY_MESSAGES = 100
MAX_HISTORY_CHARACTERS = 120_000
MAX_MESSAGE_CHARACTERS = 20_000


class BodyLimitMiddleware:
    """Bound actual bytes even when Content-Length is absent or incorrect."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return
        limit = IMPORT_LIMIT_BYTES if scope["path"] == "/api/validate-import" else BODY_LIMIT_BYTES
        headers = dict(scope.get("headers", []))
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            declared = 0
        if declared > limit:
            await JSONResponse(status_code=413, content={"detail": "Request is too large. Export fewer conversations or shorten the configuration."})(scope, receive, send)
            return
        chunks = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            chunks.extend(event.get("body", b""))
            if len(chunks) > limit:
                await JSONResponse(status_code=413, content={"detail": "Request is too large. Export fewer conversations or shorten the configuration."})(scope, receive, send)
                return
            if not event.get("more_body", False):
                break
        sent = False

        async def buffered_receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(chunks), "more_body": False}
            return await receive()

        await self.app(scope, buffered_receive, send)


def create_app(*, settings: Settings | None = None, provider: ModelProvider | None = None) -> FastAPI:
    app = FastAPI(title="CSAT Prompt Stack Playground API", version="1.0.0")
    app.state.settings = settings if settings is not None else load_settings()
    app.state.provider = provider
    app.add_middleware(BodyLimitMiddleware)
    if app.state.settings.cors_origins:
        # Only needed when the frontend is served from another origin (split deployment). Added last, so it wraps the body limit.
        app.add_middleware(CORSMiddleware, allow_origins=list(app.state.settings.cors_origins), allow_methods=["GET", "POST"], allow_headers=["Content-Type"], max_age=600)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_request, _error):
        return JSONResponse(status_code=422, content={
            "detail": "Invalid input or unsupported schema version. Check required fields, module IDs, options, and runtime ranges."
        })

    @app.exception_handler(Exception)
    async def unexpected_error(_request, _error):
        return JSONResponse(status_code=500, content={"detail": "The local server could not complete the request."})

    @app.get("/api/health", response_model=Health)
    async def health():
        current = app.state.settings
        return Health(configured=current.configured, apiKeyPresent=bool(current.api_key.strip()), requestedModel=current.model or None)

    @app.get("/api/defaults", response_model=Defaults, response_model_exclude_unset=True)
    async def defaults():
        try:
            path = BACKEND_ROOT.parent / "shared" / "defaults.json"
            return Defaults.model_validate_json(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValidationError, ValueError):
            raise HTTPException(status_code=500, detail="Default configuration could not be loaded.") from None

    @app.post("/api/compile", response_model=Compilation)
    async def compile_preview(configuration: Configuration):
        return compile_configuration(configuration)

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest):
        if len(request.history) > MAX_HISTORY_MESSAGES or sum(len(item.content) for item in request.history) + len(request.message) > MAX_HISTORY_CHARACTERS:
            raise HTTPException(status_code=413, detail="Conversation history is too long. Start a new conversation; no messages were truncated.")
        if len(request.message) > MAX_MESSAGE_CHARACTERS or any(len(item.content) > MAX_MESSAGE_CHARACTERS for item in request.history):
            raise HTTPException(status_code=413, detail="A message is too long. Shorten it or start a new conversation.")
        current = app.state.settings
        if not current.configured:
            raise HTTPException(status_code=503, detail="Model is not connected. Set OPENAI_API_KEY and OPENAI_MODEL in backend/.env, then restart the backend.")
        if request.requestedModel != current.model:
            raise HTTPException(status_code=409, detail="The configured model changed. Start a new conversation to use the current model.")
        compilation = compile_configuration(request.configuration)
        if request.fingerprint != compilation.fingerprint:
            raise HTTPException(status_code=409, detail="The configuration fingerprint does not match this snapshot. Start a new conversation.")
        adapter = app.state.provider if app.state.provider is not None else OpenAIResponsesAdapter(current)
        started = perf_counter()
        try:
            result = await asyncio.wait_for(adapter.generate(
                model=request.requestedModel,
                instructions=compilation.prompt,
                history=request.history,
                message=request.message,
            ), timeout=current.timeout_seconds)
            if not isinstance(result.text, str) or not result.text.strip():
                raise ValueError("Empty provider response.")
        except (TimeoutError, ProviderTimeout):
            raise HTTPException(status_code=504, detail="The model request timed out. You can retry this turn; no automatic retry was made.") from None
        except Exception:
            raise HTTPException(status_code=502, detail="The model request failed. Check backend configuration or retry this turn; no automatic retry was made.") from None
        return ChatResponse(
            text=result.text,
            actualModel=result.actual_model,
            fingerprint=compilation.fingerprint,
            modelLatencyMs=(perf_counter() - started) * 1000,
            sessionId=request.sessionId,
            requestId=request.requestId,
        )

    @app.post("/api/validate-import", response_model=ExportBundle, response_model_exclude_unset=True)
    async def validate_import(bundle: ExportBundle):
        for conversation in bundle.conversations:
            if conversation.compilation != compile_configuration(conversation.configuration):
                raise HTTPException(status_code=422, detail="An imported conversation has an inconsistent compiled snapshot. Export it again from a supported version.")
        return bundle

    static_dir = app.state.settings.static_dir
    if static_dir is not None:
        # Single-service deployment: the API also serves the built frontend. API routes above take precedence;
        # every other path returns index.html so client routes such as /participant survive a refresh.
        root = static_dir.resolve()
        if (root / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def frontend(path: str):
            if path == "api" or path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Unknown API route.")
            candidate = (root / path).resolve() if path else root
            if path and candidate.is_file() and candidate.is_relative_to(root):
                return FileResponse(candidate)
            return HTMLResponse((root / "index.html").read_text(encoding="utf-8"), headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
