"""Researcher access protection: server-enforced session cookies, login throttling, fail-closed settings."""

import pytest
from fastapi.testclient import TestClient
from csat_backend.app import create_app
from csat_backend.security import COOKIE_NAME, sign_session, verify_session
from csat_backend.settings import Settings, load_settings
from test_api import FakeProvider, chat_body

# Chat requests are answered only for a lookup-gated configuration.
pytestmark = pytest.mark.usefixtures("lookup_gated")

PASSWORD = "correct-horse-battery-staple-2026"
PROTECTED_GETS = ["/api/health", "/api/defaults", "/api/limits", "/api/participant-sessions"]


def protected_app(provider=None, **overrides):
    settings = Settings(api_key="test-key", model="fixture-requested", researcher_password=PASSWORD, session_secret="unit-test-secret", **overrides)
    return create_app(settings=settings, provider=provider)


def test_without_password_everything_stays_open_for_local_development(configuration):
    with TestClient(create_app(settings=Settings())) as client:
        assert client.get("/api/auth/session").json() == {"authRequired": False, "role": "researcher"}
        assert client.get("/api/defaults").status_code == 200
        assert client.post("/api/compile", json=configuration).status_code == 200
        assert client.post("/api/auth/login", json={"password": "anything"}).json()["role"] == "researcher"


def test_protected_endpoints_reject_anonymous_requests_before_any_provider_call(configuration):
    provider = FakeProvider()
    with TestClient(protected_app(provider)) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        assert client.get("/api/auth/session").json() == {"authRequired": True, "role": None}
        for path in PROTECTED_GETS:
            response = client.get(path)
            assert response.status_code == 401, path
            assert response.json() == {"detail": "Researcher sign-in required."}
        assert client.post("/api/compile", json=configuration).status_code == 401
        assert client.post("/api/validate-import", json={"schemaVersion": 1, "configurations": [], "conversations": []}).status_code == 401
        assert client.post("/api/participant-sessions", json={"configuration": configuration}).status_code == 401
        body = chat_body(configuration, {"fingerprint": "0" * 64})
        assert client.post("/api/chat", json=body).status_code == 401
    assert provider.calls == []


def test_login_sets_httponly_cookie_and_unlocks_researcher_endpoints(configuration):
    provider = FakeProvider()
    with TestClient(protected_app(provider)) as client:
        wrong = client.post("/api/auth/login", json={"password": "wrong-password-value"})
        assert wrong.status_code == 401 and COOKIE_NAME not in wrong.cookies
        ok = client.post("/api/auth/login", json={"password": PASSWORD})
        assert ok.status_code == 200 and ok.json() == {"authRequired": True, "role": "researcher"}
        cookie_header = ok.headers["set-cookie"].lower()
        assert "httponly" in cookie_header and "samesite=lax" in cookie_header and "path=/" in cookie_header
        assert "secure" not in cookie_header  # plain http test client; auto mode
        assert "no-store" in ok.headers["cache-control"]
        assert client.get("/api/auth/session").json()["role"] == "researcher"
        assert client.get("/api/health").status_code == 200
        compiled = client.post("/api/compile", json=configuration).json()
        assert client.post("/api/chat", json=chat_body(configuration, compiled)).status_code == 200
        assert len(provider.calls) == 1
        out = client.post("/api/auth/logout")
        assert out.json() == {"authRequired": True, "role": None}
        assert client.get("/api/health").status_code == 401


def test_secure_flag_follows_scheme_or_override():
    with TestClient(protected_app(), base_url="https://demo.example") as client:
        assert "secure" in client.post("/api/auth/login", json={"password": PASSWORD}).headers["set-cookie"].lower()
    with TestClient(protected_app(cookie_secure="always")) as client:
        assert "secure" in client.post("/api/auth/login", json={"password": PASSWORD}).headers["set-cookie"].lower()
    with TestClient(protected_app(cookie_secure="never"), base_url="https://demo.example") as client:
        assert "secure" not in client.post("/api/auth/login", json={"password": PASSWORD}).headers["set-cookie"].lower()


def test_tampered_forged_and_expired_cookies_are_rejected():
    settings = Settings(researcher_password=PASSWORD, session_secret="unit-test-secret", session_hours=1)
    token = sign_session(settings, now=1_000_000)
    assert verify_session(settings, token, now=1_000_000 + 3599) == "researcher"
    assert verify_session(settings, token, now=1_000_000 + 3600) is None
    payload, _, signature = token.partition(".")
    assert verify_session(settings, payload + "." + signature[:-2] + "xx", now=1_000_000) is None
    assert verify_session(settings, "garbage", now=1_000_000) is None
    other = Settings(researcher_password=PASSWORD, session_secret="another-secret")
    assert verify_session(other, token, now=1_000_000) is None
    with TestClient(create_app(settings=settings)) as client:
        client.cookies.set(COOKIE_NAME, token[:-3] + "abc")
        assert client.get("/api/health").status_code == 401


def test_failed_logins_are_throttled_without_blocking_correct_password_forever():
    with TestClient(protected_app(login_attempts_per_minute=3)) as client:
        for _ in range(3):
            assert client.post("/api/auth/login", json={"password": "nope-nope-nope-nope"}).status_code == 401
        throttled = client.post("/api/auth/login", json={"password": PASSWORD})
        assert throttled.status_code == 429 and "Retry-After" in throttled.headers
        assert COOKIE_NAME not in throttled.cookies


def test_password_is_never_echoed(configuration):
    with TestClient(protected_app()) as client:
        for response in (client.post("/api/auth/login", json={"password": "bad"}), client.get("/api/health"), client.post("/api/auth/login", json={"password": PASSWORD})):
            assert PASSWORD not in response.text and "unit-test-secret" not in response.text


@pytest.mark.parametrize("kwargs", [
    {"require_auth": True},
    {"researcher_password": "short"},
    {"researcher_password": PASSWORD, "cookie_secure": "sometimes"},
    {"researcher_password": PASSWORD, "session_hours": 0},
])
def test_unsafe_or_incomplete_auth_settings_fail_closed(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs)


def test_settings_load_auth_from_environment(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("", encoding="utf-8")
    for name in ("CSAT_RESEARCHER_PASSWORD", "CSAT_SESSION_SECRET", "CSAT_REQUIRE_AUTH", "CSAT_CHAT_PER_MINUTE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CSAT_REQUIRE_AUTH", "true")
    with pytest.raises(ValueError):
        load_settings(env_path=env)
    monkeypatch.setenv("CSAT_RESEARCHER_PASSWORD", PASSWORD)
    monkeypatch.setenv("CSAT_CHAT_PER_MINUTE", "5")
    settings = load_settings(env_path=env)
    assert settings.auth_enabled and settings.require_auth and settings.chat_per_minute == 5
    assert settings.session_secret  # generated when not supplied
    assert PASSWORD not in repr(settings) and settings.session_secret not in repr(settings)
