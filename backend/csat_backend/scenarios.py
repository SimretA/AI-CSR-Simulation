"""Load the customer scenarios written as Markdown in backend/scenario/.

Each file has a `# Scenario: <name>` title and `##` sections whose headings start with one of SECTION_FIELDS. Text between
the title and the first section is a note for researchers and is not loaded. Scenario fields without a section are empty.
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
}


def parse_scenario(path: Path) -> Scenario:
    title, *sections = path.read_text(encoding="utf-8-sig").split("\n## ")
    fields = {"customerBrief": "", "facts": "", "policies": "", "requiredInformation": "", "permittedAssistance": "",
              "researcherChecklist": ""}
    for section in sections:
        heading, _, body = section.partition("\n")
        field = next((name for prefix, name in SECTION_FIELDS.items() if heading.lower().startswith(prefix)), None)
        if field is not None:
            fields[field] = body.strip()
    name = title.splitlines()[0].removeprefix("# ").removeprefix("Scenario:").strip()
    scenario_id = path.stem.removeprefix(FILE_PREFIX).replace("_", "-")
    # promptVersion 3 keeps the participant-only customer brief out of the CSR prompt.
    return Scenario(id=scenario_id, name=name, promptVersion=3, **fields)


def load_scenarios() -> list[Scenario]:
    return [parse_scenario(path) for path in sorted(SCENARIO_DIR.glob("*.md"))]
