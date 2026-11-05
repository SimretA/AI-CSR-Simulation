"""Researcher session cookies and login throttling. Nothing here logs passwords, secrets or request bodies.

The cookie is an HMAC-SHA256 signed, base64url JSON payload {"r": role, "iat": issued, "exp": expiry}.
It is HttpOnly and SameSite=Lax; the Secure flag follows the request scheme unless overridden.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import secrets
from collections import deque
from time import monotonic, time

from fastapi import HTTPException, Request, Response

from .settings import Settings

COOKIE_NAME = "csat_session"
RESEARCHER = "researcher"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign_session(settings: Settings, role: str = RESEARCHER, *, now: float | None = None) -> str:
    issued = int(now if now is not None else time())
    payload = _b64(json.dumps({"r": role, "iat": issued, "exp": issued + int(settings.session_hours * 3600)}, separators=(",", ":")).encode())
    signature = _b64(hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{signature}"


def verify_session(settings: Settings, token: str | None, *, now: float | None = None) -> str | None:
    """Return the role carried by a valid, unexpired token; None otherwise."""
    if not token or "." not in token or not settings.session_secret:
        return None
    payload, _, signature = token.partition(".")
    expected = _b64(hmac.new(settings.session_secret.encode(), payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(signature, expected):
        return None
    try:
        data = json.loads(_unb64(payload))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or data.get("r") != RESEARCHER or not isinstance(data.get("exp"), int):
        return None
    if data["exp"] <= (now if now is not None else time()):
        return None
    return RESEARCHER


def cookie_secure(settings: Settings, request: Request) -> bool:
    if settings.cookie_secure == "always":
        return True
    if settings.cookie_secure == "never":
        return False
    return request.url.scheme == "https"


def set_session_cookie(settings: Settings, request: Request, response: Response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=int(settings.session_hours * 3600), httponly=True, samesite="lax",
                        secure=cookie_secure(settings, request), path="/")


def clear_session_cookie(settings: Settings, request: Request, response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=cookie_secure(settings, request))


def current_role(settings: Settings, request: Request) -> str | None:
    if not settings.auth_enabled:
        return RESEARCHER  # Local development without a password: the single user is the researcher.
    return verify_session(settings, request.cookies.get(COOKIE_NAME))


def require_researcher(request: Request) -> str:
    """FastAPI dependency for researcher-only routes. Enforced server-side regardless of the UI."""
    settings: Settings = request.app.state.settings
    role = current_role(settings, request)
    if role != RESEARCHER:
        raise HTTPException(status_code=401, detail="Researcher sign-in required.", headers={"Cache-Control": "no-store"})
    return role


def password_matches(settings: Settings, candidate: str) -> bool:
    return bool(settings.researcher_password) and secrets.compare_digest(candidate.encode("utf-8"), settings.researcher_password.encode("utf-8"))


class LoginThrottle:
    """Global rolling-minute cap on failed sign-in attempts. In-memory: resets on restart, per process."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.failures: deque[float] = deque()

    def check(self) -> None:
        now = monotonic()
        while self.failures and self.failures[0] <= now - 60:
            self.failures.popleft()
        if len(self.failures) >= self.per_minute:
            retry = max(1, math.ceil(self.failures[0] + 60 - now))
            raise HTTPException(status_code=429, detail="Too many sign-in attempts. Try again in a minute.", headers={"Retry-After": str(retry)})

    def record_failure(self) -> None:
        self.failures.append(monotonic())
