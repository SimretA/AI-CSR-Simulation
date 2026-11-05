"""Server-side participant sessions.

A researcher freezes a configuration into a session; the participant receives only an unguessable link
token. The frozen configuration, compiled prompt, requested model and transcript stay on the server, so a
participant request can neither read nor change the experimental condition. Sessions are in-memory: they
disappear on restart or redeploy and are not shared across instances (documented limitation).
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .models import Compilation, Configuration, ParticipantMessage


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class ParticipantSession:
    id: str
    token: str
    label: str
    created_at: datetime
    expires_at: datetime
    configuration: Configuration
    compilation: Compilation
    requested_model: str | None
    max_messages: int
    messages: list[ParticipantMessage] = field(default_factory=list)
    revoked: bool = False
    busy: bool = False

    @property
    def customer_turns(self) -> int:
        return sum(1 for message in self.messages if message.role == "user")

    def status(self, now: datetime | None = None) -> str:
        now = now or _now()
        if self.revoked:
            return "revoked"
        if now >= self.expires_at:
            return "expired"
        if self.customer_turns >= self.max_messages:
            return "complete"
        return "active" if self.messages else "unused"


class ParticipantStore:
    def __init__(self, *, max_sessions: int = 500):
        self.sessions: dict[str, ParticipantSession] = {}
        self.by_token: dict[str, ParticipantSession] = {}
        self.max_sessions = max_sessions

    def create(self, *, label: str, configuration: Configuration, compilation: Compilation, requested_model: str | None,
               max_messages: int, hours: float) -> ParticipantSession:
        if len(self.sessions) >= self.max_sessions:
            # Drop the oldest finished sessions first; never silently drop an active one.
            for session in sorted(self.sessions.values(), key=lambda item: item.created_at):
                if session.status() in {"revoked", "expired", "complete"}:
                    self.remove(session.id)
                if len(self.sessions) < self.max_sessions:
                    break
            if len(self.sessions) >= self.max_sessions:
                raise ValueError("Too many participant sessions are open. Revoke finished sessions first.")
        now = _now()
        session = ParticipantSession(
            id=secrets.token_urlsafe(8), token=secrets.token_urlsafe(24), label=label.strip() or "Participant session",
            created_at=now, expires_at=now + timedelta(hours=hours), configuration=configuration, compilation=compilation,
            requested_model=requested_model, max_messages=max_messages,
        )
        self.sessions[session.id] = session
        self.by_token[session.token] = session
        return session

    def get(self, session_id: str) -> ParticipantSession | None:
        return self.sessions.get(session_id)

    def by_link_token(self, token: str) -> ParticipantSession | None:
        # Constant-time lookup is unnecessary: tokens are 192-bit random values and dictionary lookup leaks nothing useful.
        return self.by_token.get(token)

    def remove(self, session_id: str) -> None:
        session = self.sessions.pop(session_id, None)
        if session:
            self.by_token.pop(session.token, None)

    def list(self) -> list[ParticipantSession]:
        return sorted(self.sessions.values(), key=lambda item: item.created_at, reverse=True)
