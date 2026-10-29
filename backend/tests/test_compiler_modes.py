import copy
import pytest
from csat_backend.compiler import compile_configuration
from csat_backend.models import Configuration
from test_api import client_for, FakeProvider, chat_body

@pytest.mark.parametrize("mode", ["conditions", "expanded"])
def test_new_prompt_modes_preserve_condition_and_control_metadata(configuration, mode):
    configuration["promptMode"] = mode
    module = configuration["modules"][0]
    module.update(definition="DEFINITION MARKER", scope="SCOPE MARKER", exclusions="EXCLUSIONS MARKER", applicability="TRIGGER MARKER")
    with client_for() as client:
        response = client.post("/api/compile", json=configuration)
    assert response.status_code == 200
    prompt = response.json()["prompt"]
    assert "Use short everyday words." in prompt
    for text in ["DEFINITION MARKER", "SCOPE MARKER", "EXCLUSIONS MARKER"]:
        assert (text in prompt) == (mode == "expanded")
    for text in ["TRIGGER MARKER", "SECRET SOURCE", "UNSELECTED SECRET", "SECRET RESEARCHER CHECKLIST"]:
        assert text not in prompt


def test_mode_survives_import_and_chat_uses_preview(configuration):
    configuration["promptMode"] = "conditions"
    provider = FakeProvider()
    with client_for(provider) as client:
        imported = client.post("/api/validate-import", json={"schemaVersion":1,"configurations":[configuration],"conversations":[]})
        assert imported.status_code == 200
        assert imported.json()["configurations"][0]["modules"] == configuration["modules"]
        compiled = client.post("/api/compile", json=configuration)
        assert compiled.status_code == 200
        response = client.post("/api/chat", json=chat_body(configuration, compiled.json()))
        assert response.status_code == 200
        assert provider.calls[0][1] == compiled.json()["prompt"]


def test_absent_mode_retains_original_serialization_and_metadata(configuration):
    model = Configuration.model_validate(configuration)
    result = compile_configuration(model)
    assert "Behavioral definition:" in result.prompt
    assert "Applicability and trigger rules:" in result.prompt
    assert "promptMode" not in model.model_dump(exclude_unset=True)
    changed = copy.deepcopy(configuration)
    changed["promptMode"] = "conditions"
    with client_for() as client:
        response = client.post("/api/compile", json=changed)
    assert response.status_code == 200
    assert response.json()["fingerprint"] != result.fingerprint
