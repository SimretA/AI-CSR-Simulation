"""Deployment wiring: environment-driven CORS, static frontend serving with client-route fallback, and settings parsing."""

import pytest
from fastapi.testclient import TestClient
from csat_backend.app import create_app
from csat_backend.settings import Settings, load_settings


@pytest.fixture
def dist(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>CSAT</title><div id=root></div>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log('bundle')", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("not served outside dist is fine; inside dist is public", encoding="utf-8")
    return tmp_path


def test_static_frontend_and_client_routes_are_served_beside_the_api(dist):
    with TestClient(create_app(settings=Settings(static_dir=dist))) as client:
        assert client.get("/api/health").status_code == 200
        home = client.get("/")
        assert home.status_code == 200 and "id=root" in home.text and home.headers["content-type"].startswith("text/html")
        participant = client.get("/participant")
        assert participant.status_code == 200 and participant.text == home.text
        assert client.get("/participant/").text == home.text
        assert client.get("/?view=participant").text == home.text
        asset = client.get("/assets/app.js")
        assert asset.status_code == 200 and "bundle" in asset.text
        unknown_api = client.get("/api/nope")
        assert unknown_api.status_code == 404 and unknown_api.json()["detail"] == "Unknown API route."
        # Directory traversal outside the build directory falls back to the app shell rather than a file.
        escape = client.get("/..%2F..%2Fpyproject.toml")
        assert escape.status_code == 200 and "id=root" in escape.text


def test_without_static_dir_the_api_stays_api_only():
    with TestClient(create_app(settings=Settings())) as client:
        assert client.get("/").status_code == 404
        assert client.get("/api/health").status_code == 200


def test_cors_headers_only_for_configured_origins():
    allowed = "https://csat-frontend.onrender.com"
    with TestClient(create_app(settings=Settings(cors_origins=(allowed,)))) as client:
        preflight = client.options("/api/compile", headers={"Origin": allowed, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == allowed
        response = client.get("/api/health", headers={"Origin": allowed})
        assert response.headers["access-control-allow-origin"] == allowed
        other = client.get("/api/health", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in other.headers
    with TestClient(create_app(settings=Settings())) as client:
        assert "access-control-allow-origin" not in client.get("/api/health", headers={"Origin": allowed}).headers


def test_deployment_settings_come_from_process_environment(tmp_path, monkeypatch, dist):
    env = tmp_path / "empty.env"
    env.write_text("", encoding="utf-8")
    for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "CSAT_CORS_ORIGINS", "CSAT_STATIC_DIR"):
        monkeypatch.delenv(name, raising=False)
    assert load_settings(env_path=env).cors_origins == ()
    assert load_settings(env_path=env).static_dir is None
    monkeypatch.setenv("CSAT_CORS_ORIGINS", " https://a.example , https://b.example ")
    monkeypatch.setenv("CSAT_STATIC_DIR", str(dist))
    settings = load_settings(env_path=env)
    assert settings.cors_origins == ("https://a.example", "https://b.example")
    assert settings.static_dir == dist.resolve()
    monkeypatch.setenv("CSAT_STATIC_DIR", str(tmp_path / "missing"))
    with pytest.raises(ValueError):
        load_settings(env_path=env)
    monkeypatch.setenv("CSAT_STATIC_DIR", str(dist))
    monkeypatch.setenv("CSAT_CORS_ORIGINS", "frontend.onrender.com")
    with pytest.raises(ValueError):
        load_settings(env_path=env)


def test_health_response_never_includes_credentials(dist):
    with TestClient(create_app(settings=Settings(api_key="sk-test-only-secret", model="m", static_dir=dist))) as client:
        assert "sk-test-only-secret" not in client.get("/api/health").text
        assert "sk-test-only-secret" not in client.get("/").text
