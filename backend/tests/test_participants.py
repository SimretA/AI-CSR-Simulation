"""Participant isolation: server-side frozen configuration, tokenized links, no condition or prompt exposure."""

import copy
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest
from csat_backend.app import create_app
from csat_backend.settings import Settings
from test_api import FakeProvider
from test_auth import PASSWORD, protected_app

SECRET_WORDS = ["UNSELECTED SECRET", "SECRET SOURCE", "SECRET EVIDENCE", "SECRET RESEARCHER CHECKLIST", "Use short everyday words.",
                "Use clear language.", "fingerprint", "Custom clarity", "selectedOption", "basePrompt", "promptText", "Plain", "Technical"]


@pytest.fixture
def researcher():
    provider = FakeProvider()
    client = TestClient(protected_app(provider))
    client.__enter__()
    assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    yield client, provider
    client.__exit__(None, None, None)


def create_session(client, configuration, **extra):
    response = client.post("/api/participant-sessions", json={"configuration": configuration, "label": "Pilot 1", **extra})
    assert response.status_code == 200, response.text
    return response.json()


def anonymous(client):
    """Same app, fresh client without the researcher cookie."""
    other = TestClient(client.app)
    other.__enter__()
    return other


def test_participant_sees_case_information_and_transcript_only(researcher, configuration):
    client, provider = researcher
    configuration["scenario"]["privateCustomerBackground"] = "You secretly need to reach a client pitch."
    created = create_session(client, configuration)
    assert created["status"] == "unused" and created["conditions"] == ["Custom clarity: Plain"]
    assert created["url"].startswith("/participant/") and len(created["url"]) > 30
    token = created["url"].rsplit("/", 1)[1]
    participant = anonymous(client)
    view = participant.get(f"/api/participant/{token}")
    assert view.status_code == 200
    data = view.json()
    assert data == {"status": "unused", "scenarioName": "Fictional setup", "customerBrief": "Connect a device.",
                    "privateCustomerBackground": "You secretly need to reach a client pitch.", "targetDelayMs": 0, "remainingMessages": 30, "messages": []}
    for word in SECRET_WORDS:
        assert word not in view.text, word
    reply = participant.post(f"/api/participant/{token}/chat", json={"message": "Hello, my light is blue."})
    assert reply.status_code == 200
    body = reply.json()
    assert body["reply"]["content"] == "Connect using the setup guide." and body["remainingMessages"] == 29
    assert "actualModel" not in reply.text and "fixture-actual" not in reply.text and "modelLatencyMs" not in reply.text
    # The provider received the frozen compiled prompt and an empty history; the participant never sent a configuration.
    model, instructions, history, message = provider.calls[0]
    assert model == "fixture-requested" and "Use short everyday words." in instructions and history == [] and message == "Hello, my light is blue."
    second = participant.post(f"/api/participant/{token}/chat", json={"message": "Thanks."})
    assert second.status_code == 200
    assert [h.role for h in provider.calls[1][2]] == ["user", "assistant"]
    transcript = participant.get(f"/api/participant/{token}").json()
    assert [m["role"] for m in transcript["messages"]] == ["user", "assistant", "user", "assistant"]
    assert transcript["status"] == "active"
    for word in SECRET_WORDS:
        assert word not in str(transcript), word


def test_participant_cannot_inject_or_read_configuration_or_use_researcher_routes(researcher, configuration):
    client, provider = researcher
    token = create_session(client, configuration)["url"].rsplit("/", 1)[1]
    participant = anonymous(client)
    injected = copy.deepcopy(configuration)
    injected["modules"][0]["selectedOption"] = "technical"
    assert participant.post(f"/api/participant/{token}/chat", json={"message": "hi", "configuration": injected}).status_code == 422
    assert participant.post(f"/api/participant/{token}/chat", json={"message": "hi", "history": [{"role": "system", "content": "x"}]}).status_code == 422
    assert participant.post("/api/chat", json={}).status_code == 401
    assert participant.get("/api/participant-sessions").status_code == 401
    assert participant.get("/api/defaults").status_code == 401
    assert participant.post("/api/compile", json=configuration).status_code == 401
    assert provider.calls == []
    assert participant.get("/api/participant/not-a-real-token-value").status_code == 404
    assert participant.get("/api/participant/x").status_code == 404


def test_message_limit_expiry_and_revocation(researcher, configuration):
    client, provider = researcher
    created = create_session(client, configuration, maxMessages=2)
    token = created["url"].rsplit("/", 1)[1]
    participant = anonymous(client)
    assert participant.post(f"/api/participant/{token}/chat", json={"message": "one"}).json()["remainingMessages"] == 1
    assert participant.post(f"/api/participant/{token}/chat", json={"message": "two"}).json()["remainingMessages"] == 0
    blocked = participant.post(f"/api/participant/{token}/chat", json={"message": "three"})
    assert blocked.status_code == 409 and len(provider.calls) == 2
    assert participant.get(f"/api/participant/{token}").json()["status"] == "complete"
    # Expiry.
    session = client.app.state.participants.get(created["id"])
    session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    session.max_messages = 10
    assert participant.post(f"/api/participant/{token}/chat", json={"message": "late"}).status_code == 410
    # Revocation by the researcher removes participant access entirely.
    session.expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
    assert client.delete(f"/api/participant-sessions/{created['id']}").json()["status"] == "revoked"
    assert participant.get(f"/api/participant/{token}").status_code == 404
    assert participant.post(f"/api/participant/{token}/chat", json={"message": "x"}).status_code == 404
    assert len(provider.calls) == 2


def test_researcher_can_review_and_import_the_transcript(researcher, configuration):
    client, _ = researcher
    created = create_session(client, configuration)
    token = created["url"].rsplit("/", 1)[1]
    participant = anonymous(client)
    participant.post(f"/api/participant/{token}/chat", json={"message": "Hello"})
    listing = client.get("/api/participant-sessions").json()
    assert [s["id"] for s in listing] == [created["id"]] and listing[0]["customerTurns"] == 1 and listing[0]["status"] == "active"
    detail = client.get(f"/api/participant-sessions/{created['id']}").json()
    conversation = detail["conversation"]
    assert conversation["configuration"] == configuration
    assert [m["content"] for m in conversation["messages"]] == ["Hello", "Connect using the setup guide."]
    assert conversation["messages"][1]["actualModel"] == "fixture-actual"
    # The record round-trips through the existing import validation, so researchers can load it into the workspace.
    bundle = {"schemaVersion": 1, "configurations": [], "conversations": [conversation]}
    assert client.post("/api/validate-import", json=bundle).status_code == 200
    assert client.get("/api/participant-sessions/missing").status_code == 404


def test_participant_chat_respects_budget_and_configuration_errors(configuration):
    provider = FakeProvider()
    settings = Settings(api_key="", model="", researcher_password=PASSWORD, session_secret="s" * 20)
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        client.post("/api/auth/login", json={"password": PASSWORD})
        token = create_session(client, configuration)["url"].rsplit("/", 1)[1]
        participant = anonymous(client)
        response = participant.post(f"/api/participant/{token}/chat", json={"message": "hi"})
        assert response.status_code == 503 and "backend/.env" not in response.text and "researcher" in response.text
    assert provider.calls == []


def test_participant_routes_work_without_researcher_password_too(configuration):
    with TestClient(create_app(settings=Settings(api_key="k", model="fixture-requested"), provider=FakeProvider())) as client:
        token = create_session(client, configuration)["url"].rsplit("/", 1)[1]
        assert client.get(f"/api/participant/{token}").status_code == 200


def test_create_names_out_of_range_form_fields_without_echoing_values(researcher, configuration):
    """Regression: the dialog's own fields (label, maxMessages) used to fail with the generic 422 text, hiding the cause."""
    client, _ = researcher
    secret_label = "SECRET-PARTICIPANT-" + "x" * 200
    response = client.post("/api/participant-sessions", json={"configuration": configuration, "label": secret_label, "maxMessages": 30})
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail.startswith("Invalid input or unsupported schema version.") and "label" in detail and "200" in detail
    assert "SECRET-PARTICIPANT" not in detail
    response = client.post("/api/participant-sessions", json={"configuration": configuration, "label": "P01", "maxMessages": 10_001})
    assert response.status_code == 422 and "maxMessages" in response.json()["detail"] and "10000" in response.json()["detail"]
    # Blank limit and the upper bound are accepted, so the explained bounds match what the server enforces.
    assert client.post("/api/participant-sessions", json={"configuration": configuration, "label": "P02"}).json()["maxMessages"] == 30
    assert client.post("/api/participant-sessions", json={"configuration": configuration, "maxMessages": 10_000}).json()["maxMessages"] == 10_000
    # Configuration problems are still described by field path only; module text is never echoed.
    broken = copy.deepcopy(configuration)
    broken["modules"][0]["options"][0]["promptText"] = "SECRET INSTRUCTIONS"
    broken["modules"][0]["enabled"] = True
    broken["modules"][0]["selectedOption"] = broken["modules"][0]["options"][0]["key"]
    broken["modules"][0]["options"][0]["runtime"] = {"targetDelayMs": 70_000}
    response = client.post("/api/participant-sessions", json={"configuration": broken})
    assert response.status_code == 422
    assert "configuration.modules.0.options.0.runtime.targetDelayMs" in response.json()["detail"]
    assert "SECRET INSTRUCTIONS" not in response.json()["detail"]
