"""Replaceable provider boundary. This module never logs prompts or credentials."""

from dataclasses import dataclass
from typing import Protocol

from openai import APIError, APITimeoutError, AsyncOpenAI

from .models import HistoryMessage
from .settings import Settings


@dataclass(frozen=True)
class ProviderResult:
    text: str
    actual_model: str | None
    # Token counts reported by the provider (input, output, reasoning, cached, total). Recorded by the verification
    # harness only; never returned by the chat API.
    usage: dict[str, int] | None = None


def _usage(response) -> dict[str, int] | None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return None

    def count(owner, name: str) -> int:
        value = getattr(owner, name, None) if owner is not None else None
        return value if isinstance(value, int) else 0

    return {
        "input_tokens": count(usage, "input_tokens"), "output_tokens": count(usage, "output_tokens"),
        "total_tokens": count(usage, "total_tokens"),
        "cached_input_tokens": count(getattr(usage, "input_tokens_details", None), "cached_tokens"),
        "reasoning_tokens": count(getattr(usage, "output_tokens_details", None), "reasoning_tokens"),
    }


class ProviderFailure(Exception):
    pass


class ProviderTimeout(Exception):
    pass


class ModelProvider(Protocol):
    # directive is passed only when a turn needs one, so providers that do not accept it keep working otherwise.
    async def generate(
        self, *, model: str, instructions: str, history: list[HistoryMessage], message: str, directive: str | None = None
    ) -> ProviderResult: ...


class OpenAIResponsesAdapter:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def generate(
        self, *, model: str, instructions: str, history: list[HistoryMessage], message: str, directive: str | None = None
    ) -> ProviderResult:
        inputs = [{"role": item.role, "content": item.content} for item in history]
        if directive:
            # Placed next to the latest customer message; a rule at the end of the long instructions was ignored.
            inputs.append({"role": "developer", "content": directive})
        inputs.append({"role": "user", "content": message})
        try:
            async with AsyncOpenAI(
                api_key=self.settings.api_key,
                max_retries=0,
                timeout=self.settings.timeout_seconds,
            ) as client:
                response = await client.responses.create(
                    model=model,
                    instructions=instructions,
                    input=inputs,
                    store=False,
                    stream=False,
                    truncation="disabled",
                    max_output_tokens=self.settings.max_output_tokens,
                )
        except APITimeoutError:
            raise ProviderTimeout() from None
        except APIError as exc:
            # Keep the OpenAI status/code/message so Render logs and the chat terminal can show why the call failed.
            code = getattr(exc, "code", None) or getattr(exc, "type", None)
            status = getattr(exc, "status_code", None)
            parts = [exc.__class__.__name__]
            if status is not None:
                parts.append(f"status={status}")
            if code:
                parts.append(f"code={code}")
            parts.append(str(exc))
            raise ProviderFailure("; ".join(parts)) from None

        if response.status != "completed" or not response.output_text or not response.output_text.strip():
            raise ProviderFailure(
                f"Provider returned status={response.status!r} with empty or missing output_text"
            )
        return ProviderResult(text=response.output_text, actual_model=response.model or None, usage=_usage(response))
