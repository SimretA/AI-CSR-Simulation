"""Load only backend/.env and explicitly named process environment settings."""

import math
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

BACKEND_ROOT = Path(__file__).resolve().parent.parent
MIN_PASSWORD_LENGTH = 16


@dataclass(frozen=True)
class Settings:
    api_key: str = field(default="", repr=False)
    model: str = ""
    timeout_seconds: float = 45
    max_output_tokens: int = 2048
    # Deployment-only settings. Both are empty for the local launcher, which proxies /api through Vite.
    cors_origins: tuple[str, ...] = ()
    static_dir: Path | None = None
    # Researcher access protection. Authentication is active whenever a password is set;
    # require_auth makes startup fail closed when the password is missing (set on Render).
    researcher_password: str = field(default="", repr=False)
    session_secret: str = field(default="", repr=False)
    require_auth: bool = False
    session_hours: float = 12
    cookie_secure: str = "auto"  # auto (https requests only), always, never
    login_attempts_per_minute: int = 10
    # Cost protection: rolling in-memory counters of admitted model calls (see limits.py).
    chat_per_minute: int = 20
    chat_per_day: int = 300
    chat_per_minute_per_client: int = 8
    max_concurrent: int = 2
    max_prompt_characters: int = 40_000
    # Participant sessions created by researchers (see participants.py).
    participant_max_messages: int = 30
    participant_hours: float = 24

    def __post_init__(self):
        if not math.isfinite(self.timeout_seconds) or not 1 <= self.timeout_seconds <= 120:
            raise ValueError("OPENAI_TIMEOUT_SECONDS must be between 1 and 120.")
        if not 16 <= self.max_output_tokens <= 8192:
            raise ValueError("OPENAI_MAX_OUTPUT_TOKENS must be between 16 and 8192.")
        if any(not origin or origin.endswith("/") or "://" not in origin for origin in self.cors_origins):
            raise ValueError("CSAT_CORS_ORIGINS must list full origins such as https://example.onrender.com, separated by commas.")
        if self.static_dir is not None and not (self.static_dir / "index.html").is_file():
            raise ValueError("CSAT_STATIC_DIR must point to a built frontend directory containing index.html.")
        if self.require_auth and not self.researcher_password:
            raise ValueError("CSAT_REQUIRE_AUTH is set but CSAT_RESEARCHER_PASSWORD is empty. Refusing to start unprotected.")
        if self.researcher_password and len(self.researcher_password) < MIN_PASSWORD_LENGTH:
            raise ValueError(f"CSAT_RESEARCHER_PASSWORD must be at least {MIN_PASSWORD_LENGTH} characters; generate a random one.")
        if self.researcher_password and not self.session_secret:
            # Sessions then expire on every restart; acceptable for a research demo, documented in docs/deployment.md.
            object.__setattr__(self, "session_secret", secrets.token_urlsafe(32))
        if self.cookie_secure not in {"auto", "always", "never"}:
            raise ValueError("CSAT_COOKIE_SECURE must be auto, always or never.")
        if not math.isfinite(self.session_hours) or not 0.1 <= self.session_hours <= 24 * 30:
            raise ValueError("CSAT_SESSION_HOURS must be between 0.1 and 720.")
        if not math.isfinite(self.participant_hours) or not 0.1 <= self.participant_hours <= 24 * 30:
            raise ValueError("CSAT_PARTICIPANT_HOURS must be between 0.1 and 720.")
        for value, maximum in ((self.chat_per_minute, 10_000), (self.chat_per_day, 100_000), (self.chat_per_minute_per_client, 10_000),
                               (self.max_concurrent, 50), (self.max_prompt_characters, 1_000_000), (self.participant_max_messages, 10_000),
                               (self.login_attempts_per_minute, 1000)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError("Request limits must be positive bounded integers.")

    @property
    def configured(self) -> bool:
        return bool(self.api_key.strip() and self.model.strip())

    @property
    def auth_enabled(self) -> bool:
        return bool(self.researcher_password)


def load_settings(*, env_path: Path | None = None) -> Settings:
    values = dotenv_values(env_path or BACKEND_ROOT / ".env", interpolate=False)

    def setting(name: str, default: str) -> str:
        return (os.environ.get(name, values.get(name) or default)).strip()

    def flag(name: str) -> bool:
        return setting(name, "false").lower() in {"1", "true", "yes", "on"}

    static_dir = setting("CSAT_STATIC_DIR", "")
    try:
        return Settings(
            api_key=setting("OPENAI_API_KEY", ""),
            model=setting("OPENAI_MODEL", ""),
            timeout_seconds=float(setting("OPENAI_TIMEOUT_SECONDS", "45")),
            max_output_tokens=int(setting("OPENAI_MAX_OUTPUT_TOKENS", "2048")),
            cors_origins=tuple(origin.strip() for origin in setting("CSAT_CORS_ORIGINS", "").split(",") if origin.strip()),
            static_dir=Path(static_dir).resolve() if static_dir else None,
            researcher_password=setting("CSAT_RESEARCHER_PASSWORD", ""),
            session_secret=setting("CSAT_SESSION_SECRET", ""),
            require_auth=flag("CSAT_REQUIRE_AUTH"),
            session_hours=float(setting("CSAT_SESSION_HOURS", "12")),
            cookie_secure=setting("CSAT_COOKIE_SECURE", "auto").lower(),
            login_attempts_per_minute=int(setting("CSAT_LOGIN_ATTEMPTS_PER_MINUTE", "10")),
            chat_per_minute=int(setting("CSAT_CHAT_PER_MINUTE", "20")),
            chat_per_day=int(setting("CSAT_CHAT_PER_DAY", "300")),
            chat_per_minute_per_client=int(setting("CSAT_CHAT_PER_MINUTE_PER_CLIENT", "8")),
            max_concurrent=int(setting("CSAT_MAX_CONCURRENT", "2")),
            max_prompt_characters=int(setting("CSAT_MAX_PROMPT_CHARACTERS", "40000")),
            participant_max_messages=int(setting("CSAT_PARTICIPANT_MAX_MESSAGES", "30")),
            participant_hours=float(setting("CSAT_PARTICIPANT_HOURS", "24")),
        )
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid backend settings: {error}") from None
