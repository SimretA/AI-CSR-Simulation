"""Cost protection for paid model calls: rolling in-memory admission counters.

Limitations (documented in docs/deployment.md): counters live in one process. They reset on restart,
redeploy or free-instance sleep, and are not shared between instances or workers. Run one instance with
one worker. Every admitted attempt counts, including provider failures, so retries are not free.
"""

from __future__ import annotations

import math
from collections import deque
from time import monotonic

from fastapi import HTTPException

from .settings import Settings

MINUTE = 60
DAY = 86_400


class ChatBudget:
    def __init__(self, settings: Settings, *, clock=monotonic):
        self.settings = settings
        self.clock = clock
        self.minute: deque[float] = deque()
        self.day: deque[float] = deque()
        self.clients: dict[str, deque[float]] = {}
        self.active = 0
        self.admitted_total = 0

    @staticmethod
    def _prune(entries: deque[float], now: float, window: float) -> None:
        while entries and entries[0] <= now - window:
            entries.popleft()

    def acquire(self, client_key: str) -> None:
        """Admit one model call or raise HTTP 429 with Retry-After. Never awaits, so admission is atomic."""
        now = self.clock()
        self._prune(self.minute, now, MINUTE)
        self._prune(self.day, now, DAY)
        client = self.clients.setdefault(client_key, deque())
        self._prune(client, now, MINUTE)
        if len(self.clients) > 10_000:  # Bound memory from many distinct keys.
            for key in [key for key, entries in self.clients.items() if not entries]:
                del self.clients[key]
        checks = (
            (client, self.settings.chat_per_minute_per_client, MINUTE, "You are sending messages too quickly. Wait a moment and try again."),
            (self.minute, self.settings.chat_per_minute, MINUTE, "The shared request budget for this minute is used up. Try again shortly."),
            (self.day, self.settings.chat_per_day, DAY, "The shared daily request budget is used up. Ask the researcher to raise the limit or try tomorrow."),
        )
        for entries, limit, window, detail in checks:
            if len(entries) >= limit:
                retry = max(1, math.ceil(entries[0] + window - now))
                raise HTTPException(status_code=429, detail=detail, headers={"Retry-After": str(retry)})
        if self.active >= self.settings.max_concurrent:
            raise HTTPException(status_code=429, detail="Too many replies are being generated right now. Try again in a few seconds.", headers={"Retry-After": "5"})
        self.minute.append(now)
        self.day.append(now)
        client.append(now)
        self.active += 1
        self.admitted_total += 1

    def release(self) -> None:
        self.active = max(0, self.active - 1)

    def snapshot(self) -> dict[str, int]:
        now = self.clock()
        self._prune(self.minute, now, MINUTE)
        self._prune(self.day, now, DAY)
        return {"minute": len(self.minute), "day": len(self.day), "active": self.active, "admittedTotal": self.admitted_total,
                "perMinute": self.settings.chat_per_minute, "perDay": self.settings.chat_per_day, "maxConcurrent": self.settings.max_concurrent}
