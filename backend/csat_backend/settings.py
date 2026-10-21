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

    def __post_init__(self):
        if not math.isfinite(self.timeout_seconds) or not 1 <= self.timeout_seconds <= 120:
            raise ValueError("OPENAI_TIMEOUT_SECONDS must be between 1 and 120.")
        if not 16 <= self.max_output_tokens <= 8192:
            raise ValueError("OPENAI_MAX_OUTPUT_TOKENS must be between 16 and 8192.")

    @property
    def configured(self) -> bool:
        return bool(self.api_key.strip() and self.model.strip())


def load_settings(*, env_path: Path | None = None) -> Settings:
    values = dotenv_values(env_path or BACKEND_ROOT / ".env", interpolate=False)

    def setting(name: str, default: str) -> str:
        return (os.environ.get(name, values.get(name) or default)).strip()

    try:
        return Settings(
            api_key=setting("OPENAI_API_KEY", ""),
            model=setting("OPENAI_MODEL", ""),
            timeout_seconds=float(setting("OPENAI_TIMEOUT_SECONDS", "45")),
            max_output_tokens=int(setting("OPENAI_MAX_OUTPUT_TOKENS", "2048")),
        )
    except (TypeError, ValueError):
        raise ValueError("Invalid backend model settings. Check timeout and output token limits in backend/.env.") from None
