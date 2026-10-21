import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import pytest
from csat_backend.provider import OpenAIResponsesAdapter, ProviderFailure
from csat_backend.models import HistoryMessage
from csat_backend.settings import Settings, load_settings


def test_responses_adapter_sets_privacy_timeout_and_no_paid_retry(monkeypatch):
    response = SimpleNamespace(output_text="A real mocked result", model="actual-id", status="completed")
    client = SimpleNamespace(responses=SimpleNamespace(create=AsyncMock(return_value=response)))
    manager = MagicMock()
    manager.__aenter__ = AsyncMock(return_value=client)
    manager.__aexit__ = AsyncMock(return_value=None)
    factory = MagicMock(return_value=manager)
    monkeypatch.setattr("csat_backend.provider.AsyncOpenAI", factory)
    settings = Settings(api_key="test-only-key", model="requested", timeout_seconds=12)
    result = asyncio.run(OpenAIResponsesAdapter(settings).generate(
        model="requested", instructions="Trusted compiled instructions",
        history=[HistoryMessage(role="user", content="Prior")], message="Current"))
    assert result.actual_model == "actual-id"
    assert factory.call_args.kwargs["max_retries"] == 0
    assert factory.call_args.kwargs["timeout"] == 12
    sent = client.responses.create.call_args.kwargs
    assert sent["store"] is False
    assert sent["stream"] is False
    assert sent["truncation"] == "disabled"
    assert sent["model"] == "requested"
    assert sent["instructions"] == "Trusted compiled instructions"
    assert sent["input"] == [{"role": "user", "content": "Prior"}, {"role": "user", "content": "Current"}]
    assert sent["max_output_tokens"] == 2048


def test_empty_or_incomplete_provider_output_is_not_presented_as_success(monkeypatch):
    client = SimpleNamespace(responses=SimpleNamespace(create=AsyncMock(
        return_value=SimpleNamespace(output_text="", model="actual-id", status="incomplete"))))
    manager = MagicMock()
    manager.__aenter__ = AsyncMock(return_value=client)
    manager.__aexit__ = AsyncMock(return_value=None)
    monkeypatch.setattr("csat_backend.provider.AsyncOpenAI", MagicMock(return_value=manager))
    with pytest.raises(ProviderFailure):
        asyncio.run(OpenAIResponsesAdapter(Settings(api_key="test", model="requested")).generate(
            model="requested", instructions="Instructions", history=[], message="Hello"))


def test_load_settings_reads_only_explicit_backend_env_file(tmp_path, monkeypatch):
    backend_env = tmp_path / ".env"
    backend_env.write_text("OPENAI_API_KEY=local-key\nOPENAI_MODEL=local-model\n", encoding="utf-8")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    settings = load_settings(env_path=backend_env)
    assert settings.api_key == "local-key"
    assert settings.model == "local-model"
    monkeypatch.setenv("OPENAI_MODEL", "process-model")
    assert load_settings(env_path=backend_env).model == "process-model"


def test_settings_reject_unbounded_timeout():
    with pytest.raises(ValueError):
        Settings(timeout_seconds=121)
