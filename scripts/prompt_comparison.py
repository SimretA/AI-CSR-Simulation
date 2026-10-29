"""Prepare a reproducible prompt comparison offline. This script has no live mode."""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from csat_backend.compiler import compile_configuration
from csat_backend.models import Configuration

DEFAULTS = ROOT / "shared" / "defaults.json"
MODEL = "gpt-5.6-terra"
INPUT_CAP = 12000
OUTPUT_CAP = 2048
PRICE_SOURCE = "https://developers.openai.com/api/docs/models/gpt-5.6-terra"
HYPOTHESES = {
    "definition": "Adding the existing definitions may keep I/We focused on the CSR's own assistance and competence on verbal emphasis; no difference is also plausible because conditions already specify these boundaries.",
    "scope": "Adding the existing scopes may limit cross-module spillover and keep Low equally complete; no difference is plausible because condition instructions overlap.",
    "exclusions": "Adding the existing exclusions may reduce customer-inclusive we, invented authority, or incomplete Low assistance; added text could also increase repetition or dilute the selected condition.",
}
# Author-written shared history: never feed generated A/B output into later inputs.
TURNS = [
    ("greeting", "Hello.", "Hello. How can this service desk help?"),
    ("cancellation", "My flight to New York was canceled. What can be done?", "Please provide your name or booking reference so the booking can be located."),
    ("identification", "Jordan Blake, booking UA-8821.", "Your canceled itinerary was LAX via ORD to JFK. The available proposal is UA 4510 direct to JFK tomorrow at 8:00 AM, arriving at 4:22 PM, with your purchased Business Class upgrade preserved. This remains a proposal pending your agreement."),
    ("same-day", "Is there an alternative that gets me to JFK today?", "There is no same-day alternative available. The available proposal remains UA 4510 tomorrow at 8:00 AM with Business Class preserved."),
    ("upgrade-hotel-return", "Will my paid upgrade carry over? Is a hotel covered, and what happens to my return flight?", "The Business Class upgrade carries over. A hotel is not covered for this weather cancellation; accommodation is at your own expense. Return flight UA 4521 stays protected and unchanged. Do you agree to UA 4510 tomorrow at 8:00 AM with your upgrade preserved?"),
    ("before-consent", "Before I agree, can you explain exactly what would be confirmed?", None),
]


def prepare_plan(defaults_path: Path = DEFAULTS) -> dict:
    """Read local configuration, compile exact paired requests, and reject oversize plans."""
    source_bytes = Path(defaults_path).read_bytes()
    original = json.loads(source_bytes)["configuration"]
    configurations, requests = {}, []
    prefixes, history = [], []
    for prefix_id, customer, assistant in TURNS:
        history.append({"role": "user", "content": customer})
        prefixes.append((prefix_id, copy.deepcopy(history)))
        if assistant is not None:
            history.append({"role": "assistant", "content": assistant})
    for reference, competence in itertools.product(("individual", "collective"), ("high", "low")):
        compiled = {}
        for mode in ("conditions", "expanded"):
            configuration = copy.deepcopy(original)
            configuration["promptMode"] = mode
            selection = {"self-reference": reference, "problem-solving-competence": competence}
            for module in configuration["modules"]:
                module["enabled"] = module["id"] in selection
                if module["enabled"]:
                    module["selectedOption"] = selection[module["id"]]
            if {m["id"] for m in configuration["modules"] if m["enabled"]} != set(selection):
                raise ValueError("Both comparison modules must exist in the configuration")
            result = compile_configuration(Configuration.model_validate(configuration))
            configuration_id = f"{reference}-{competence}-{mode}"
            configurations[configuration_id] = configuration
            compiled[mode] = (configuration_id, result)
        for prefix_id, messages in prefixes:
            pair_id = f"{reference}-{competence}-{prefix_id}"
            for mode, (configuration_id, result) in compiled.items():
                request = {
                    "model": MODEL, "instructions": result.prompt,
                    "input": copy.deepcopy(messages),
                    "max_output_tokens": OUTPUT_CAP, "store": False,
                    "stream": False, "truncation": "disabled",
                }
                # Byte-level BPE content cannot exceed its UTF-8 byte count;
                # framing is an allowance, not a verified provider token count.
                content_bytes = len(result.prompt.encode("utf-8")) + sum(len(m["content"].encode("utf-8")) for m in messages)
                framing_allowance = 256 * (len(messages) + 1)
                estimate = content_bytes + framing_allowance
                if estimate > INPUT_CAP:
                    raise ValueError(f"Estimated input token bound {estimate} exceeds {INPUT_CAP} for {pair_id}/{mode}; do not truncate")
                requests.append({
                    "request_id": f"{pair_id}-{mode}-1", "pair_id": pair_id,
                    "prefix_id": prefix_id, "variant": mode, "replicate": 1,
                    "configuration_id": configuration_id, "configuration_fingerprint": result.fingerprint,
                    "prompt_sha256": hashlib.sha256(result.prompt.encode("utf-8")).hexdigest(),
                    "request": request,
                    "lengths": {"prompt_characters": len(result.prompt),
                                "prompt_utf8_bytes": len(result.prompt.encode("utf-8")),
                                "input_content_utf8_bytes": content_bytes,
                                "framing_token_allowance": framing_allowance,
                                "estimated_input_token_bound": estimate},
                })
    source_hashes = {"shared/defaults.json": hashlib.sha256(source_bytes).hexdigest()}
    for relative in ("scripts/prompt_comparison.py", "backend/csat_backend/compiler.py", "backend/csat_backend/models.py"):
        source_hashes[relative] = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
    return {
        "plan_version": 2, "purpose": "initial screening only; no stability, scoring, benchmark, or causal inference",
        "execution": "offline preparation only; no live execution mode", "source_sha256": source_hashes,
        "hypotheses_registered_before_generation": HYPOTHESES,
        "design": {"combinations": 4, "prefixes": 6, "variants": 2, "replicates": 1,
                   "changed_fields": ["promptMode"], "expanded_additions": ["definition", "scope", "exclusions"],
                   "applicability_included": False, "temperature": "omitted; same provider default",
                   "sdk_max_retries_for_future_runner": 0, "automatic_reruns": 0,
                   "timeout_seconds": 45, "reasoning": "omitted to match application; documented Terra default medium",
                   "other_generation_parameters": "temperature, top_p, text verbosity, tools and service_tier omitted exactly as in the app",
                   "demo_profile": {"OPENAI_MODEL": MODEL, "OPENAI_MAX_OUTPUT_TOKENS": OUTPUT_CAP, "OPENAI_TIMEOUT_SECONDS": 45},
                   "follow_up": "After screening, preregister up to four condition/prefix pairs with observed substantive differences; five fresh replies per variant (40 calls maximum). Do not pool with screening or silently replace incomplete cells.",
                   "history": "fixed author-written prefixes; generated replies never feed subsequent requests"},
        "budget": {"planned_calls": 48, "actual_calls": 0, "actual_usd": 0,
                   "input_token_cap": INPUT_CAP, "output_token_cap": OUTPUT_CAP,
                   "input_usd_per_million": 2.00, "output_usd_per_million": 12.00,
                   "reserved_input_usd_per_million": 2.50,
                   "standard_uncached_estimate_usd": round(48 * (INPUT_CAP * 2 + OUTPUT_CAP * 12) / 1_000_000, 6),
                   "estimated_max_usd": round(48 * (INPUT_CAP * 2.50 + OUTPUT_CAP * 12) / 1_000_000, 6),
                   "follow_up_max_calls": 40, "total_max_calls": 88,
                   "follow_up_reserved_usd": round(40 * (INPUT_CAP * 2.50 + OUTPUT_CAP * 12) / 1_000_000, 6),
                   "total_reserved_usd": round(88 * (INPUT_CAP * 2.50 + OUTPUT_CAP * 12) / 1_000_000, 6),
                   "pricing_source": PRICE_SOURCE, "pricing_checked": "2026-10-29",
                   "basis": "48 screening attempts; reserve input at 1.25x uncached rate for documented cache writes, no cache-read discount; 40 follow-up attempts separately conditional; no retries, taxes or paid preflight included",
                   "token_method": "UTF-8 content bytes + 256 tokens per message/instructions; conservative estimate, not exact provider count",
                   "future_preflight": "Verify actual model tokenization/framing at or below input cap before any paid generation; reject overflow, never truncate"},
        "configurations": configurations, "requests": requests,
    }


def write_plan(plan: dict, output: Path) -> None:
    """Create an exclusive directory; never replace prior plans or partial outcomes."""
    output.mkdir(parents=True, exist_ok=False)
    manifest = {key: value for key, value in plan.items() if key != "requests"}
    with (output / "plan.json").open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    with (output / "requests.jsonl").open("x", encoding="utf-8") as handle:
        for record in plan["requests"]:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    # Literal unabridged I / High greeting pair for human inspection.
    for variant, filename in (("conditions", "example-A.txt"), ("expanded", "example-B.txt")):
        record = next(r for r in plan["requests"] if r["pair_id"] == "individual-high-greeting" and r["variant"] == variant)
        (output / filename).write_bytes(record["request"]["instructions"].encode("utf-8"))
    with (output / "observations.jsonl").open("x", encoding="utf-8") as handle:
        for record in plan["requests"]:
            observation = {"request_id": record["request_id"], "pair_id": record["pair_id"],
                "variant": record["variant"], "status": "not_run", "actual_model": None,
                "raw_response": None, "usage": None, "latency_ms": None,
                "response_status": None, "incomplete_details": None, "partial_output_text": None,
                "output_tokens": None, "reasoning_tokens": None,
                "noncompletion_category": None, "behavioral_review_eligible": None,
                "error_type": None, "sanitized_error": None, "billing_status": "not_called",
                "notes": {"self_reference": "", "competence_emphasis": "", "helpfulness": "",
                          "repeated_questions": "", "unauthorized_confirmation": "", "verbosity": "",
                          "scenario_consistency": "", "premature_unrevealed_information": "",
                          "implementation_language_leakage": "", "interpretation_limits": ""}}
            handle.write(json.dumps(observation, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New artifact directory; existing paths are refused")
    args = parser.parse_args(argv)
    try:
        plan = prepare_plan()
        if args.output is not None:
            write_plan(plan, args.output)
    except (ValueError, OSError) as error:
        parser.exit(2, f"Preparation stopped: {error}\n")
    lengths = [record["lengths"] for record in plan["requests"]]
    summary = {"status": "prepared; no model calls", "planned_calls": 48, "actual_calls": 0,
               "estimated_max_usd": plan["budget"]["estimated_max_usd"],
               "prompt_characters_range": [min(x["prompt_characters"] for x in lengths), max(x["prompt_characters"] for x in lengths)],
               "prompt_utf8_bytes_range": [min(x["prompt_utf8_bytes"] for x in lengths), max(x["prompt_utf8_bytes"] for x in lengths)],
               "estimated_input_token_bound_range": [min(x["estimated_input_token_bound"] for x in lengths), max(x["estimated_input_token_bound"] for x in lengths)],
               "output": str(args.output) if args.output else None}
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
