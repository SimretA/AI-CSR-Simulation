"""Explicit server-only settings; production refuses an unprotected deployment."""

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

BACKEND_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    api_key: str = field(default="", repr=False)
    model: str = ""
    timeout_seconds: float = 45
    max_output_tokens: int | None = None
    deployment: str = "local"
    demo_username: str = "researcher"
    demo_password: str = field(default="", repr=False)
    chat_per_minute: int = 6
    chat_per_day: int = 100
    max_concurrent: int = 2
    max_prompt_characters: int = 20_000
    max_history_characters: int = 20_000

    def __post_init__(self):
        if self.deployment not in {"local", "production"}:
            raise ValueError("CSAT_DEPLOYMENT must be local or production.")
        if self.max_output_tokens is None:
            object.__setattr__(self, "max_output_tokens", 512 if self.deployment == "production" else 2048)
        if not math.isfinite(self.timeout_seconds) or not 1 <= self.timeout_seconds <= 120:
            raise ValueError("OPENAI_TIMEOUT_SECONDS must be between 1 and 120.")
        if not 16 <= self.max_output_tokens <= 8192:
            raise ValueError("OPENAI_MAX_OUTPUT_TOKENS must be between 16 and 8192.")
        if self.deployment == "production" or self.demo_password:
            # A minimum length/diversity floor, not an entropy estimate: generate a random password.
            if not 24 <= len(self.demo_password) <= 256 or len(set(self.demo_password)) < 12:
                raise ValueError("Demo password must be a strong random password of 24 to 256 characters.")
            if not self.demo_username.strip() or ":" in self.demo_username or len(self.demo_username) > 100:
                raise ValueError("Demo username must be nonempty and contain no colon.")
        for value, maximum in ((self.chat_per_minute, 1000), (self.chat_per_day, 10000), (self.max_concurrent, 20),
                               (self.max_prompt_characters, 120000), (self.max_history_characters, 120000)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError("Demo request limits must be positive bounded integers.")

    @property
    def configured(self) -> bool:
        return bool(self.api_key.strip() and self.model.strip())


def load_settings(*, env_path: Path | None = None) -> Settings:
    values = dotenv_values(env_path or BACKEND_ROOT / ".env", interpolate=False)

    def setting(name: str, default: str) -> str:
        return (os.environ.get(name, values.get(name) or default)).strip()

    try:
        deployment = setting("CSAT_DEPLOYMENT", "local")
        return Settings(
            api_key=setting("OPENAI_API_KEY", ""), model=setting("OPENAI_MODEL", ""),
            timeout_seconds=float(setting("OPENAI_TIMEOUT_SECONDS", "45")),
            max_output_tokens=int(setting("OPENAI_MAX_OUTPUT_TOKENS", "512" if deployment == "production" else "2048")),
            deployment=deployment,
            demo_username=setting("CSAT_DEMO_USERNAME", "researcher"),
            demo_password=setting("CSAT_DEMO_PASSWORD", ""),
            chat_per_minute=int(setting("CSAT_CHAT_PER_MINUTE", "6")),
            chat_per_day=int(setting("CSAT_CHAT_PER_DAY", "100")),
            max_concurrent=int(setting("CSAT_MAX_CONCURRENT", "2")),
            max_prompt_characters=int(setting("CSAT_MAX_PROMPT_CHARACTERS", "20000")),
            max_history_characters=int(setting("CSAT_MAX_HISTORY_CHARACTERS", "20000")),
        )
    except (TypeError, ValueError):
        raise ValueError("Invalid backend settings. Check deployment credentials, model limits, and demo budgets.") from None
