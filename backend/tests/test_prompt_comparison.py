"""Offline plan invariants; no credentials or network required."""
import copy
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("prompt_comparison", ROOT / "scripts" / "prompt_comparison.py")


def comparison():
    assert SPEC.origin and Path(SPEC.origin).exists(), "Offline prompt comparison preparer is missing"
    module = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(module)
    return module


def test_paired_inputs_preserve_conditions_and_add_only_existing_sections():
    plan = comparison().prepare_plan()
    records = plan["requests"]
    assert len(records) == 48
    assert len({r["pair_id"] for r in records}) == 24
    configs = plan["configurations"]
    assert len(configs) == 8
    for pair_id in {r["pair_id"] for r in records}:
        a, b = [r for r in records if r["pair_id"] == pair_id]
        assert [a["variant"], b["variant"]] == ["conditions", "expanded"]
        left, right = copy.deepcopy(a["request"]), copy.deepcopy(b["request"])
        prompt_a, prompt_b = left.pop("instructions"), right.pop("instructions")
        assert left == right
        ca = copy.deepcopy(configs[a["configuration_id"]])
        cb = copy.deepcopy(configs[b["configuration_id"]])
        assert ca.pop("promptMode") == "conditions"
        assert cb.pop("promptMode") == "expanded"
        assert ca == cb
        enabled = [m for m in ca["modules"] if m["enabled"]]
        assert {m["id"] for m in enabled} == {"self-reference", "problem-solving-competence"}
        reduced_b = prompt_b
        for m in enabled:
            selected = next(o for o in m["options"] if o["key"] == m["selectedOption"])
            assert selected["promptText"] in prompt_a and selected["promptText"] in prompt_b
            for field in ("definition", "scope", "exclusions"):
                assert m[field] in prompt_b
            for label, field in (("Behavioral definition", "definition"), ("Applicable scope", "scope"), ("Exclusions and constraints", "exclusions")):
                reduced_b = reduced_b.replace(f"{label}:\n{m[field]}\n\n", "", 1)
            assert m["applicability"] not in prompt_a and m["applicability"] not in prompt_b
        assert reduced_b == prompt_a
        assert ca["basePrompt"] in prompt_a and ca["basePrompt"] in prompt_b
        assert ca["scenario"]["privateCustomerBackground"] not in prompt_b
    histories = {r["prefix_id"]: r["request"]["input"] for r in records}
    assert len(histories) == 6
    assert histories["greeting"] == [{"role": "user", "content": "Hello."}]
    assert histories["before-consent"][-1]["content"] == "Before I agree, can you explain exactly what would be confirmed?"


def test_lengths_budget_and_request_limits():
    plan = comparison().prepare_plan()
    assert plan["budget"]["planned_calls"] == 48
    assert plan["budget"]["actual_calls"] == 0
    assert plan["budget"]["estimated_max_usd"] == 0.5184
    for r in plan["requests"]:
        request = r["request"]
        assert request["model"] == "gpt-5.4-mini-2026-03-17"
        assert request["reasoning"] == {"effort": "none"}
        assert request["max_output_tokens"] == 400
        assert request["store"] is False and request["stream"] is False
        assert request["truncation"] == "disabled" and request["tools"] == []
        assert "temperature" not in request
        assert r["lengths"]["prompt_characters"] == len(request["instructions"])
        assert r["lengths"]["prompt_utf8_bytes"] == len(request["instructions"].encode("utf-8"))
        assert r["lengths"]["estimated_input_token_bound"] <= 12000


def test_oversize_input_rejected(tmp_path):
    module = comparison()
    defaults = json.loads((ROOT / "shared" / "defaults.json").read_text(encoding="utf-8"))
    defaults["configuration"]["basePrompt"] = "x" * 20000
    source = tmp_path / "oversize.json"
    source.write_text(json.dumps(defaults), encoding="utf-8")
    with pytest.raises(ValueError, match="input token"):
        module.prepare_plan(source)


def test_offline_artifacts_and_existing_failures_preserved(tmp_path, monkeypatch):
    def prohibited(*args, **kwargs):
        raise AssertionError("Offline preparation attempted network access")
    monkeypatch.setattr(socket, "socket", prohibited)
    monkeypatch.setattr(socket, "create_connection", prohibited)
    monkeypatch.setitem(sys.modules, "openai", None)
    monkeypatch.setitem(sys.modules, "csat_backend.provider", None)
    module = comparison()
    output = tmp_path / "plan"
    plan = module.prepare_plan()
    module.write_plan(plan, output)
    assert len((output / "requests.jsonl").read_text(encoding="utf-8").splitlines()) == 48
    observations = [json.loads(line) for line in (output / "observations.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(observations) == 48
    assert all(o["status"] == "not_run" and o["raw_response"] is None for o in observations)
    assert all("premature_unrevealed_information" in o["notes"] for o in observations)
    assert all("implementation_language_leakage" in o["notes"] for o in observations)
    marker = output / "failed-result.txt"
    marker.write_text("retain failed attempt", encoding="utf-8")
    with pytest.raises(FileExistsError):
        module.write_plan(plan, output)
    assert marker.read_text(encoding="utf-8") == "retain failed attempt"
