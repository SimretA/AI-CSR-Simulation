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


def test_default_env_discovery_ignores_launch_directory(tmp_path, monkeypatch):
    from csat_backend import settings as settings_module
    backend_root = tmp_path / "checkout" / "backend"
    backend_root.mkdir(parents=True)
    (backend_root / ".env").write_text(
        "OPENAI_API_KEY=test-only-backend-key\nOPENAI_MODEL=gpt-5.6-terra\n"
        "OPENAI_MAX_OUTPUT_TOKENS=2048\nOPENAI_TIMEOUT_SECONDS=45\n", encoding="utf-8")
    unrelated = tmp_path / "unrelated-launch-directory"
    unrelated.mkdir()
    (unrelated / ".env").write_text("OPENAI_API_KEY=wrong-key\nOPENAI_MODEL=wrong-model\n", encoding="utf-8")
    monkeypatch.setattr(settings_module, "BACKEND_ROOT", backend_root)
    for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_MAX_OUTPUT_TOKENS", "OPENAI_TIMEOUT_SECONDS", "CSAT_DEPLOYMENT", "CSAT_DEMO_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(unrelated)
    loaded = load_settings()
    assert loaded.api_key == "test-only-backend-key"
    assert loaded.model == "gpt-5.6-terra"
    assert loaded.max_output_tokens == 2048
    assert loaded.timeout_seconds == 45
    assert loaded.configured
    # A blank explicit override remains an error state, not a fallback to a key.
    monkeypatch.setenv("OPENAI_API_KEY", "")
    assert not load_settings().configured
