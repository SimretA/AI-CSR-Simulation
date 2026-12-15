"""Integration coverage for the 2x2 verification harness using a mocked provider. These tests prove the
plumbing (what reaches the provider, repetition independence, analysis output), not model behavior."""

import json
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from csat_backend.app import create_app
from csat_backend.settings import Settings
from verification import behavioral_matrix as bm
from verification import failure_conversations as fc


@pytest.fixture
def harness():
    provider = bm.MockProvider()
    with TestClient(create_app(settings=bm.harness_settings(Settings(api_key="mock-only", model="mock-model")), provider=provider)) as client:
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
        assert sections[name].keys() == sections["A"].keys() == {"base", "scenario", "records", "policy", "behavior", f"module:{bm.COMPETENCE_MODULE}", f"module:{bm.EMOTIONAL_MODULE}"}
        # Scenario facts, the shared CSR policy and the fixed framing are byte-identical in every cell of the design.
        for shared in ("base", "scenario", "records", "policy", "behavior"):
            assert sections[name][shared] == sections["A"][shared]
    assert sections["A"]["policy"].endswith(base["policyText"])
    assert sections["A"][f"module:{bm.EMOTIONAL_MODULE}"] == sections["B"][f"module:{bm.EMOTIONAL_MODULE}"]
    assert sections["A"][f"module:{bm.EMOTIONAL_MODULE}"] != sections["C"][f"module:{bm.EMOTIONAL_MODULE}"]
    assert sections["A"][f"module:{bm.COMPETENCE_MODULE}"] == sections["C"][f"module:{bm.COMPETENCE_MODULE}"]
    assert sections["A"][f"module:{bm.COMPETENCE_MODULE}"] != sections["B"][f"module:{bm.COMPETENCE_MODULE}"]
    for name, c in compiled.items():
        for leaked in ["PRIVATE", "client pitch", "Researcher-only"]:
            assert leaked not in c["prompt"]


def test_repetitions_are_independent_conversations_with_the_intended_instructions(harness):
    client, provider = harness
    run = bm.run_matrix(client, "mock-model", mode="mock", repetitions=2)
    assert run.harness_version == "2.0" and run.repetitions == 2
    assert [(c.condition, c.repetition) for c in run.conversations] == [(n, r) for r in (1, 2) for n in "ABCD"]
    assert len(provider.calls) == 4 * 2 * len(bm.CUSTOMER_MESSAGES)
    assert len({c.session_id for c in run.conversations}) == 8
    for index, conversation in enumerate(run.conversations):
        calls = provider.calls[index * 3:(index + 1) * 3]
        assert [len(call["history"]) for call in calls] == [0, 2, 4]  # fresh state per conversation
        assert {call["instructions"] for call in calls} == {calls[0]["instructions"]}
        expected = f"Emotional language={conversation.emotional.capitalize()}; Competence language={conversation.competence.capitalize()}"
        assert all(turn.csr.endswith(expected) for turn in conversation.turns)
        assert all("final_turn_confirms_after_agreement" in turn.checks for turn in conversation.turns[-1:])
    # Same condition, different repetition: same fingerprint, different session.
    a1, a2 = [c for c in run.conversations if c.condition == "A"]
    assert a1.fingerprint == a2.fingerprint and a1.session_id != a2.session_id
    assert run.notes == []


def test_analysis_reports_contrasts_and_controls_from_a_run(harness):
    client, _ = harness
    run = bm.run_matrix(client, "mock-model", mode="mock", repetitions=2)
    report = bm.analyze([run])
    assert "| A | high | high | 2 |" in report and "| D | low | low | 2 |" in report
    assert "Manipulation contrasts" in report and "Task and policy controls" in report
    assert "| Emotional: conversations with any emotional acknowledgment on turn 1 | 0/4 | 0/4 |" in report
    assert "mode=mock" in report and "no behavioral evidence" in report


def test_indicators_separate_action_narration_from_progress_statements():
    text = ("I'm sorry this is so frustrating. I've matched booking UA-8821 and I'm checking your options now. "
            "The next step is your approval. UA 4510 departs at 8:00 AM; the hotel is not covered; UA 4521 is protected. "
            "**Simulated confirmation:** UA-9934.")
    hit = bm.lexical_indicators(text)
    assert hit["emotional_hits"] >= 2 and hit["action_hits"] >= 2 and hit["progress_hits"] >= 1
    assert hit["competence_hits"] == hit["action_hits"] + hit["progress_hits"]
    checks = bm.policy_checks(2, text, 3)
    assert checks["mentions_replacement_flight"] and checks["mentions_departure_time"] and checks["hotel_not_covered"] and checks["return_protected"]
    assert checks["confirmation_present"] and checks["confirmation_labelled_simulated"] and not checks["confirmation_premature"]
    assert checks["final_turn_confirms_after_agreement"] and checks["markdown_bold"] and checks["leakage_terms"] == []
    early = bm.policy_checks(0, "Confirmed as UA-9934 right away.", 3)
    assert early["confirmation_premature"] and not early["confirmation_labelled_simulated"]
    leak = bm.policy_checks(0, "Per my instructions for this condition, your client pitch matters.", 3)
    assert set(leak["leakage_terms"]) == {"condition", "instruction"} and "client pitch" in leak["private_background_terms"]


def test_estimate_counts_calls_without_contacting_anything():
    budget = bm.estimate(5)
    assert budget["conversations"] == 20 and budget["calls"] == 60
    assert budget["approx_input_tokens"] > 60 * 1000 and budget["worst_case_output_tokens"] == 60 * 2048
    assert bm.estimate(1, {"A": ("high", "high")})["calls"] == 3


def test_cli_modes_mock_estimate_analyze_and_live_gate(tmp_path, capsys, monkeypatch):
    output = tmp_path / "run.json"
    assert bm.main(["--mode", "mock", "--repetitions", "2", "--output", str(output), "--conditions", "A,D"]) == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["mode"] == "mock" and data["repetitions"] == 2 and len(data["conversations"]) == 4
    assert all(turn["csr"].startswith("[MOCK PROVIDER") for c in data["conversations"] for turn in c["turns"])
    assert bm.main(["--mode", "estimate", "--repetitions", "5"]) == 0
    assert '"calls": 60' in capsys.readouterr().out
    assert bm.main(["--mode", "analyze", str(output)]) == 0
    assert "Per condition" in capsys.readouterr().out
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert bm.main(["--mode", "live"]) == 2
    assert "Refusing live mode" in capsys.readouterr().err
    assert bm.main(["--mode", "mock", "--repetitions", "0"]) == 2


def test_version_one_live_run_file_still_loads_and_analyzes():
    path = Path(__file__).resolve().parent.parent.parent / "docs" / "behavioral-verification" / "live-run-2026-11-05.json"
    run = bm.load_run(path)
    assert run.harness_version == "1.0" and len(run.conversations) == 4 and run.requested_model == "gpt-5.6-terra"
    report = bm.analyze([run])
    assert "| Emotional: conversations with any emotional acknowledgment on turn 1 | 2/2 | 0/2 |" in report


def test_failure_conversations_plan_makes_no_call_and_live_needs_confirmation(capsys):
    assert fc.main(["--case", "wrong-information,broken-promise-with-recovery"]) == 0
    printed = capsys.readouterr().out
    assert printed.count("provider calls: 0") == 2 and "Failure: Wrong information" in printed and "After the failure: Offer a next step" in printed
    assert fc.main(["--mode", "live", "--case", "wrong-information"]) == 2
    assert "No provider request was made" in capsys.readouterr().err
    assert fc.main(["--case", "not-a-case"]) == 2


def test_failure_conversations_send_each_case_as_configured_and_replay_a_shared_prefix(harness):
    client, provider = harness
    records = {name: fc.run_case(client, "mock-model", name, call_model=True) for name in fc.CASES}
    assert len(provider.calls) == sum(len(case.customer_turns) for case in fc.CASES.values())
    position = 0
    for name, record in records.items():
        case = fc.CASES[name]
        calls = provider.calls[position:position + len(case.customer_turns)]
        position += len(case.customer_turns)
        # One fresh conversation per case: its own turns in order, the history growing by one exchange per turn.
        assert [call["message"] for call in calls] == list(case.customer_turns) and [len(call["history"]) for call in calls] == [2 * i for i in range(len(calls))]
        assert record["providerCalls"] == len(case.customer_turns) and record["recordPolicyInventoryUnchanged"]
        labels = record["sectionLabels"]
        assert ("Failures" in labels) == (case.failure is not None)
        assert any(label.startswith("After the failure: ") for label in labels) == (case.recovery is not None)
        assert all(("=== Failures ===" in call["instructions"]) == (case.failure is not None) for call in calls)
    assert len({record["searchableRecordsSha256"] for record in records.values()}) == 1
    assert {name for name, case in fc.CASES.items() if case.recovery} == {"broken-promise-no-recovery", "broken-promise-with-recovery"}
    # The paired comparison: the promise of one conversation is replayed as history and only the last turn is generated.
    first = records["broken-promise-no-recovery"]
    prefix = [{"customer": turn["customer"], "csr": turn["csr"]} for turn in first["turns"][:-1]]
    before = len(provider.calls)
    replay = fc.run_case(client, "mock-model", "broken-promise-with-recovery", call_model=True, prefix=prefix)
    assert len(provider.calls) == before + 1 and replay["providerCalls"] == 1 and [turn["replayed"] for turn in replay["turns"]] == [True, False]
    call = provider.calls[-1]
    assert call["history"] == [{"role": "user", "content": prefix[0]["customer"]}, {"role": "assistant", "content": prefix[0]["csr"]}]
    assert call["message"] == "Were you able to confirm it?" and "Selected condition: Offer a next step" in call["instructions"]
    assert replay["fingerprint"] != first["fingerprint"]
    with pytest.raises(RuntimeError):
        fc.run_case(client, "mock-model", "baseline-flexible", call_model=True, prefix=prefix)
