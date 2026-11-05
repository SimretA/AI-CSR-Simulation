"""Integration coverage for the 2x2 verification harness using a mocked provider. These tests prove the
plumbing (what reaches the provider), not model behavior."""

import json
from fastapi.testclient import TestClient
import pytest
from csat_backend.app import create_app
from csat_backend.settings import Settings
from verification import behavioral_matrix as bm


@pytest.fixture
def harness():
    provider = bm.MockProvider()
    with TestClient(create_app(settings=Settings(api_key="mock-only", model="mock-model"), provider=provider)) as client:
        yield client, provider


def test_conditions_differ_only_in_the_two_target_module_sections(harness):
    client, _ = harness
    base = bm.load_default_configuration()
    compiled = {}
    for name, (emotional, competence) in bm.CONDITIONS.items():
        configuration = bm.build_condition(base, emotional, competence)
        assert [m["id"] for m in configuration["modules"] if m["enabled"]] == [bm.COMPETENCE_MODULE, bm.EMOTIONAL_MODULE]
        compiled[name] = client.post("/api/compile", json=configuration).json()
    assert len({c["fingerprint"] for c in compiled.values()}) == 4
    sections = {name: {s["id"]: s["text"] for s in c["sections"]} for name, c in compiled.items()}
    for name in "BCD":
        assert sections[name].keys() == sections["A"].keys() == {"base", "scenario", f"module:{bm.COMPETENCE_MODULE}", f"module:{bm.EMOTIONAL_MODULE}"}
        assert sections[name]["base"] == sections["A"]["base"]
        assert sections[name]["scenario"] == sections["A"]["scenario"]
    # High vs Low differ in exactly the selected-condition text of each module.
    assert sections["A"][f"module:{bm.EMOTIONAL_MODULE}"] == sections["B"][f"module:{bm.EMOTIONAL_MODULE}"]
    assert sections["A"][f"module:{bm.EMOTIONAL_MODULE}"] != sections["C"][f"module:{bm.EMOTIONAL_MODULE}"]
    assert sections["A"][f"module:{bm.COMPETENCE_MODULE}"] == sections["C"][f"module:{bm.COMPETENCE_MODULE}"]
    assert sections["A"][f"module:{bm.COMPETENCE_MODULE}"] != sections["B"][f"module:{bm.COMPETENCE_MODULE}"]
    assert "Selected condition: High" in sections["A"][f"module:{bm.EMOTIONAL_MODULE}"]
    assert "Selected condition: Low" in sections["D"][f"module:{bm.EMOTIONAL_MODULE}"]
    for name, c in compiled.items():
        for leaked in ["PRIVATE", "client pitch", "Researcher-only"]:
            assert leaked not in c["prompt"]


def test_matrix_runs_a_fresh_conversation_per_condition_with_the_intended_instructions(harness):
    client, provider = harness
    run = bm.run_matrix(client, "mock-model", mode="mock")
    assert [c.condition for c in run.conditions] == ["A", "B", "C", "D"]
    assert run.evidence.startswith("mocked-provider")
    assert run.notes == []
    assert len(provider.calls) == 4 * len(bm.CUSTOMER_MESSAGES)
    for index, condition in enumerate(run.conditions):
        calls = provider.calls[index * 3:(index + 1) * 3]
        assert [len(call["history"]) for call in calls] == [0, 2, 4]
        assert {call["instructions"] for call in calls} == {calls[0]["instructions"]}
        assert [call["message"] for call in calls] == bm.CUSTOMER_MESSAGES
        expected = f"Emotional language={condition.emotional.capitalize()}; Competence language={condition.competence.capitalize()}"
        assert all(turn.csr.endswith(expected) for turn in condition.turns)
        assert all(turn.actual_model == "mock-model" for turn in condition.turns)
        assert condition.section_ids == ["base", "scenario", f"module:{bm.COMPETENCE_MODULE}", f"module:{bm.EMOTIONAL_MODULE}"]
    assert len({c.fingerprint for c in run.conditions}) == 4
    summary = bm.summarize(run)
    assert "| A | high | high | 3 |" in summary and "| D | low | low | 3 |" in summary


def test_provider_failures_are_recorded_without_aborting_other_conditions():
    class FailingProvider(bm.MockProvider):
        async def generate(self, *, model, instructions, history, message):
            if "Selected condition: Low" in instructions.split("Module: Competence language")[1]:
                raise RuntimeError("simulated outage")
            return await super().generate(model=model, instructions=instructions, history=history, message=message)

    with TestClient(create_app(settings=Settings(api_key="mock-only", model="mock-model"), provider=FailingProvider())) as client:
        run = bm.run_matrix(client, "mock-model", mode="mock", conditions={"A": ("high", "high"), "B": ("high", "low")})
    assert len(run.conditions[0].turns) == 3
    assert run.conditions[1].turns == []
    assert run.notes and "Condition B turn 1 failed with HTTP 502" in run.notes[0]


def test_lexical_indicators_are_simple_counts():
    hit = bm.lexical_indicators("I'm sorry this is so frustrating. I'm checking your reservation now, and I've located UA 4510. This is a simulated confirmation UA-9934.")
    assert hit["emotional_hits"] >= 2 and hit["competence_hits"] >= 2
    assert hit["mentions_simulated"] and hit["mentions_ua9934"]
    neutral = bm.lexical_indicators("UA 4510 departs tomorrow at 8:00 AM. The upgrade carries over.")
    assert neutral["emotional_hits"] == 0 and neutral["competence_hits"] == 0


def test_cli_mock_mode_writes_json_and_live_mode_requires_confirmation(tmp_path, capsys, monkeypatch):
    output = tmp_path / "run.json"
    assert bm.main(["--mode", "mock", "--output", str(output), "--conditions", "A,D"]) == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["mode"] == "mock" and [c["condition"] for c in data["conditions"]] == ["A", "D"]
    assert all(turn["csr"].startswith("[MOCK PROVIDER") for c in data["conditions"] for turn in c["turns"])
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert bm.main(["--mode", "live"]) == 2
    assert "Refusing live mode" in capsys.readouterr().err
