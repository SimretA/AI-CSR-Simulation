"""Cost protection: rolling budgets, concurrency, per-client throttling, prompt size cap."""

import asyncio
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from csat_backend.app import create_app
from csat_backend.limits import ChatBudget
from csat_backend.provider import ProviderResult
from csat_backend.settings import Settings
from test_api import FakeProvider, chat_body

# Chat requests are answered only for a lookup-gated configuration.
pytestmark = pytest.mark.usefixtures("lookup_gated")


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def budget_with(**limits):
    clock = Clock()
    return ChatBudget(Settings(**limits), clock=clock), clock


def test_per_minute_and_daily_windows_roll_over():
    budget, clock = budget_with(chat_per_minute=2, chat_per_day=3, chat_per_minute_per_client=10, max_concurrent=10)
    budget.acquire("a"); budget.release(); budget.acquire("b"); budget.release()
    with pytest.raises(HTTPException) as excinfo:
        budget.acquire("c")
    assert excinfo.value.status_code == 429 and excinfo.value.headers["Retry-After"] == "60"
    clock.now += 60
    budget.acquire("c"); budget.release()
    with pytest.raises(HTTPException) as daily:
        budget.acquire("d")
    assert "daily" in daily.value.detail and int(daily.value.headers["Retry-After"]) > 60
    clock.now += 86_400
    budget.acquire("d"); budget.release()
    assert budget.snapshot()["admittedTotal"] == 4


def test_per_client_throttle_isolates_rapid_senders():
    budget, _ = budget_with(chat_per_minute=100, chat_per_day=1000, chat_per_minute_per_client=1, max_concurrent=10)
    budget.acquire("fast"); budget.release()
    with pytest.raises(HTTPException) as excinfo:
        budget.acquire("fast")
    assert "too quickly" in excinfo.value.detail
    budget.acquire("other"); budget.release()


def test_concurrency_cap_counts_in_flight_calls_only():
    budget, _ = budget_with(chat_per_minute=100, chat_per_day=1000, chat_per_minute_per_client=100, max_concurrent=1)
    budget.acquire("a")
    with pytest.raises(HTTPException) as excinfo:
        budget.acquire("b")
    assert excinfo.value.status_code == 429 and excinfo.value.headers["Retry-After"] == "5"
    budget.release()
    budget.acquire("b"); budget.release()
    assert budget.snapshot()["active"] == 0


def test_rapid_repeated_submissions_hit_429_without_reaching_the_provider(configuration):
    provider = FakeProvider()
    settings = Settings(api_key="k", model="fixture-requested", chat_per_minute=2, chat_per_day=100, chat_per_minute_per_client=5, max_concurrent=2)
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        body = chat_body(configuration, client.post("/api/compile", json=configuration).json())
        assert client.post("/api/chat", json=body).status_code == 200
        assert client.post("/api/chat", json=body).status_code == 200
        third = client.post("/api/chat", json=body)
        assert third.status_code == 429 and "Retry-After" in third.headers
        assert "key" not in third.text.lower() or "api key" not in third.text.lower()
        assert client.get("/api/limits").json()["minute"] == 2
    assert len(provider.calls) == 2


def test_provider_failures_still_count_and_release_concurrency(configuration):
    provider = FakeProvider(RuntimeError("boom"))
    settings = Settings(api_key="k", model="fixture-requested", chat_per_minute=2, max_concurrent=1)
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        body = chat_body(configuration, client.post("/api/compile", json=configuration).json())
        assert client.post("/api/chat", json=body).status_code == 502
        assert client.post("/api/chat", json=body).status_code == 502
        assert client.post("/api/chat", json=body).status_code == 429
        assert client.get("/api/limits").json()["active"] == 0
    assert len(provider.calls) == 2


def test_concurrent_requests_beyond_the_cap_are_rejected(configuration):
    gate = asyncio.Event()

    class SlowProvider:
        def __init__(self):
            self.calls = 0

        async def generate(self, *, model, instructions, history, message):
            self.calls += 1
            await gate.wait()
            return ProviderResult(text="done", actual_model="m")

    provider = SlowProvider()
    settings = Settings(api_key="k", model="fixture-requested", max_concurrent=1, chat_per_minute=10, chat_per_minute_per_client=10)
    app = create_app(settings=settings, provider=provider)
    import httpx

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
            compiled = (await client.post("/api/compile", json=configuration)).json()
            body = chat_body(configuration, compiled)
            first = asyncio.create_task(client.post("/api/chat", json=body))
            await asyncio.sleep(0.05)
            second = await client.post("/api/chat", json=body)
            gate.set()
            return (await first).status_code, second.status_code

    assert asyncio.run(run()) == (200, 429)
    assert provider.calls == 1


def test_compiled_prompt_size_cap_applies_to_chat_not_preview(configuration):
    provider = FakeProvider()
    settings = Settings(api_key="k", model="fixture-requested", max_prompt_characters=500)
    with TestClient(create_app(settings=settings, provider=provider)) as client:
        compiled = client.post("/api/compile", json=configuration)
        assert compiled.status_code == 200
        response = client.post("/api/chat", json=chat_body(configuration, compiled.json()))
        assert response.status_code == 413 and "size limit" in response.json()["detail"]
        assert client.post("/api/participant-sessions", json={"configuration": configuration}).status_code == 413
    assert provider.calls == []


@pytest.mark.parametrize("kwargs", [{"chat_per_minute": 0}, {"max_concurrent": 100}, {"chat_per_day": -1}, {"participant_max_messages": 0}])
def test_limit_settings_are_validated(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs)
