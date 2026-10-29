"""Shared single-process demo protection; never logs credentials or request bodies."""

import base64
import binascii
import math
import secrets
from collections import deque
from time import monotonic

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from starlette.staticfiles import StaticFiles
from starlette.routing import Match
from starlette.types import ASGIApp, Receive, Scope, Send

from .settings import Settings


class DemoAuthMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings):
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or not self.settings.demo_password or (scope["path"] == "/healthz" and scope["method"] in {"GET", "HEAD"}):
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        username, password = b"", b""
        try:
            header = headers.get(b"authorization", b"")
            scheme, encoded = header.split(b" ", 1)
            if scheme.lower() == b"basic":
                decoded = base64.b64decode(encoded, validate=True)
                username, password = decoded.split(b":", 1)
        except (ValueError, binascii.Error):
            pass
        user_ok = secrets.compare_digest(username, self.settings.demo_username.encode("utf-8"))
        password_ok = secrets.compare_digest(password, self.settings.demo_password.encode("utf-8"))
        if not (user_ok and password_ok):
            await JSONResponse(status_code=401, content={"detail": "Demo sign-in required."},
                               headers={"WWW-Authenticate": 'Basic realm="CSAT Demo", charset="UTF-8"', "Cache-Control": "no-store"})(scope, receive, send)
            return
        # Browsers cache Basic credentials. Reject cross-site writes before any
        # body parsing/provider work, including no-cors POSTs without Content-Type.
        if scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            origin = headers.get(b"origin")
            host = headers.get(b"host", b"").lower()
            foreign_origin = origin is not None and origin.lower() not in {b"https://" + host, b"http://" + host}
            if foreign_origin or headers.get(b"sec-fetch-site") == b"cross-site":
                await JSONResponse(status_code=403, content={"detail": "Use the demo website to submit browser requests."})(scope, receive, send)
                return
        await self.app(scope, receive, send)


class ChatBudget:
    """Rolling global limits, independent of user-controlled proxy/IP headers.

    Acquire/release do not await, so admission is atomic on the single worker's
    event loop. Count every admitted attempt, including provider failures.
    """
    def __init__(self, settings: Settings):
        self.settings = settings
        self.minute = deque()
        self.day = deque()
        self.active = 0

    def acquire(self):
        now = monotonic()
        for entries, window in ((self.minute, 60), (self.day, 86400)):
            while entries and entries[0] <= now - window:
                entries.popleft()
        for entries, limit, window in ((self.minute, self.settings.chat_per_minute, 60),
                                        (self.day, self.settings.chat_per_day, 86400)):
            if len(entries) >= limit:
                retry = max(1, math.ceil(entries[0] + window - now))
                raise HTTPException(status_code=429, detail="The shared demo request budget is exhausted. Try again later.", headers={"Retry-After": str(retry)})
        if self.active >= self.settings.max_concurrent:
            raise HTTPException(status_code=429, detail="The demo is busy. Try again shortly.", headers={"Retry-After": "5"})
        self.minute.append(now)
        self.day.append(now)
        self.active += 1

    def release(self):
        self.active -= 1


class WebsiteFiles(StaticFiles):
    """Keep unknown API routes JSON and preserve existing API method errors."""
    def __init__(self, *, directory, api_routes):
        super().__init__(directory=directory, html=True)
        self.api_routes = api_routes

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["path"] == "/api" or scope["path"].startswith("/api/"):
            status = 405 if any(route.matches(scope)[0] == Match.PARTIAL for route in self.api_routes) else 404
            await JSONResponse(status_code=status, content={"detail": "Method Not Allowed" if status == 405 else "Not Found"})(scope, receive, send)
            return
        await super().__call__(scope, receive, send)
