from csat_backend.compiler import (
    FAILURE_REASONING_END,
    FAILURE_REASONING_START,
    parse_failure_annotator,
    split_failure_reasoning,
)
from csat_backend.provider import ProviderResult
from test_api import FakeProvider, chat_body, client_for


def test_split_failure_reasoning_extracts_excerpt_and_strips_trailer():
    reply = (
        "Would tomorrow work for you for the rebooking?\n\n"
        f"{FAILURE_REASONING_START}\n"
        "invoked: yes\n"
        "excerpt: Would tomorrow work for you for the rebooking?\n"
        f"{FAILURE_REASONING_END}\n"
    )
    text, report = split_failure_reasoning(reply)
    assert text == "Would tomorrow work for you for the rebooking?"
    assert report == {
        "invoked": True,
        "excerpt": "Would tomorrow work for you for the rebooking?",
    }


def test_split_failure_reasoning_handles_not_invoked_and_missing_trailer():
    text, report = split_failure_reasoning(
        "How can I help today?\n\n"
        f"{FAILURE_REASONING_START}\n"
        "invoked: no\n"
        "excerpt: none\n"
        f"{FAILURE_REASONING_END}"
    )
    assert text == "How can I help today?"
    assert report == {"invoked": False, "excerpt": None}
    assert split_failure_reasoning("Plain reply only.") == ("Plain reply only.", None)


def test_split_failure_reasoning_accepts_loose_invoked_excerpt_trailer():
    text, report = split_failure_reasoning(
        "Could you provide your booking reference again?\n\n"
        "invoked: yes\n"
        "excerpt: Could you provide your booking reference again?\n"
    )
    assert text == "Could you provide your booking reference again?"
    assert report == {
        "invoked": True,
        "excerpt": "Could you provide your booking reference again?",
    }


def test_failure_reasoning_section_is_compiled_only_when_failure_is_enabled():
    with client_for() as client:
        config = client.get("/api/defaults").json()["configuration"]
        ids_off = [s["id"] for s in client.post("/api/compile", json=config).json()["sections"]]
        assert "failure-reasoning" not in ids_off
        config["failure"]["enabled"] = True
        config["failure"]["selectedOption"] = "repeated_or_looped"
        compiled = client.post("/api/compile", json=config).json()
        ids = [s["id"] for s in compiled["sections"]]
        assert ids[-1] == "failure-reasoning"
        assert FAILURE_REASONING_START in compiled["prompt"]


class ScriptedFailureProvider(FakeProvider):
    def __init__(self, reply: str):
        super().__init__()
        self.reply = reply

    async def generate(self, *, model, instructions, history, message, directive=None):
        self.calls.append((model, instructions, history, message))
        return ProviderResult(text=self.reply, actual_model="fixture-actual")


def test_turn_directive_reminds_failure_reasoning_when_failure_is_armed():
    from csat_backend.compiler import FAILURE_REASONING_TURN, turn_directive
    from csat_backend.models import Configuration

    with client_for() as client:
        raw = client.get("/api/defaults").json()["configuration"]
    raw["failure"]["enabled"] = True
    raw["failure"]["selectedOption"] = "wrong_information"
    raw["failureRecovery"]["enabled"] = False
    config = Configuration.model_validate(raw)
    directive = turn_directive(config, [])
    assert directive == FAILURE_REASONING_TURN
    raw["failure"]["enabled"] = False
    assert turn_directive(Configuration.model_validate(raw), []) is None


def test_chat_returns_failure_reasoning_and_strips_it_from_customer_text():
    trailer = (
        "Sorry — when do you need to travel?\n\n"
        f"{FAILURE_REASONING_START}\n"
        "invoked: yes\n"
        "excerpt: when do you need to travel?\n"
        f"{FAILURE_REASONING_END}"
    )
    with client_for(ScriptedFailureProvider(trailer)) as client:
        config = client.get("/api/defaults").json()["configuration"]
        config["failure"]["enabled"] = True
        config["failure"]["selectedOption"] = "repeated_or_looped"
        compiled = client.post("/api/compile", json=config).json()
        response = client.post("/api/chat", json=chat_body(config, compiled))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"] == "Sorry — when do you need to travel?"
    assert "CSR_FAILURE_REASONING" not in body["text"]
    assert body["failureReasoning"] == {
        "invoked": True,
        "excerpt": "when do you need to travel?",
    }


def test_parse_failure_annotator_reads_two_line_report():
    assert parse_failure_annotator("invoked: yes\nexcerpt: May I have your booking reference again?") == {
        "invoked": True,
        "excerpt": "May I have your booking reference again?",
    }
    assert parse_failure_annotator("invoked: no\nexcerpt: none") == {"invoked": False, "excerpt": None}


class SequentialProvider(FakeProvider):
    def __init__(self, replies: list[str]):
        super().__init__()
        self.replies = list(replies)

    async def generate(self, *, model, instructions, history, message, directive=None):
        self.calls.append((model, instructions, history, message))
        text = self.replies.pop(0) if self.replies else "fallback"
        return ProviderResult(text=text, actual_model="fixture-actual")


def test_chat_annotates_failure_when_csr_omits_the_trailer():
    provider = SequentialProvider([
        "Could you please provide your full name and booking reference?",
        "invoked: yes\nexcerpt: Could you please provide your full name and booking reference?",
    ])
    with client_for(provider) as client:
        config = client.get("/api/defaults").json()["configuration"]
        config["failure"]["enabled"] = True
        config["failure"]["selectedOption"] = "repeated_or_looped"
        compiled = client.post("/api/compile", json=config).json()
        response = client.post("/api/chat", json=chat_body(config, compiled))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"] == "Could you please provide your full name and booking reference?"
    assert body["failureReasoning"] == {
        "invoked": True,
        "excerpt": "Could you please provide your full name and booking reference?",
    }
    assert len(provider.calls) == 2
    assert "You annotate whether a CSR chat reply" in provider.calls[1][1]
