import copy
from fastapi.testclient import TestClient
import pytest
from csat_backend.app import create_app
from csat_backend.settings import Settings
from csat_backend.provider import ProviderResult


class FakeProvider:
    def __init__(self, error=None):
        self.calls = []
        self.directives = []
        self.error = error

    async def generate(self, *, model, instructions, history, message, directive=None):
        # directive is the per-turn reminder the chat route adds for a scripted failure; None when the turn has none.
        self.calls.append((model, instructions, history, message))
        self.directives.append(directive)
        if self.error:
            raise self.error
        return ProviderResult(text="Connect using the setup guide.", actual_model="fixture-actual")


def client_for(provider=None, configured=True):
    settings = Settings(api_key="test-key" if configured else "", model="fixture-requested" if configured else "")
    return TestClient(create_app(settings=settings, provider=provider))


def chat_body(configuration, compilation):
    return {
        "configuration": configuration, "history": [{"role": "user", "content": "Earlier"}, {"role": "assistant", "content": "Earlier reply"}],
        "message": "Please help", "sessionId": "session-test", "requestId": "request-test",
        "requestedModel": "fixture-requested", "fingerprint": compilation["fingerprint"],
    }


def test_health_never_claims_provider_verification():
    with client_for(configured=False) as client:
        assert client.get("/api/health").json() == {"status": "ok", "configured": False, "apiKeyPresent": False, "requestedModel": None, "providerVerified": False}


@pytest.mark.usefixtures("lookup_gated")
def test_preview_chat_use_same_compiler(configuration):
    provider = FakeProvider()
    with client_for(provider) as client:
        compilation = client.post("/api/compile", json=configuration).json()
        response = client.post("/api/chat", json=chat_body(configuration, compilation))
    assert response.status_code == 200
    result = response.json()
    assert result["text"] == "Connect using the setup guide."
    assert result["fingerprint"] == compilation["fingerprint"]
    assert result["sessionId"] == "session-test"
    assert result["requestId"] == "request-test"
    assert result["actualModel"] == "fixture-actual"
    assert result["modelLatencyMs"] >= 0
    # The request is the preview section by section; the record section is sent without its lookup rule.
    instructions = provider.calls[0][1]
    for section in compilation["sections"]:
        if section["id"] != "scenario":
            assert f"=== {section['label']} ===\n{section['text']}" in instructions, section["id"]
    assert "The status light is blue." in instructions and "Match:" not in instructions and "Match: always" in compilation["prompt"]
    assert provider.calls[0][0] == "fixture-requested"
    assert len(provider.calls[0][2]) == 2


@pytest.mark.usefixtures("lookup_gated")
def test_missing_credentials_still_allows_compile(configuration):
    with client_for(configured=False) as client:
        compilation = client.post("/api/compile", json=configuration)
        assert compilation.status_code == 200
        body = chat_body(configuration, compilation.json())
        assert client.post("/api/chat", json=body).status_code == 503


@pytest.mark.parametrize("role", ["system", "developer", "tool"])
def test_injected_history_roles_rejected_and_input_not_echoed(configuration, role):
    provider = FakeProvider()
    with client_for(provider) as client:
        compilation = client.post("/api/compile", json=configuration).json()
        body = chat_body(configuration, compilation)
        body["history"] = [{"role": role, "content": "SECRET INJECTED INPUT"}]
        response = client.post("/api/chat", json=body)
    assert response.status_code == 422
    assert "SECRET" not in response.text
    assert provider.calls == []


@pytest.mark.parametrize("field,value", [("requestedModel", "changed-model"), ("requestedModel", None), ("fingerprint", "0" * 64)])
def test_frozen_model_and_fingerprint_mismatch_prevents_provider_call(configuration, field, value):
    provider = FakeProvider()
    with client_for(provider) as client:
        body = chat_body(configuration, client.post("/api/compile", json=configuration).json())
        body[field] = value
        response = client.post("/api/chat", json=body)
    assert response.status_code == 409
    assert not provider.calls


@pytest.mark.parametrize("error,status", [(RuntimeError("sk-abcSECRETKEY123 provider body"), 502), (TimeoutError("secret timeout detail"), 504)])
@pytest.mark.usefixtures("lookup_gated")
def test_provider_errors_are_sanitized_without_retry(configuration, error, status):
    provider = FakeProvider(error)
    with client_for(provider) as client:
        body = chat_body(configuration, client.post("/api/compile", json=configuration).json())
        response = client.post("/api/chat", json=body)
    assert response.status_code == status
    assert "sk-abc" not in response.text
    assert "SECRETKEY" not in response.text
    if status == 502:
        detail = response.json()["detail"]
        assert "The model request failed" in detail
        assert "RuntimeError" in detail
        assert "[redacted]" in detail
    else:
        assert "secret" not in response.text.lower()
    assert len(provider.calls) == 1


def test_history_limit_is_clear_and_never_truncates(configuration):
    provider = FakeProvider()
    with client_for(provider) as client:
        body = chat_body(configuration, client.post("/api/compile", json=configuration).json())
        body["history"] = [{"role": "user", "content": "x"}] * 101
        response = client.post("/api/chat", json=body)
    assert response.status_code == 413
    assert "new conversation" in response.json()["detail"]
    assert not provider.calls


def test_body_size_limit_applies_before_validation():
    with client_for() as client:
        response = client.post("/api/compile", content=b" " * (2 * 1024 * 1024 + 1), headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_validation_sanitizes_unknown_fields_and_malformed_json(configuration):
    with client_for() as client:
        configuration["secret-input"] = "DO NOT ECHO"
        response = client.post("/api/compile", json=configuration)
        malformed = client.post("/api/compile", content=b'{"secret-key":', headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert "DO NOT ECHO" not in response.text
    assert "secret-input" not in response.text
    assert malformed.status_code == 422
    assert "secret-key" not in malformed.text


def bundle_for(configuration, compilation):
    return {
        "schemaVersion": 1, "configurations": [configuration],
        "conversations": [{"id": "conv-test", "title": "Fixture", "createdAt": "2026-10-15T00:00:00Z",
            "configuration": copy.deepcopy(configuration), "compilation": compilation,
            "requestedModel": "fixture-requested", "messages": [{"id": "msg-test", "role": "user", "content": "Hello", "status": "complete"}]}],
    }


def test_import_validates_and_preserves_frozen_snapshots(configuration):
    with client_for() as client:
        compilation = client.post("/api/compile", json=configuration).json()
        bundle = bundle_for(configuration, compilation)
        response = client.post("/api/validate-import", json=bundle)
    assert response.status_code == 200
    assert response.json() == bundle


@pytest.mark.parametrize("field,value", [("prompt", "tampered"), ("fingerprint", "f"*64), ("sections", []), ("runtime", {"targetDelayMs": 42})])
def test_import_rejects_inconsistent_compilation(configuration, field, value):
    with client_for() as client:
        bundle = bundle_for(configuration, client.post("/api/compile", json=configuration).json())
        bundle["conversations"][0]["compilation"][field] = value
        response = client.post("/api/validate-import", json=bundle)
    assert response.status_code == 422


def test_import_rejects_duplicate_identifiers(configuration):
    with client_for() as client:
        bundle = bundle_for(configuration, client.post("/api/compile", json=configuration).json())
        bundle["conversations"].append(copy.deepcopy(bundle["conversations"][0]))
        assert client.post("/api/validate-import", json=bundle).status_code == 422


def test_defaults_are_valid_and_all_behavior_modules_start_disabled():
    with client_for() as client:
        response = client.get("/api/defaults")
    assert response.status_code == 200
    assert response.json()["configuration"]["schemaVersion"] == 1
    assert all(not module["enabled"] for module in response.json()["configuration"]["modules"])


def test_import_roundtrip_preserves_explicit_null_model_metadata(configuration):
    with client_for() as client:
        bundle = bundle_for(configuration, client.post("/api/compile", json=configuration).json())
        bundle["conversations"][0]["requestedModel"] = None
        bundle["conversations"][0]["messages"][0]["actualModel"] = None
        response = client.post("/api/validate-import", json=bundle)
    assert response.status_code == 200
    assert response.json() == bundle


def test_valid_field_sizes_compile_without_internal_section_limit_failure(configuration):
    configuration["scenario"]["facts"] = "Fact. " * 16000
    configuration["scenario"]["policies"] = "Policy. " * 12000
    configuration["modules"][0]["id"] = "a" * 200
    with client_for() as client:
        response = client.post("/api/compile", json=configuration)
    assert response.status_code == 200
    assert "Policy." in response.json()["prompt"]


def test_import_accepts_reasonable_bundle_above_chat_body_limit(configuration):
    with client_for() as client:
        bundle = bundle_for(configuration, client.post("/api/compile", json=configuration).json())
        bundle["conversations"][0]["messages"] = [
            {"id": f"msg-{index}", "role": "user", "content": "x" * 80_000, "status": "complete"}
            for index in range(30)
        ]
        response = client.post("/api/validate-import", json=bundle)
    assert response.status_code == 200
    assert len(response.json()["conversations"][0]["messages"]) == 30


@pytest.mark.parametrize("field", ["configurations", "messages"])
def test_import_rejects_other_duplicate_ids(configuration, field):
    with client_for() as client:
        bundle = bundle_for(configuration, client.post("/api/compile", json=configuration).json())
        if field == "configurations":
            bundle["configurations"].append(copy.deepcopy(bundle["configurations"][0]))
        else:
            bundle["conversations"][0]["messages"].append(copy.deepcopy(bundle["conversations"][0]["messages"][0]))
        assert client.post("/api/validate-import", json=bundle).status_code == 422


def test_chunked_body_without_content_length_is_bounded():
    def content():
        for _ in range(4):
            yield b" " * 600_000

    with client_for() as client:
        response = client.post("/api/compile", content=content(), headers={"Content-Type": "application/json"})
    assert response.status_code == 413


@pytest.mark.parametrize("case", ["single-message", "aggregate-history"])
def test_character_limits_reject_without_provider_call(configuration, case):
    provider = FakeProvider()
    with client_for(provider) as client:
        body = chat_body(configuration, client.post("/api/compile", json=configuration).json())
        if case == "single-message":
            body["message"] = "x" * 20_001
        else:
            body["history"] = [{"role": "user", "content": "x" * 20_000}] * 7
        response = client.post("/api/chat", json=body)
    assert response.status_code == 413
    assert not provider.calls


def test_import_body_limit_is_ten_mebibytes():
    with client_for() as client:
        response = client.post("/api/validate-import", content=b" " * (10 * 1024 * 1024 + 1), headers={"Content-Type": "application/json"})
    assert response.status_code == 413

@pytest.mark.parametrize("key,model,present,configured", [
    ("test-only-secret", "", True, False),
    ("", "fixture-model", False, False),
    ("", "", False, False),
    ("test-only-secret", "fixture-model", True, True),
    ("   ", "fixture-model", False, False),
])
def test_health_reports_presence_without_exposing_or_testing_key(key, model, present, configured):
    provider = FakeProvider()
    with TestClient(create_app(settings=Settings(api_key=key, model=model), provider=provider)) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok", "configured": configured, "apiKeyPresent": present,
        "requestedModel": model or None, "providerVerified": False,
    }
    assert "test-only-secret" not in response.text
    assert provider.calls == []
