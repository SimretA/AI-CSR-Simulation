"""Local API with strict validation, bounded input, and sanitized public errors."""

import asyncio
import logging
import re
import sys
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.types import ASGIApp, Receive, Scope, Send

from .compiler import (FAILURE_EXTRACT_INSTRUCTIONS, SetupRequired, compile_configuration, failure_annotator_message,
                       parse_failure_annotator, split_failure_reasoning, turn_directive, turn_request)
from .limits import ChatBudget
from .models import (ChatMessage, ChatRequest, ChatResponse, Compilation, Configuration, Conversation, Defaults, ExportBundle,
                     FailureReasoning, Health, HistoryMessage, LoginRequest, ParticipantChatRequest, ParticipantChatResponse,
                     ParticipantMessage, ParticipantSessionCreate, ParticipantSessionDetail, ParticipantSessionSummary,
                     ParticipantView, Scenario, SessionInfo)
from .participants import ParticipantSession, ParticipantStore
from .provider import ModelProvider, OpenAIResponsesAdapter, ProviderTimeout
from .scenarios import load_scenarios
from .security import (RESEARCHER, LoginThrottle, clear_session_cookie, current_role, password_matches,
                       require_researcher, set_session_cookie, sign_session)
from .settings import BACKEND_ROOT, Settings, load_settings

BODY_LIMIT_BYTES = 2 * 1024 * 1024
IMPORT_LIMIT_BYTES = 10 * 1024 * 1024
MAX_HISTORY_MESSAGES = 100
MAX_HISTORY_CHARACTERS = 120_000
MAX_MESSAGE_CHARACTERS = 20_000
INVALID_INPUT = "Invalid input or unsupported schema version. Check required fields, module IDs, options, and runtime ranges."
logger = logging.getLogger("csat_backend")
_SECRET_TOKEN = re.compile(r"(sk-[A-Za-z0-9_-]+)|(Bearer\s+\S+)", re.IGNORECASE)


def public_provider_error(exc: BaseException) -> str:
    """Human-readable provider failure for logs/UI; redacts key-shaped tokens."""
    raw = f"{type(exc).__name__}: {exc}".strip()
    raw = _SECRET_TOKEN.sub("[redacted]", raw)
    if len(raw) > 500:
        raw = raw[:500] + "…"
    return (
        f"The model request failed ({raw}). "
        "Check backend configuration or retry this turn; no automatic retry was made."
    )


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

    async def generate(*, client_key: str, requested_model: str | None, instructions: str, history: list[HistoryMessage], message: str,
                       directive: str | None = None):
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
            extra = {"directive": directive} if directive else {}
            result = await asyncio.wait_for(adapter.generate(model=requested_model, instructions=instructions, history=history, message=message, **extra),
                                            timeout=current.timeout_seconds)
            if not isinstance(result.text, str) or not result.text.strip():
                raise ValueError("Empty provider response.")
        except (TimeoutError, ProviderTimeout):
            raise HTTPException(status_code=504, detail="The model request timed out. You can retry this turn; no automatic retry was made.") from None
        except HTTPException:
            raise
        except Exception as exc:
            # Full traceback goes to Render/local server logs; redacted summary is returned to the UI terminal.
            print(f"Model request failed: {exc!r}", file=sys.stderr, flush=True)
            logger.exception("Model request failed")
            raise HTTPException(status_code=502, detail=public_provider_error(exc)) from None
        finally:
            budget.release()
        return result, (perf_counter() - started) * 1000

    @app.post("/api/chat", response_model=ChatResponse, dependencies=[researcher])
    async def chat(request: ChatRequest):
        check_history(request.history, request.message)
        compilation = bounded_compilation(request.configuration)
        if request.fingerprint != compilation.fingerprint:
            raise HTTPException(status_code=409, detail="The configuration fingerprint does not match this snapshot. Start a new conversation.")
        # What this request may hold is decided here, from the customer's own messages: a record section only once they
        # satisfy its lookup rule, the outcome of an action only once the customer has accepted the offer, and the
        # scripted failure from the turn its instruction is due. A scenario without lookup rules is refused before the
        # provider is involved, whatever the client checked.
        conversation = [(item.role, item.content) for item in request.history] + [("user", request.message)]
        try:
            turn = turn_request(request.configuration, compilation, conversation)
        except SetupRequired as error:
            raise HTTPException(status_code=409, detail=str(error)) from None
        result, latency = await generate(client_key=f"researcher:{request.sessionId}", requested_model=request.requestedModel,
                                         instructions=turn.instructions, history=request.history, message=request.message,
                                         directive=turn_directive(request.configuration, request.history, turn.failure is not None))
        customer_text, reasoning = split_failure_reasoning(result.text)
        if not customer_text.strip():
            # Trailer-only or empty after strip: keep the raw text so the turn is not lost.
            customer_text, reasoning = result.text, None
        # CSR replies often omit the trailer because "do not disclose the study/script" wins. Annotate in a
        # separate call that is not under those instructions.
        # The annotator is given the failure as this request carried it, and only when the request carried it.
        failure_text = turn.failure
        armed = request.configuration.failure is not None and request.configuration.failure.enabled
        if armed and failure_text is None:
            # The failure is selected but not sent yet (its instruction waits for a lookup), so this reply cannot hold it.
            reasoning = {"invoked": False, "excerpt": None}
        if reasoning is None and failure_text is not None:
            try:
                annotated, annotate_ms = await generate(
                    client_key=f"researcher:{request.sessionId}:failure-annotate",
                    requested_model=request.requestedModel,
                    instructions=FAILURE_EXTRACT_INSTRUCTIONS,
                    history=[],
                    message=failure_annotator_message(failure_text=failure_text, customer_reply=customer_text),
                )
                reasoning = parse_failure_annotator(annotated.text)
                latency += annotate_ms
            except HTTPException:
                reasoning = None
        return ChatResponse(
            text=customer_text,
            actualModel=result.actual_model,
            fingerprint=compilation.fingerprint,
            modelLatencyMs=latency,
            sessionId=request.sessionId,
            requestId=request.requestId,
            failureReasoning=FailureReasoning(**reasoning) if reasoning else None,
            lookups=turn.lookups,
            actions=turn.actions,
        )

    @app.post("/api/validate-import", response_model=ExportBundle, response_model_exclude_unset=True, dependencies=[researcher])
    async def validate_import(bundle: ExportBundle):
        for conversation in bundle.conversations:
            if conversation.compilation != compile_configuration(conversation.configuration):
                raise HTTPException(status_code=422, detail="An imported conversation has an inconsistent compiled snapshot. Export it again from a supported version.")
        return bundle





#####################API ENDPOINTS V2####################################################
    def load_defaults() -> Defaults:
        path = BACKEND_ROOT.parent / "shared" / "defaults.json"
        return Defaults.model_validate_json(path.read_text(encoding="utf-8-sig"))

    @app.get("/api/defaults", response_model=Defaults, response_model_exclude_unset=True, dependencies=[researcher])
    async def defaults():
        try:
            return load_defaults()
        except (OSError, ValidationError, ValueError):
            raise HTTPException(status_code=500, detail="Default configuration could not be loaded.") from None

    @app.get("/api/scenarios", response_model=list[Scenario], response_model_exclude_unset=True, dependencies=[researcher])
    async def scenarios():
        """The scenarios written as Markdown, then the scenarios of the default configuration (the flight cancellation),
        so that every built-in scenario can be chosen on the setup page. The first one stays the first Markdown file."""
        try:
            listed = load_scenarios()
            return [*listed, *(scenario for scenario in load_defaults().scenarios if scenario.id not in {item.id for item in listed})]
        except (OSError, ValidationError, ValueError):
            raise HTTPException(status_code=500, detail="Scenarios could not be loaded.") from None

###########################################################



    frontend_dist = BACKEND_ROOT.parent / "frontend" / "dist"
    if frontend_dist.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

    return app



app = create_app()
