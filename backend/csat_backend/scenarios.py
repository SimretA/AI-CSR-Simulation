"""Load the customer scenarios written as Markdown in backend/scenario/.

Each file has a `# Scenario: <name>` title and `##` sections whose headings start with one of SECTION_FIELDS. Text between
the title and the first section is a note for researchers and is not loaded. Scenario fields without a section are empty.

A `## Lookup` section holds the lookup rule of the CSR-side text, one per line: `Lookup: <name of the record>`,
`Needs: <what the CSR is told to ask the customer for>` and `Match: <what the customer must have written>` (see README,
"Lookup-gated records"). With it the scenario is lookup-gated (promptVersion 4): the facts and the scenario policies form
one record that a model request receives only after the customer's own messages satisfy the Match line. A file without
that section loads in the earlier format, which the chat route refuses to send to a model.
"""

from pathlib import Path

from .models import Scenario
from .settings import BACKEND_ROOT

SCENARIO_DIR = BACKEND_ROOT / "scenario"
FILE_PREFIX = "customer_scenario_"
SECTION_FIELDS = {
    "customer brief": "customerBrief",
    "private customer background": "privateCustomerBackground",
    "your booking": "customerBooking",
    "customer booking": "customerBooking",
    "facts available to the csr": "facts",
    "scenario policies": "policies",
    "lookup": "lookup",
}
RULE_LINES = ("Lookup:", "Needs:", "Match:")
DEFAULT_LOOKUP = "Case record"


def parse_scenario(path: Path) -> Scenario:
    title, *sections = path.read_text(encoding="utf-8-sig").split("\n## ")
    fields = {"customerBrief": "", "facts": "", "policies": "", "requiredInformation": "", "permittedAssistance": "",
              "researcherChecklist": "", "lookup": ""}
    for section in sections:
        heading, _, body = section.partition("\n")
        field = next((name for prefix, name in SECTION_FIELDS.items() if heading.lower().startswith(prefix)), None)
        if field is not None:
            fields[field] = body.strip()
    name = title.splitlines()[0].removeprefix("# ").removeprefix("Scenario:").strip()
    scenario_id = path.stem.removeprefix(FILE_PREFIX).replace("_", "-")
    lookup = fields.pop("lookup")
    if not lookup:
        # promptVersion 3 keeps the participant-only customer brief out of the CSR prompt.
        return Scenario(id=scenario_id, name=name, promptVersion=3, **fields)
    # Lookup-gated: everything the CSR is given about the case is one record section under the file's lookup rule. The
    # scenario policies name case details too (flights, amounts, confirmation numbers), so they are part of that record,
    # under the label they had in the earlier format.
    rules = [line.strip() for line in lookup.splitlines() if line.strip().startswith(RULE_LINES)]
    title = next((line.partition(":")[2].strip() for line in rules if line.startswith("Lookup:")), "") or DEFAULT_LOOKUP
    record = [f"## {title}", *rules, "", fields["facts"]]
    if fields["policies"]:
        record += ["", "Scenario-specific rules:", fields["policies"]]
    fields.update(facts="\n".join(record), policies="")
    return Scenario(id=scenario_id, name=name, promptVersion=4, **fields)


def load_scenarios() -> list[Scenario]:
    return [parse_scenario(path) for path in sorted(SCENARIO_DIR.glob("*.md"))]
