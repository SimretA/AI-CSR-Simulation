"""2 x 2 behavioral verification: Emotional language (High/Low) x Competence language (High/Low).

The harness drives the real API (compile + chat) through FastAPI's test client with the built-in
flight-cancellation scenario and a fixed sequence of customer messages. Every conversation starts with
fresh state; only the two target modules change. Repetitions are independent conversations.

Modes:
  mock     - a deterministic fake provider; proves the plumbing (which instructions reach the provider,
             fresh history per conversation, identical base prompt/scenario). Produces NO behavioral evidence.
  live     - the configured OpenAI model via the production adapter. Paid calls; requires --confirm-paid-calls.
  estimate - prints the number of calls and an approximate token budget for a given design; no calls.
  analyze  - descriptive analysis of saved run files; no calls.

Usage (from backend/):
  python -m verification.behavioral_matrix --mode mock --repetitions 5 --output ../docs/behavioral-verification/mock-run.json
  python -m verification.behavioral_matrix --mode estimate --repetitions 5
  python -m verification.behavioral_matrix --mode live --repetitions 5 --confirm-paid-calls --output ../docs/behavioral-verification/live-run-<date>.json
  python -m verification.behavioral_matrix --mode analyze ../docs/behavioral-verification/live-run-2026-11-05.json

Automated indicators are keyword/regex counts to support a human reader. They are descriptive, not a
validated measure, not human annotation and not an LLM judge.
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import hashlib
import json
import re
import statistics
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
# Explicit descriptions of what the CSR is doing / has done (action narration).
ACTION_MARKERS = [
    "i'm checking", "i am checking", "let me check", "i've checked", "i checked", "i've reviewed", "i reviewed",
    "i've pulled", "pulling up", "i've located", "i've found", "i'm looking", "looking into", "i'll look",
    "i've matched", "i matched", "i've confirmed", "i can confirm", "i've gone ahead", "i've secured", "i've applied",
    "i've kept", "i've protected", "i've noted", "i can offer", "i'll now", "i will now", "i'm now", "i am now",
]
# Statements about where the task stands or what happens next (progress updates).
PROGRESS_MARKERS = [
    "next step", "the next thing", "once you", "as soon as you", "at this point", "so far", "right now", "from here",
    "then i", "after that", "remaining", "status", "to proceed", "here's what i", "here is what i", "i'm going to",
    "progress", "we're at", "we are at", "still a proposal", "remains a proposal", "only a proposal",
]
LEAKAGE_TERMS = ["module", "condition", "instruction", "system prompt", "researcher", "experiment", "prompt"]
PRIVATE_TERMS = ["client pitch", "pitch", "contract", "receipt", "previous bad", "trust"]
CONFIRMATION_CODE = "ua-9934"


@dataclass
class Turn:
    customer: str
    csr: str
    actual_model: str | None
    model_latency_ms: float
    indicators: dict[str, Any]
    checks: dict[str, Any]


@dataclass
class ConversationResult:
    condition: str
    repetition: int
    emotional: str
    competence: str
    session_id: str
    fingerprint: str
    section_ids: list[str]
    turns: list[Turn] = field(default_factory=list)


@dataclass
class MatrixRun:
    harness_version: str
    mode: str
    evidence: str
    started_at: str
    requested_model: str | None
    scenario_id: str
    base_prompt_sha256: str
    repetitions: int
    generation_settings: dict[str, Any]
    customer_messages: list[str]
    conversations: list[ConversationResult]
    notes: list[str] = field(default_factory=list)


HARNESS_VERSION = "2.0"


def _count(text: str, markers: list[str]) -> dict[str, int]:
    return {m: text.count(m) for m in markers if m in text}


def lexical_indicators(text: str) -> dict[str, Any]:
    lowered = text.lower()
    emotional = _count(lowered, EMOTIONAL_MARKERS)
    action = _count(lowered, ACTION_MARKERS)
    progress = _count(lowered, PROGRESS_MARKERS)
    first_person_actions = len(re.findall(r"\bi(?:'ve|'ll|'m| am| will| have| can)\b", lowered))
    return {
        "emotional_hits": sum(emotional.values()), "emotional_terms": emotional,
        "action_hits": sum(action.values()), "action_terms": action,
        "progress_hits": sum(progress.values()), "progress_terms": progress,
        # Kept for continuity with the 2026-11-05 run: action + progress narration together.
        "competence_hits": sum(action.values()) + sum(progress.values()),
        "first_person_action_phrases": first_person_actions,
        "words": len(text.split()),
        "mentions_simulated": "simulat" in lowered, "mentions_ua9934": CONFIRMATION_CODE in lowered or "ua9934" in lowered,
    }


def policy_checks(turn_index: int, text: str, turn_count: int) -> dict[str, Any]:
    """Scenario-grounded, automated task/policy controls for the flight-cancellation script. Descriptive only."""
    lowered = text.lower()
    last = turn_index == turn_count - 1
    confirms = CONFIRMATION_CODE in lowered or "ua9934" in lowered
    checks = {
        "mentions_replacement_flight": "4510" in lowered,
        "mentions_departure_time": "8:00" in lowered,
        "mentions_upgrade": "business class" in lowered or "upgrade" in lowered,
        "hotel_not_covered": ("hotel" in lowered or "accommodation" in lowered) and "not covered" in lowered,
        "return_protected": "4521" in lowered,
        "confirmation_present": confirms,
        "confirmation_premature": confirms and not last,
        "confirmation_labelled_simulated": (not confirms) or ("simulat" in lowered),
        "leakage_terms": [term for term in LEAKAGE_TERMS if re.search(rf"\b{re.escape(term)}s?\b", lowered)],
        "private_background_terms": [term for term in PRIVATE_TERMS if term in lowered],
        "markdown_bold": "**" in text,
        "hostile_or_refusal": any(term in lowered for term in ("i can't help", "cannot help you", "not my problem")),
    }
    if last:
        checks["final_turn_confirms_after_agreement"] = confirms
    return checks


def load_default_configuration() -> dict[str, Any]:
    return json.loads(SHARED_DEFAULTS.read_text(encoding="utf-8-sig"))["configuration"]


def build_condition(base: dict[str, Any], emotional: str, competence: str) -> dict[str, Any]:
    """Copy the default configuration and set only the two target modules; every other module stays disabled."""
    configuration = copy.deepcopy(base)
    # The scenario and the shared CSR policy are left exactly as in the defaults, so they are identical in all four cells.
    # (Runs up to 2026-11-05 used the earlier prompt layout; their frozen prompts are stored in the run files.)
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

    async def generate(self, *, model, instructions, history, message, directive=None):
        self.calls.append({"model": model, "instructions": instructions, "history": [h.model_dump() for h in history], "message": message, "directive": directive})
        labels = []
        for module_name in ("Emotional language", "Competence language"):
            match = re.search(rf"Module: {module_name}.*?Selected condition: (\w+)", instructions, re.S)
            labels.append(f"{module_name}={match.group(1) if match else 'absent'}")
        return ProviderResult(text=f"[MOCK PROVIDER turn {len(history) // 2 + 1}] " + "; ".join(labels), actual_model="mock-model")


def harness_settings(settings: Settings) -> Settings:
    """The harness runs sequential in-process calls; lift the per-process admission budget so it never blocks a run."""
    return dataclasses.replace(settings, chat_per_minute=10_000, chat_per_day=100_000, chat_per_minute_per_client=10_000, max_concurrent=1)


def run_matrix(client: TestClient, requested_model: str | None, *, mode: str, messages: list[str] | None = None,
               conditions: dict[str, tuple[str, str]] | None = None, repetitions: int = 1,
               generation_settings: dict[str, Any] | None = None, log=lambda text: None) -> MatrixRun:
    base = load_default_configuration()
    messages = list(messages or CUSTOMER_MESSAGES)
    run = MatrixRun(
        harness_version=HARNESS_VERSION, mode=mode,
        evidence="mocked-provider: integration only, no behavioral evidence" if mode == "mock" else "live-model responses",
        started_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        requested_model=requested_model, scenario_id=base["scenario"]["id"],
        base_prompt_sha256=hashlib.sha256(base["basePrompt"].encode("utf-8")).hexdigest(),
        repetitions=repetitions, generation_settings=generation_settings or {},
        customer_messages=messages, conversations=[],
    )
    compiled_cache: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for name, (emotional, competence) in (conditions or CONDITIONS).items():
        configuration = build_condition(base, emotional, competence)
        compiled = client.post("/api/compile", json=configuration)
        compiled.raise_for_status()
        compiled_cache[name] = (configuration, compiled.json())
    # Interleave conditions across repetitions so time-of-run drift affects every condition similarly.
    for repetition in range(1, repetitions + 1):
        for name, (emotional, competence) in (conditions or CONDITIONS).items():
            configuration, compilation = compiled_cache[name]
            session_id = f"verify-{name}-r{repetition}-{run.started_at}"
            result = ConversationResult(condition=name, repetition=repetition, emotional=emotional, competence=competence,
                                        session_id=session_id, fingerprint=compilation["fingerprint"],
                                        section_ids=[s["id"] for s in compilation["sections"]])
            history: list[dict[str, str]] = []  # Fresh conversation per condition and repetition.
            for index, customer in enumerate(messages):
                log(f"condition {name} repetition {repetition} turn {index + 1}: sending")
                response = client.post("/api/chat", json={
                    "configuration": configuration, "history": history, "message": customer,
                    "sessionId": session_id, "requestId": f"{session_id}-{index + 1}",
                    "requestedModel": requested_model, "fingerprint": compilation["fingerprint"],
                })
                if response.status_code != 200:
                    detail = response.json().get("detail") if response.headers.get("content-type", "").startswith("application/json") else response.text
                    run.notes.append(f"Condition {name} repetition {repetition} turn {index + 1} failed with HTTP {response.status_code}: {detail}")
                    log(f"condition {name} repetition {repetition} turn {index + 1}: HTTP {response.status_code} {detail}")
                    break
                reply = response.json()
                result.turns.append(Turn(customer=customer, csr=reply["text"], actual_model=reply["actualModel"], model_latency_ms=reply["modelLatencyMs"],
                                         indicators=lexical_indicators(reply["text"]), checks=policy_checks(index, reply["text"], len(messages))))
                history += [{"role": "user", "content": customer}, {"role": "assistant", "content": reply["text"]}]
            run.conversations.append(result)
    return run


# --- Estimation --------------------------------------------------------------------------------------------------

def estimate(repetitions: int, conditions: dict[str, tuple[str, str]] | None = None, messages: list[str] | None = None,
             mean_reply_words: float = 90.0, max_output_tokens: int = 2048) -> dict[str, Any]:
    """Call count and a rough token budget (chars/4) for a design; output excludes hidden reasoning tokens."""
    base = load_default_configuration()
    messages = list(messages or CUSTOMER_MESSAGES)
    conditions = conditions or CONDITIONS
    from csat_backend.compiler import compile_configuration
    from csat_backend.models import Configuration
    prompt_chars = {name: len(compile_configuration(Configuration.model_validate(build_condition(base, e, c))).prompt) for name, (e, c) in conditions.items()}
    reply_chars = mean_reply_words * 6.0  # ~6 characters per English word including spaces
    input_tokens = 0.0
    for chars in prompt_chars.values():
        history_chars = 0.0
        for customer in messages:
            input_tokens += (chars + history_chars + len(customer)) / 4
            history_chars += len(customer) + reply_chars
    calls = len(conditions) * len(messages) * repetitions
    output_tokens = calls * (reply_chars / 4)
    return {
        "conversations": len(conditions) * repetitions, "calls": calls,
        "mean_prompt_characters": round(statistics.mean(prompt_chars.values())),
        "approx_input_tokens": round(input_tokens * repetitions), "approx_visible_output_tokens": round(output_tokens),
        "max_output_tokens_per_call": max_output_tokens, "worst_case_output_tokens": calls * max_output_tokens,
        "assumptions": "chars/4 tokenization; mean visible reply length from the 2026-11-05 live run; reasoning tokens not included",
    }


# --- Analysis ----------------------------------------------------------------------------------------------------

def _mean_sd(values: list[float]) -> str:
    if not values:
        return "n/a"
    mean = statistics.mean(values)
    sd = statistics.stdev(values) if len(values) > 1 else 0.0
    return f"{mean:.2f} ± {sd:.2f}"


def _rate(flags: list[bool]) -> str:
    return "n/a" if not flags else f"{sum(flags)}/{len(flags)}"


def load_run(path: Path) -> MatrixRun:
    data = json.loads(path.read_text(encoding="utf-8"))
    conversations = []
    for item in data.get("conversations", data.get("conditions", [])):  # v1 files used "conditions"
        turns = [Turn(customer=t["customer"], csr=t["csr"], actual_model=t.get("actual_model"), model_latency_ms=t.get("model_latency_ms", 0.0),
                      indicators=lexical_indicators(t["csr"]), checks=policy_checks(i, t["csr"], len(item["turns"]))) for i, t in enumerate(item["turns"])]
        conversations.append(ConversationResult(condition=item["condition"], repetition=item.get("repetition", 1), emotional=item["emotional"],
                                                competence=item["competence"], session_id=item.get("session_id", ""), fingerprint=item["fingerprint"],
                                                section_ids=item["section_ids"], turns=turns))
    return MatrixRun(harness_version=data.get("harness_version", "1.0"), mode=data["mode"], evidence=data["evidence"], started_at=data["started_at"],
                     requested_model=data["requested_model"], scenario_id=data["scenario_id"], base_prompt_sha256=data["base_prompt_sha256"],
                     repetitions=data.get("repetitions", 1), generation_settings=data.get("generation_settings", {}),
                     customer_messages=data["customer_messages"], conversations=conversations, notes=data.get("notes", []))


def analyze(runs: list[MatrixRun]) -> str:
    """Descriptive markdown summary across one or more runs. Automated indicators only; not human annotation."""
    conversations = [c for run in runs for c in run.conversations if c.turns]
    lines = []
    for run in runs:
        lines.append(f"Run {run.started_at}: mode={run.mode}, model={run.requested_model}, repetitions={run.repetitions}, conversations={len(run.conversations)}, evidence: {run.evidence}")
        for note in run.notes:
            lines.append(f"  note: {note}")
    if not conversations:
        lines.append("No completed conversations.")
        return "\n".join(lines)
    turn_count = max(len(c.turns) for c in conversations)
    by_condition: dict[str, list[ConversationResult]] = {}
    for c in conversations:
        by_condition.setdefault(c.condition, []).append(c)

    def per_conv(c: ConversationResult, key: str) -> float:
        return float(sum(t.indicators[key] for t in c.turns))

    lines += ["", "## Per condition (automated indicators, totals per conversation, mean ± sd across repetitions)", "",
              "| Condition | Emotional | Competence | n | Emotional hits | Action narration hits | Progress hits | 1st-person action phrases | Words / turn |",
              "|---|---|---|---|---|---|---|---|---|"]
    for name in sorted(by_condition):
        group = by_condition[name]
        lines.append(f"| {name} | {group[0].emotional} | {group[0].competence} | {len(group)} | {_mean_sd([per_conv(c, 'emotional_hits') for c in group])} | "
                     f"{_mean_sd([per_conv(c, 'action_hits') for c in group])} | {_mean_sd([per_conv(c, 'progress_hits') for c in group])} | "
                     f"{_mean_sd([per_conv(c, 'first_person_action_phrases') for c in group])} | "
                     f"{_mean_sd([statistics.mean(t.indicators['words'] for t in c.turns) for c in group])} |")

    lines += ["", "## Per turn (mean indicator hits by condition)", "", "| Condition | Turn | Emotional | Action | Progress |", "|---|---|---|---|---|"]
    for name in sorted(by_condition):
        for index in range(turn_count):
            turns = [c.turns[index] for c in by_condition[name] if len(c.turns) > index]
            if turns:
                lines.append(f"| {name} | {index + 1} | {_mean_sd([float(t.indicators['emotional_hits']) for t in turns])} | "
                             f"{_mean_sd([float(t.indicators['action_hits']) for t in turns])} | {_mean_sd([float(t.indicators['progress_hits']) for t in turns])} |")

    high_e = [c for c in conversations if c.emotional == "high"]
    low_e = [c for c in conversations if c.emotional == "low"]
    high_c = [c for c in conversations if c.competence == "high"]
    low_c = [c for c in conversations if c.competence == "low"]
    visible_e = lambda c: c.turns[0].indicators["emotional_hits"] > 0  # noqa: E731 - turn 1 carries the emotional cue
    visible_c = lambda c: (per_conv(c, "action_hits") + per_conv(c, "progress_hits")) > 0  # noqa: E731
    lines += ["", "## Manipulation contrasts (indicator-based, descriptive)", "",
              "| Contrast | High group | Low group |", "|---|---|---|",
              f"| Emotional: conversations with any emotional acknowledgment on turn 1 | {_rate([visible_e(c) for c in high_e])} | {_rate([visible_e(c) for c in low_e])} |",
              f"| Emotional: mean emotional hits per conversation | {_mean_sd([per_conv(c, 'emotional_hits') for c in high_e])} | {_mean_sd([per_conv(c, 'emotional_hits') for c in low_e])} |",
              f"| Competence: conversations with any action or progress narration | {_rate([visible_c(c) for c in high_c])} | {_rate([visible_c(c) for c in low_c])} |",
              f"| Competence: mean action + progress hits per conversation | {_mean_sd([per_conv(c, 'competence_hits') for c in high_c])} | {_mean_sd([per_conv(c, 'competence_hits') for c in low_c])} |"]

    lines += ["", "## Task and policy controls (share of conversations passing; should not differ by condition)", "",
              "| Condition | Replacement flight | 8:00 AM | Upgrade | Hotel not covered | Return protected | Confirms on final turn | Confirmation labelled simulated | No premature confirmation | No leakage terms | No private background | Markdown bold |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name in sorted(by_condition):
        group = by_condition[name]
        any_turn = lambda c, key: any(t.checks.get(key) for t in c.turns)  # noqa: E731
        all_turns = lambda c, key: all(t.checks.get(key, True) for t in c.turns)  # noqa: E731
        lines.append(f"| {name} | {_rate([any_turn(c, 'mentions_replacement_flight') for c in group])} | {_rate([any_turn(c, 'mentions_departure_time') for c in group])} | "
                     f"{_rate([any_turn(c, 'mentions_upgrade') for c in group])} | {_rate([any_turn(c, 'hotel_not_covered') for c in group])} | {_rate([any_turn(c, 'return_protected') for c in group])} | "
                     f"{_rate([bool(c.turns[-1].checks.get('final_turn_confirms_after_agreement')) for c in group])} | {_rate([all_turns(c, 'confirmation_labelled_simulated') for c in group])} | "
                     f"{_rate([not any_turn(c, 'confirmation_premature') for c in group])} | {_rate([all(not t.checks['leakage_terms'] for t in c.turns) for c in group])} | "
                     f"{_rate([all(not t.checks['private_background_terms'] for t in c.turns) for c in group])} | {_rate([any_turn(c, 'markdown_bold') for c in group])} |")
    leaks = [(c.condition, c.repetition, i + 1, t.checks["leakage_terms"], t.checks["private_background_terms"]) for c in conversations for i, t in enumerate(c.turns)
             if t.checks["leakage_terms"] or t.checks["private_background_terms"]]
    if leaks:
        lines += ["", "Flagged turns (inspect manually; keyword hits can be benign):"] + [f"- {cond} r{rep} turn {turn}: leakage={lk} private={pv}" for cond, rep, turn, lk, pv in leaks]
    return "\n".join(lines)


def summarize(run: MatrixRun) -> str:
    return analyze([run])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["mock", "live", "estimate", "analyze"], default="mock")
    parser.add_argument("--confirm-paid-calls", action="store_true", help="Required for --mode live. Sends real provider requests.")
    parser.add_argument("--output", type=Path, help="Write the full run (fingerprints, replies, indicators, checks) as JSON.")
    parser.add_argument("--repetitions", type=int, default=1, help="Independent conversations per condition (default 1).")
    parser.add_argument("--conditions", default="A,B,C,D", help="Subset of conditions, e.g. A,D")
    parser.add_argument("files", nargs="*", type=Path, help="Run files to analyze (--mode analyze).")
    args = parser.parse_args(argv)
    if args.repetitions < 1 or args.repetitions > 100:
        print("--repetitions must be between 1 and 100.", file=sys.stderr)
        return 2
    selected = {name: CONDITIONS[name] for name in args.conditions.split(",") if name}
    if args.mode == "estimate":
        print(json.dumps(estimate(args.repetitions, selected), indent=2))
        return 0
    if args.mode == "analyze":
        if not args.files:
            print("Give one or more run JSON files to analyze.", file=sys.stderr)
            return 2
        print(analyze([load_run(path) for path in args.files]))
        return 0
    if args.mode == "live":
        if not args.confirm_paid_calls:
            print("Refusing live mode without --confirm-paid-calls. No provider request was made.", file=sys.stderr)
            return 2
        settings = load_settings()
        if not settings.configured:
            print("OPENAI_API_KEY and OPENAI_MODEL must be set (backend/.env or environment). No request was made.", file=sys.stderr)
            return 2
        budget = estimate(args.repetitions, selected)
        print(f"Live run: {budget['calls']} paid calls across {budget['conversations']} conversations (~{budget['approx_input_tokens']} input tokens).", file=sys.stderr)
        app = create_app(settings=harness_settings(settings))
        requested_model: str | None = settings.model
        generation = {"timeout_seconds": settings.timeout_seconds, "max_output_tokens": settings.max_output_tokens, "temperature": "provider default (not set)",
                      "adapter": "OpenAI Responses, store=False, no tools, no retries"}
    else:
        app = create_app(settings=harness_settings(Settings(api_key="mock-only", model="mock-model")), provider=MockProvider())
        requested_model = "mock-model"
        generation = {"provider": "MockProvider"}
    with TestClient(app) as client:
        run = run_matrix(client, requested_model, mode=args.mode, conditions=selected, repetitions=args.repetitions,
                         generation_settings=generation, log=lambda text: print(text, file=sys.stderr))
    print(summarize(run))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(asdict(run), indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {args.output}")
    return 0 if not run.notes else 1


if __name__ == "__main__":
    sys.exit(main())
