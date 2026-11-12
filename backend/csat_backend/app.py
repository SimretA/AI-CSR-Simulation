"""Local API with strict validation, bounded input, and sanitized public errors."""

import asyncio
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.types import ASGIApp, Receive, Scope, Send

from .compiler import compile_configuration
from .limits import ChatBudget
from .models import (ChatMessage, ChatRequest, ChatResponse, Compilation, Configuration, Conversation, Defaults, ExportBundle, Health,
                     HistoryMessage, LoginRequest, ParticipantChatRequest, ParticipantChatResponse, ParticipantMessage,
                     ParticipantSessionCreate, ParticipantSessionDetail, ParticipantSessionSummary, ParticipantView, SessionInfo)
from .participants import ParticipantSession, ParticipantStore
from .provider import ModelProvider, OpenAIResponsesAdapter, ProviderTimeout
from .security import (RESEARCHER, LoginThrottle, clear_session_cookie, current_role, password_matches,
                       require_researcher, set_session_cookie, sign_session)
from .settings import BACKEND_ROOT, Settings, load_settings

BODY_LIMIT_BYTES = 2 * 1024 * 1024
IMPORT_LIMIT_BYTES = 10 * 1024 * 1024
MAX_HISTORY_MESSAGES = 100
MAX_HISTORY_CHARACTERS = 120_000
MAX_MESSAGE_CHARACTERS = 20_000
INVALID_INPUT = "Invalid input or unsupported schema version. Check required fields, module IDs, options, and runtime ranges."


def validation_detail(error: RequestValidationError) -> str:
    """Name the failing fields so a researcher can correct the form. Only field paths and constraint messages are included,
    never the submitted values, so configuration content and secrets stay out of error responses."""
    hints = []
    for item in error.errors()[:5]:
        location = [str(part) for part in item.get("loc", ()) if part != "body"]
        message = str(item.get("msg", "")).removeprefix("Value error, ")[:200]
        if item.get("type") == "extra_forbidden":
            # The last segment is the client-supplied key; it is not echoed.
            location, message = location[:-1] or ["(request)"], "contains a field that is not part of the schema"
        path = ".".join(location)[:120]
        if path and message:
            hints.append(f"{path}: {message}")
    return f"{INVALID_INPUT} Problem fields: {'; '.join(hints)}." if hints else INVALID_INPUT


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


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def create_app(*, settings: Settings | None = None, provider: ModelProvider | None = None) -> FastAPI:
    app = FastAPI(title="CSAT Prompt Stack Playground API", version="1.1.0")
    app.state.settings = settings if settings is not None else load_settings()
    app.state.provider = provider
    app.state.budget = ChatBudget(app.state.settings)
    app.state.participants = ParticipantStore()
    app.state.login_throttle = LoginThrottle(app.state.settings.login_attempts_per_minute)
    app.add_middleware(BodyLimitMiddleware)
    if app.state.settings.cors_origins:
        # Only needed when the frontend is served from another origin (split deployment). Added last, so it wraps the body limit.
        app.add_middleware(CORSMiddleware, allow_origins=list(app.state.settings.cors_origins), allow_credentials=True,
                           allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"], max_age=600)
    researcher = Depends(require_researcher)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_request, error):
        return JSONResponse(status_code=422, content={"detail": validation_detail(error)})

    @app.exception_handler(Exception)
    async def unexpected_error(_request, _error):
        return JSONResponse(status_code=500, content={"detail": "The local server could not complete the request."})

    # --- Public readiness and authentication ---------------------------------------------------------------------

    @app.get("/healthz", include_in_schema=False)
    async def readiness():
        """Unauthenticated readiness probe for the platform health check. Reveals nothing about configuration."""
        return {"status": "ok"}

    @app.get("/api/auth/session", response_model=SessionInfo)
    async def session(request: Request):
        current = app.state.settings
        return SessionInfo(authRequired=current.auth_enabled, role=current_role(current, request))

    @app.post("/api/auth/login", response_model=SessionInfo)
    async def login(body: LoginRequest, request: Request, response: Response):
        current = app.state.settings
        if not current.auth_enabled:
            return SessionInfo(authRequired=False, role=RESEARCHER)
        throttle: LoginThrottle = app.state.login_throttle
        throttle.check()
        if not password_matches(current, body.password):
            throttle.record_failure()
            raise HTTPException(status_code=401, detail="Incorrect password.")
        set_session_cookie(current, request, response, sign_session(current))
        response.headers["Cache-Control"] = "no-store"
        return SessionInfo(authRequired=True, role=RESEARCHER)

    @app.post("/api/auth/logout", response_model=SessionInfo)
    async def logout(request: Request, response: Response):
        current = app.state.settings
        clear_session_cookie(current, request, response)
        return SessionInfo(authRequired=current.auth_enabled, role=None if current.auth_enabled else RESEARCHER)

    # --- Researcher endpoints -------------------------------------------------------------------------------------

    @app.get("/api/health", response_model=Health, dependencies=[researcher])
    async def health():
        current = app.state.settings
        return Health(configured=current.configured, apiKeyPresent=bool(current.api_key.strip()), requestedModel=current.model or None)

    @app.get("/api/defaults", response_model=Defaults, response_model_exclude_unset=True, dependencies=[researcher])
    async def defaults():
        try:
            path = BACKEND_ROOT.parent / "shared" / "defaults.json"
            return Defaults.model_validate_json(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValidationError, ValueError):
            raise HTTPException(status_code=500, detail="Default configuration could not be loaded.") from None

    @app.post("/api/compile", response_model=Compilation, dependencies=[researcher])
    async def compile_preview(configuration: Configuration):
        return compile_configuration(configuration)

    def bounded_compilation(configuration: Configuration) -> Compilation:
        compilation = compile_configuration(configuration)
        if len(compilation.prompt) > app.state.settings.max_prompt_characters:
            raise HTTPException(status_code=413, detail="The compiled prompt exceeds the configured size limit. Shorten the configuration.")
        return compilation

    def check_history(history: list[HistoryMessage], message: str) -> None:
        if len(history) > MAX_HISTORY_MESSAGES or sum(len(item.content) for item in history) + len(message) > MAX_HISTORY_CHARACTERS:
            raise HTTPException(status_code=413, detail="Conversation history is too long. Start a new conversation; no messages were truncated.")
        if len(message) > MAX_MESSAGE_CHARACTERS or any(len(item.content) > MAX_MESSAGE_CHARACTERS for item in history):
            raise HTTPException(status_code=413, detail="A message is too long. Shorten it or start a new conversation.")

    async def generate(*, client_key: str, requested_model: str | None, instructions: str, history: list[HistoryMessage], message: str):
        """Admit against the budget, call the provider once, and translate failures into sanitized errors."""
        current = app.state.settings
        if not current.configured:
            raise HTTPException(status_code=503, detail="Model is not connected. Set OPENAI_API_KEY and OPENAI_MODEL in backend/.env, then restart the backend.")
        if requested_model != current.model:
            raise HTTPException(status_code=409, detail="The configured model changed. Start a new conversation to use the current model.")
        adapter = app.state.provider if app.state.provider is not None else OpenAIResponsesAdapter(current)
        budget: ChatBudget = app.state.budget
        budget.acquire(client_key)
        started = perf_counter()
        try:
            result = await asyncio.wait_for(adapter.generate(model=requested_model, instructions=instructions, history=history, message=message),
                                            timeout=current.timeout_seconds)
            if not isinstance(result.text, str) or not result.text.strip():
                raise ValueError("Empty provider response.")
        except (TimeoutError, ProviderTimeout):
            raise HTTPException(status_code=504, detail="The model request timed out. You can retry this turn; no automatic retry was made.") from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=502, detail="The model request failed. Check backend configuration or retry this turn; no automatic retry was made.") from None
        finally:
            budget.release()
        return result, (perf_counter() - started) * 1000

    @app.post("/api/chat", response_model=ChatResponse, dependencies=[researcher])
    async def chat(request: ChatRequest):
        check_history(request.history, request.message)
        compilation = bounded_compilation(request.configuration)
        if request.fingerprint != compilation.fingerprint:
            raise HTTPException(status_code=409, detail="The configuration fingerprint does not match this snapshot. Start a new conversation.")
        result, latency = await generate(client_key=f"researcher:{request.sessionId}", requested_model=request.requestedModel,
                                         instructions=compilation.prompt, history=request.history, message=request.message)
        return ChatResponse(text=result.text, actualModel=result.actual_model, fingerprint=compilation.fingerprint,
                            modelLatencyMs=latency, sessionId=request.sessionId, requestId=request.requestId)

    @app.post("/api/validate-import", response_model=ExportBundle, response_model_exclude_unset=True, dependencies=[researcher])
    async def validate_import(bundle: ExportBundle):
        for conversation in bundle.conversations:
            if conversation.compilation != compile_configuration(conversation.configuration):
                raise HTTPException(status_code=422, detail="An imported conversation has an inconsistent compiled snapshot. Export it again from a supported version.")
        return bundle

    @app.get("/api/limits", dependencies=[researcher])
    async def limits():
        return app.state.budget.snapshot()

    # --- Participant sessions: researcher side ---------------------------------------------------------------------

    def summarize(session: ParticipantSession) -> ParticipantSessionSummary:
        enabled = sorted((m for m in session.configuration.modules if m.enabled), key=lambda m: (m.order, m.id))
        return ParticipantSessionSummary(
            id=session.id, label=session.label, url=f"/participant/{session.token}", createdAt=_iso(session.created_at),
            expiresAt=_iso(session.expires_at), status=session.status(), customerTurns=session.customer_turns,
            maxMessages=session.max_messages, requestedModel=session.requested_model, fingerprint=session.compilation.fingerprint,
            conditions=[f"{m.name}: {next(o.label for o in m.options if o.key == m.selectedOption)}" for m in enabled],
        )

    def as_conversation(session: ParticipantSession) -> Conversation:
        """Export-compatible record so researchers can import a participant transcript with the existing Import JSON flow."""
        messages = [ChatMessage(id=m.id, role=m.role, content=m.content, status="complete", actualModel=m.actualModel) for m in session.messages]
        return Conversation(id=f"participant-{session.id}", title=f"Participant: {session.label}", createdAt=_iso(session.created_at),
                            configuration=session.configuration, compilation=session.compilation, requestedModel=session.requested_model, messages=messages)

    @app.post("/api/participant-sessions", response_model=ParticipantSessionSummary, dependencies=[researcher])
    async def create_participant_session(body: ParticipantSessionCreate):
        current = app.state.settings
        compilation = bounded_compilation(body.configuration)
        try:
            session = app.state.participants.create(label=body.label, configuration=body.configuration, compilation=compilation,
                                                    requested_model=current.model or None, max_messages=body.maxMessages or current.participant_max_messages,
                                                    hours=current.participant_hours)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from None
        return summarize(session)

    @app.get("/api/participant-sessions", response_model=list[ParticipantSessionSummary], dependencies=[researcher])
    async def list_participant_sessions():
        return [summarize(session) for session in app.state.participants.list()]

    @app.get("/api/participant-sessions/{session_id}", response_model=ParticipantSessionDetail, response_model_exclude_unset=True, dependencies=[researcher])
    async def participant_session_detail(session_id: str):
        session = app.state.participants.get(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Unknown participant session.")
        return ParticipantSessionDetail(**summarize(session).model_dump(), conversation=as_conversation(session))

    @app.delete("/api/participant-sessions/{session_id}", response_model=ParticipantSessionSummary, dependencies=[researcher])
    async def revoke_participant_session(session_id: str):
        session = app.state.participants.get(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Unknown participant session.")
        session.revoked = True
        return summarize(session)

    # --- Participant sessions: participant side (link token only; no cookie, no configuration) --------------------

    def participant_view(session: ParticipantSession) -> ParticipantView:
        scenario = session.configuration.scenario
        return ParticipantView(status=session.status(), scenarioName=scenario.name, customerBrief=scenario.customerBrief,
                               privateCustomerBackground=scenario.privateCustomerBackground, targetDelayMs=session.compilation.runtime.targetDelayMs,
                               remainingMessages=max(0, session.max_messages - session.customer_turns),
                               messages=[ParticipantMessage(id=m.id, role=m.role, content=m.content, createdAt=m.createdAt) for m in session.messages])

    def participant_session_for(token: str) -> ParticipantSession:
        session = app.state.participants.by_link_token(token) if 16 <= len(token) <= 200 else None
        if session is None or session.status() == "revoked":
            raise HTTPException(status_code=404, detail="This participant link is not valid. Ask the researcher for a new link.")
        return session

    @app.get("/api/participant/{token}", response_model=ParticipantView, response_model_exclude_unset=True)
    async def participant_session_view(token: str):
        return participant_view(participant_session_for(token))

    @app.post("/api/participant/{token}/chat", response_model=ParticipantChatResponse, response_model_exclude_unset=True)
    async def participant_chat(token: str, body: ParticipantChatRequest):
        session = participant_session_for(token)
        status = session.status()
        if status == "expired":
            raise HTTPException(status_code=410, detail="This participant link has expired. Ask the researcher for a new link.")
        if status == "complete":
            raise HTTPException(status_code=409, detail="This conversation has reached its message limit.")
        if session.busy:
            raise HTTPException(status_code=409, detail="A reply is still being generated. Wait for it before sending another message.")
        history = [HistoryMessage(role=m.role, content=m.content) for m in session.messages]
        check_history(history, body.message)
        session.busy = True
        try:
            result, latency = await generate(client_key=f"participant:{session.id}", requested_model=session.requested_model,
                                             instructions=session.compilation.prompt, history=history, message=body.message)
        except HTTPException as error:
            if error.status_code in {503, 409}:  # Configuration details are for researchers, not participants.
                raise HTTPException(status_code=error.status_code, detail="The assistant is not available right now. Please tell the researcher.") from None
            raise
        finally:
            session.busy = False
        now = _iso(datetime.now(timezone.utc))
        session.messages.append(ParticipantMessage(id=str(uuid4()), role="user", content=body.message, createdAt=now))
        reply = ParticipantMessage(id=str(uuid4()), role="assistant", content=result.text, createdAt=_iso(datetime.now(timezone.utc)),
                                   actualModel=result.actual_model, modelLatencyMs=latency)
        session.messages.append(reply)
        # Participants never receive model identity or latency; strip them from the reply they see.
        return ParticipantChatResponse(reply=ParticipantMessage(id=reply.id, role="assistant", content=reply.content, createdAt=reply.createdAt),
                                       remainingMessages=max(0, session.max_messages - session.customer_turns))

    # --- Static frontend -------------------------------------------------------------------------------------------

    static_dir = app.state.settings.static_dir
    if static_dir is not None:
        # Single-service deployment: the API also serves the built frontend. API routes above take precedence;
        # every other path returns index.html so client routes such as /participant/<token> survive a refresh.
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
