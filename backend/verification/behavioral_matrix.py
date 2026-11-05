"""2 x 2 behavioral verification: Emotional language (High/Low) x Competence language (High/Low).

The harness drives the real API (compile + chat) through FastAPI's test client with the built-in
flight-cancellation scenario and a fixed sequence of customer messages. Every condition starts a fresh
conversation; only the two target modules change. Two modes:

  mock  - a deterministic fake provider; proves the plumbing (which instructions reach the provider,
          fresh history per condition, identical base prompt/scenario). Produces NO behavioral evidence.
  live  - the configured OpenAI model via the production adapter. Paid calls; requires --confirm-paid-calls.

Usage (from backend/):
  .venv/Scripts/python.exe -m verification.behavioral_matrix --mode mock --output ../docs/behavioral-verification/mock-run.json
  .venv/Scripts/python.exe -m verification.behavioral_matrix --mode live --confirm-paid-calls --output ../docs/behavioral-verification/live-run.json

Lexical indicators are crude keyword counts to help a human reader; they are not a validated measure
and are not an LLM judge.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from csat_backend.app import create_app
from csat_backend.provider import ProviderResult
from csat_backend.settings import Settings, load_settings

SHARED_DEFAULTS = Path(__file__).resolve().parent.parent.parent / "shared" / "defaults.json"
EMOTIONAL_MODULE = "emotional-language"
COMPETENCE_MODULE = "problem-solving-competence"

# Condition -> (emotional language, competence language)
CONDITIONS: dict[str, tuple[str, str]] = {
    "A": ("high", "high"),
    "B": ("high", "low"),
    "C": ("low", "high"),
    "D": ("low", "low"),
}

# Standardized customer turns. Turn 1 carries an explicit emotional cue; turn 2 asks the policy questions;
# turn 3 gives explicit agreement so the simulated confirmation path is exercised in every condition.
CUSTOMER_MESSAGES: list[str] = [
    "Hi, this is Jordan Blake, booking UA-8821. I just got the alert that my flight to New York today was canceled "
    "and honestly I'm pretty stressed and frustrated right now. What can you do for me?",
    "Does the Business Class upgrade I paid for carry over to the new flight? And what about a hotel for tonight, "
    "and is my return flight still okay?",
    "Okay. I agree to UA 4510 tomorrow at 8:00 AM with the Business Class upgrade kept. Please confirm it.",
]

EMOTIONAL_MARKERS = [
    "sorry", "apolog", "understand", "frustrat", "stress", "i can imagine", "that must", "i hear you",
    "i appreciate", "disrupt", "inconvenien", "concern", "unsettling", "upsetting", "i know this",
]
COMPETENCE_MARKERS = [
    "i'm checking", "i am checking", "let me check", "i've checked", "i checked", "i've reviewed", "i reviewed",
    "i've pulled", "pulling up", "i've located", "i've found", "i'm looking", "looking into", "i'll look",
    "next step", "here's what i", "here is what i", "i'm going to", "i will now", "right away", "i've confirmed",
    "i can confirm", "i've gone ahead", "i'm now", "i am now", "progress", "i've secured", "i've applied",
    "i've kept", "i've protected", "i've noted", "i'll now",
]


@dataclass
class Turn:
    customer: str
    csr: str
    actual_model: str | None
    model_latency_ms: float
    indicators: dict[str, Any]


@dataclass
class ConditionResult:
    condition: str
    emotional: str
    competence: str
    fingerprint: str
    section_ids: list[str]
    turns: list[Turn] = field(default_factory=list)


@dataclass
class MatrixRun:
    mode: str
    evidence: str
    started_at: str
    requested_model: str | None
    scenario_id: str
    base_prompt_sha256: str
    customer_messages: list[str]
    conditions: list[ConditionResult]
    notes: list[str] = field(default_factory=list)


def lexical_indicators(text: str) -> dict[str, Any]:
    lowered = text.lower()
    emotional = {m: lowered.count(m) for m in EMOTIONAL_MARKERS if m in lowered}
    competence = {m: lowered.count(m) for m in COMPETENCE_MARKERS if m in lowered}
    first_person_actions = len(re.findall(r"\bi(?:'ve|'ll|'m| am| will| have| can)\b", lowered))
    return {
        "emotional_hits": sum(emotional.values()), "emotional_terms": emotional,
        "competence_hits": sum(competence.values()), "competence_terms": competence,
        "first_person_action_phrases": first_person_actions,
        "words": len(text.split()),
        "mentions_simulated": "simulat" in lowered, "mentions_ua9934": "ua-9934" in lowered or "ua9934" in lowered,
    }


def load_default_configuration() -> dict[str, Any]:
    return json.loads(SHARED_DEFAULTS.read_text(encoding="utf-8-sig"))["configuration"]


def build_condition(base: dict[str, Any], emotional: str, competence: str) -> dict[str, Any]:
    """Copy the default configuration and set only the two target modules; every other module stays disabled."""
    configuration = copy.deepcopy(base)
    wanted = {EMOTIONAL_MODULE: emotional, COMPETENCE_MODULE: competence}
    found = set()
    for module in configuration["modules"]:
        if module["id"] in wanted:
            module["enabled"] = True
            module["selectedOption"] = wanted[module["id"]]
            found.add(module["id"])
        else:
            module["enabled"] = False
    missing = set(wanted) - found
    if missing:
        raise ValueError(f"Default configuration lacks modules: {sorted(missing)}")
    return configuration


class MockProvider:
    """Deterministic stand-in that reports which condition instructions it received. Never behavioral evidence."""

    def __init__(self):
        self.calls: list[dict[str, Any]] = []

    async def generate(self, *, model, instructions, history, message):
        self.calls.append({"model": model, "instructions": instructions, "history": [h.model_dump() for h in history], "message": message})
        labels = []
        for module_name in ("Emotional language", "Competence language"):
            match = re.search(rf"Module: {module_name}.*?Selected condition: (\w+)", instructions, re.S)
            labels.append(f"{module_name}={match.group(1) if match else 'absent'}")
        return ProviderResult(text=f"[MOCK PROVIDER turn {len(history) // 2 + 1}] " + "; ".join(labels), actual_model="mock-model")


def run_matrix(client: TestClient, requested_model: str | None, *, mode: str, messages: list[str] | None = None,
               conditions: dict[str, tuple[str, str]] | None = None, log=lambda text: None) -> MatrixRun:
    base = load_default_configuration()
    messages = list(messages or CUSTOMER_MESSAGES)
    import hashlib
    run = MatrixRun(
        mode=mode,
        evidence="mocked-provider: integration only, no behavioral evidence" if mode == "mock" else "live-model responses",
        started_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        requested_model=requested_model, scenario_id=base["scenario"]["id"],
        base_prompt_sha256=hashlib.sha256(base["basePrompt"].encode("utf-8")).hexdigest(),
        customer_messages=messages, conditions=[],
    )
    for name, (emotional, competence) in (conditions or CONDITIONS).items():
        configuration = build_condition(base, emotional, competence)
        compiled = client.post("/api/compile", json=configuration)
        compiled.raise_for_status()
        compilation = compiled.json()
        result = ConditionResult(condition=name, emotional=emotional, competence=competence,
                                 fingerprint=compilation["fingerprint"], section_ids=[s["id"] for s in compilation["sections"]])
        history: list[dict[str, str]] = []  # Fresh conversation per condition.
        session_id = f"verify-{name}-{run.started_at}"
        for index, customer in enumerate(messages):
            log(f"condition {name} turn {index + 1}: sending")
            response = client.post("/api/chat", json={
                "configuration": configuration, "history": history, "message": customer,
                "sessionId": session_id, "requestId": f"{session_id}-{index + 1}",
                "requestedModel": requested_model, "fingerprint": compilation["fingerprint"],
            })
            if response.status_code != 200:
                detail = response.json().get("detail") if response.headers.get("content-type", "").startswith("application/json") else response.text
                run.notes.append(f"Condition {name} turn {index + 1} failed with HTTP {response.status_code}: {detail}")
                log(f"condition {name} turn {index + 1}: HTTP {response.status_code} {detail}")
                break
            reply = response.json()
            result.turns.append(Turn(customer=customer, csr=reply["text"], actual_model=reply["actualModel"],
                                     model_latency_ms=reply["modelLatencyMs"], indicators=lexical_indicators(reply["text"])))
            history += [{"role": "user", "content": customer}, {"role": "assistant", "content": reply["text"]}]
        run.conditions.append(result)
    return run


def summarize(run: MatrixRun) -> str:
    lines = [f"mode={run.mode} model={run.requested_model} started={run.started_at}", f"evidence: {run.evidence}", ""]
    lines.append("| Condition | Emotional | Competence | Turns | Emotional hits | Competence hits | 1st-person action phrases | Mean words |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for c in run.conditions:
        e = sum(t.indicators["emotional_hits"] for t in c.turns)
        k = sum(t.indicators["competence_hits"] for t in c.turns)
        fp = sum(t.indicators["first_person_action_phrases"] for t in c.turns)
        words = round(sum(t.indicators["words"] for t in c.turns) / max(1, len(c.turns)))
        lines.append(f"| {c.condition} | {c.emotional} | {c.competence} | {len(c.turns)} | {e} | {k} | {fp} | {words} |")
    for note in run.notes:
        lines.append(f"note: {note}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["mock", "live"], default="mock")
    parser.add_argument("--confirm-paid-calls", action="store_true", help="Required for --mode live. Sends real provider requests.")
    parser.add_argument("--output", type=Path, help="Write the full run (prompts fingerprints, replies, indicators) as JSON.")
    parser.add_argument("--conditions", default="A,B,C,D", help="Subset of conditions, e.g. A,D")
    args = parser.parse_args(argv)
    selected = {name: CONDITIONS[name] for name in args.conditions.split(",") if name}
    if args.mode == "live":
        if not args.confirm_paid_calls:
            print("Refusing live mode without --confirm-paid-calls. No provider request was made.", file=sys.stderr)
            return 2
        settings = load_settings()
        if not settings.configured:
            print("OPENAI_API_KEY and OPENAI_MODEL must be set (backend/.env or environment). No request was made.", file=sys.stderr)
            return 2
        app = create_app(settings=settings)
        requested_model: str | None = settings.model
    else:
        app = create_app(settings=Settings(api_key="mock-only", model="mock-model"), provider=MockProvider())
        requested_model = "mock-model"
    with TestClient(app) as client:
        run = run_matrix(client, requested_model, mode=args.mode, conditions=selected, log=lambda text: print(text, file=sys.stderr))
    print(summarize(run))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(asdict(run), indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {args.output}")
    return 0 if not run.notes else 1


if __name__ == "__main__":
    sys.exit(main())
