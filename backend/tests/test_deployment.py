import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from csat_backend.app import create_app
from csat_backend.settings import load_settings
from csat_backend.provider import ProviderResult

PASSWORD = "Example-random-test-password-9382!"
AUTH = ("researcher", PASSWORD)


class Provider:
    def __init__(self):
        self.calls = 0
        self.error = None
        self.entered = None
        self.release = None

    async def generate(self, **kwargs):
        self.calls += 1
        if self.entered is not None:
            self.entered.set()
            await self.release.wait()
        if self.error:
            raise self.error
        return ProviderResult(text="Fixture reply", actual_model="fixture-model")


def settings_for(tmp_path, monkeypatch, **overrides):
    values = {
        "OPENAI_API_KEY": "test-only-key", "OPENAI_MODEL": "fixture-model",
        "CSAT_DEPLOYMENT": "production", "CSAT_DEMO_USERNAME": AUTH[0],
        "CSAT_DEMO_PASSWORD": PASSWORD,
    }
    values.update(overrides)
    for key in list(values) + ["OPENAI_MAX_OUTPUT_TOKENS"]:
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / "settings.env"
    path.write_text("\n".join(f"{key}={value}" for key, value in values.items()), encoding="utf-8")
    return load_settings(env_path=path)


def body_for(client, configuration):
    compilation = client.post("/api/compile", json=configuration, auth=AUTH)
    assert compilation.status_code == 200
    return {"configuration": configuration, "history": [], "message": "Help",
            "sessionId": "session", "requestId": "request", "requestedModel": "fixture-model",
            "fingerprint": compilation.json()["fingerprint"]}


@pytest.mark.parametrize("password", ["", "short", "a" * 24, "change-me-change-me-change-me"])
def test_production_refuses_missing_or_weak_gate(tmp_path, monkeypatch, password):
    with pytest.raises(ValueError, match="settings"):
        settings_for(tmp_path, monkeypatch, CSAT_DEMO_PASSWORD=password)


def test_production_defaults_to_small_output_budget(tmp_path, monkeypatch):
    assert settings_for(tmp_path, monkeypatch).max_output_tokens == 512


@pytest.mark.parametrize("path", ["/", "/assets/app.js", "/docs", "/openapi.json", "/redoc", "/api/health", "/api/defaults"])
def test_gate_covers_site_docs_and_api(tmp_path, monkeypatch, path):
    with TestClient(create_app(settings=settings_for(tmp_path, monkeypatch), provider=Provider())) as client:
        response = client.get(path)
        assert response.status_code == 401
        assert response.headers["www-authenticate"].startswith("Basic ")
        assert PASSWORD not in response.text
        assert client.get("/healthz").json() == {"status": "ok"}
        assert client.get("/api/health", auth=AUTH).status_code == 200


@pytest.mark.parametrize("authorization", [None, "Basic invalid", "Bearer abc", "Basic cmVzZWFyY2hlcjp3cm9uZw=="])
def test_unauthorized_chat_never_reaches_provider(tmp_path, monkeypatch, configuration, authorization):
    provider = Provider()
    with TestClient(create_app(settings=settings_for(tmp_path, monkeypatch), provider=provider)) as client:
        body = body_for(client, configuration)
        headers = {"Authorization": authorization} if authorization else {}
        assert client.post("/api/chat", json=body, headers=headers).status_code == 401
    assert provider.calls == 0


@pytest.mark.parametrize("budget", ["CSAT_CHAT_PER_MINUTE", "CSAT_CHAT_PER_DAY"])
def test_shared_budget_cannot_be_bypassed_by_ip_headers(tmp_path, monkeypatch, configuration, budget):
    provider = Provider()
    with TestClient(create_app(settings=settings_for(tmp_path, monkeypatch, **{budget: "1"}), provider=provider)) as client:
        body = body_for(client, configuration)
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 200
        blocked = client.post("/api/chat", json=body, auth=AUTH, headers={"X-Forwarded-For": "203.0.113.77"})
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) > 0
    assert provider.calls == 1


def test_budget_also_applies_with_password_in_local_mode(tmp_path, monkeypatch, configuration):
    provider = Provider()
    settings = settings_for(tmp_path, monkeypatch, CSAT_DEPLOYMENT="local", CSAT_CHAT_PER_MINUTE="1")
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        body = body_for(client, configuration)
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 200
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 429
    assert provider.calls == 1


@pytest.mark.parametrize("limit", ["prompt", "history"])
def test_deployed_input_budget_rejects_before_provider(tmp_path, monkeypatch, configuration, limit):
    provider = Provider()
    settings = settings_for(tmp_path, monkeypatch, CSAT_MAX_PROMPT_CHARACTERS="1000", CSAT_MAX_HISTORY_CHARACTERS="1000")
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        if limit == "prompt":
            configuration["basePrompt"] = "x" * 1001
            # Compile a frozen snapshot using the same local compiler; chat must check its budget independently.
            from csat_backend.compiler import compile_configuration
            from csat_backend.models import Configuration
            fingerprint = compile_configuration(Configuration.model_validate(configuration)).fingerprint
            body = {"configuration": configuration, "history": [], "message": "Help", "sessionId": "s", "requestId": "r", "requestedModel": "fixture-model", "fingerprint": fingerprint}
            assert client.post("/api/compile", json=configuration, auth=AUTH).status_code == 413
        else:
            body = body_for(client, configuration)
            body["history"] = [{"role": "user", "content": "x" * 1000}]
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 413
    assert provider.calls == 0


def test_capacity_released_after_provider_error_without_retry(tmp_path, monkeypatch, configuration):
    provider = Provider()
    provider.error = RuntimeError("SECRET provider details")
    settings = settings_for(tmp_path, monkeypatch, CSAT_MAX_CONCURRENT="1")
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        body = body_for(client, configuration)
        response = client.post("/api/chat", json=body, auth=AUTH)
        assert response.status_code == 502
        assert "SECRET" not in response.text
        provider.error = None
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 200
    assert provider.calls == 2


def test_concurrent_chat_rejected_before_provider(tmp_path, monkeypatch, configuration):
    provider = Provider()
    settings = settings_for(tmp_path, monkeypatch, CSAT_MAX_CONCURRENT="1")
    app = create_app(settings=settings, provider=provider)

    async def exercise():
        provider.entered = asyncio.Event()
        provider.release = asyncio.Event()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", auth=AUTH) as client:
            compilation = await client.post("/api/compile", json=configuration)
            body = {"configuration": configuration, "history": [], "message": "Help", "sessionId": "s", "requestId": "r", "requestedModel": "fixture-model", "fingerprint": compilation.json()["fingerprint"]}
            first = asyncio.create_task(client.post("/api/chat", json=body))
            try:
                await asyncio.wait_for(provider.entered.wait(), timeout=2)
                blocked = await asyncio.wait_for(client.post("/api/chat", json=body), timeout=2)
                assert blocked.status_code == 429
                assert provider.calls == 1
            finally:
                provider.release.set()
                assert (await first).status_code == 200

    asyncio.run(exercise())


def test_static_site_served_without_catching_api_errors(tmp_path, monkeypatch):
    import importlib
    app_module = importlib.import_module("csat_backend.app")
    backend = tmp_path / "backend"
    backend.mkdir()
    dist = tmp_path / "frontend" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<html>Demo site</html>", encoding="utf-8")
    (dist / "app.js").write_text("fixture", encoding="utf-8")
    monkeypatch.setattr(app_module, "BACKEND_ROOT", backend)
    with TestClient(create_app(settings=settings_for(tmp_path, monkeypatch), provider=Provider())) as client:
        assert "Demo site" in client.get("/", auth=AUTH).text
        assert client.get("/app.js", auth=AUTH).text == "fixture"
        missing = client.get("/api/missing", auth=AUTH)
        assert missing.status_code == 404
        assert missing.headers["content-type"].startswith("application/json")
        assert client.get("/api/chat", auth=AUTH).status_code == 405
        assert client.get("/healthz").json() == {"status": "ok"}


@pytest.mark.parametrize("budget,advance", [("CSAT_CHAT_PER_MINUTE", 60), ("CSAT_CHAT_PER_DAY", 86400)])
def test_failed_attempt_counts_until_rolling_window_expires(tmp_path, monkeypatch, configuration, budget, advance):
    import csat_backend.security as security
    now = [100.0]
    monkeypatch.setattr(security, "monotonic", lambda: now[0])
    provider = Provider()
    provider.error = RuntimeError("fixture failure")
    settings = settings_for(tmp_path, monkeypatch, **{budget: "1"})
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        body = body_for(client, configuration)
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 502
        provider.error = None
        now[0] += advance - 1
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 429
        now[0] += 1
        assert client.post("/api/chat", json=body, auth=AUTH).status_code == 200
    assert provider.calls == 2


def test_cancelled_request_releases_shared_capacity(tmp_path, monkeypatch, configuration):
    provider = Provider()
    settings = settings_for(tmp_path, monkeypatch, CSAT_MAX_CONCURRENT="1")
    app = create_app(settings=settings, provider=provider)

    async def exercise():
        provider.entered = asyncio.Event()
        provider.release = asyncio.Event()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", auth=AUTH) as client:
            compilation = await client.post("/api/compile", json=configuration)
            body = {"configuration": configuration, "history": [], "message": "Help", "sessionId": "s", "requestId": "r", "requestedModel": "fixture-model", "fingerprint": compilation.json()["fingerprint"]}
            first = asyncio.create_task(client.post("/api/chat", json=body))
            await asyncio.wait_for(provider.entered.wait(), timeout=2)
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            provider.release.set()
            assert (await client.post("/api/chat", json=body)).status_code == 200
        assert provider.calls == 2

    asyncio.run(exercise())

@pytest.mark.parametrize("headers", [{"Origin": "https://unrelated.example"}, {"Sec-Fetch-Site": "cross-site"}, {"Origin": "null"}])
def test_cross_site_authenticated_chat_rejected_before_provider(tmp_path, monkeypatch, configuration, headers):
    provider = Provider()
    with TestClient(create_app(settings=settings_for(tmp_path, monkeypatch), provider=provider)) as client:
        body = body_for(client, configuration)
        response = client.post("/api/chat", json=body, auth=AUTH, headers=headers)
        assert response.status_code == 403
        assert provider.calls == 0
        assert client.post("/api/chat", json=body, auth=AUTH, headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"}).status_code == 200
