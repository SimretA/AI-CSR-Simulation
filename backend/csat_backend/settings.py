"""Load only backend/.env and explicitly named process environment settings."""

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
    max_output_tokens: int = 2048
    # Deployment-only settings. Both are empty for the local launcher, which proxies /api through Vite.
    cors_origins: tuple[str, ...] = ()
    static_dir: Path | None = None

    def __post_init__(self):
        if not math.isfinite(self.timeout_seconds) or not 1 <= self.timeout_seconds <= 120:
            raise ValueError("OPENAI_TIMEOUT_SECONDS must be between 1 and 120.")
        if not 16 <= self.max_output_tokens <= 8192:
            raise ValueError("OPENAI_MAX_OUTPUT_TOKENS must be between 16 and 8192.")
        if any(not origin or origin.endswith("/") or "://" not in origin for origin in self.cors_origins):
            raise ValueError("CSAT_CORS_ORIGINS must list full origins such as https://example.onrender.com, separated by commas.")
        if self.static_dir is not None and not (self.static_dir / "index.html").is_file():
            raise ValueError("CSAT_STATIC_DIR must point to a built frontend directory containing index.html.")

    @property
    def configured(self) -> bool:
        return bool(self.api_key.strip() and self.model.strip())


def load_settings(*, env_path: Path | None = None) -> Settings:
    values = dotenv_values(env_path or BACKEND_ROOT / ".env", interpolate=False)

    def setting(name: str, default: str) -> str:
        return (os.environ.get(name, values.get(name) or default)).strip()

    static_dir = setting("CSAT_STATIC_DIR", "")
    try:
        return Settings(
            api_key=setting("OPENAI_API_KEY", ""),
            model=setting("OPENAI_MODEL", ""),
            timeout_seconds=float(setting("OPENAI_TIMEOUT_SECONDS", "45")),
            max_output_tokens=int(setting("OPENAI_MAX_OUTPUT_TOKENS", "2048")),
            cors_origins=tuple(origin.strip() for origin in setting("CSAT_CORS_ORIGINS", "").split(",") if origin.strip()),
            static_dir=Path(static_dir).resolve() if static_dir else None,
        )
    except (TypeError, ValueError):
        raise ValueError("Invalid backend model settings. Check timeout and output token limits in backend/.env.") from None
