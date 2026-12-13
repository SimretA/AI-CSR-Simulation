from csat_backend.scenarios import load_scenarios
from test_api import client_for


def test_markdown_scenarios_expose_participant_booking_and_private_background():
    scenarios = {s.id: s for s in load_scenarios()}
    assert set(scenarios) >= {"airline-itinerary", "missing-items", "lost-package", "online-order"}
    for scenario in scenarios.values():
        assert scenario.customerBooking and scenario.customerBooking.strip()
        assert scenario.privateCustomerBackground and scenario.privateCustomerBackground.strip()

    airline = scenarios["airline-itinerary"]
    assert "MA-7730" in airline.customerBooking and "14A" in airline.customerBooking
    assert "wedding" in airline.privateCustomerBackground
    # CSR-only availability stays out of the participant booking card.
    assert "still open" not in airline.customerBooking
    assert "23A and 23B" not in airline.customerBooking


def test_participant_booking_and_private_background_stay_out_of_the_csr_prompt():
    airline = next(s for s in load_scenarios() if s.id == "airline-itinerary")
    with client_for() as client:
        config = client.get("/api/defaults").json()["configuration"]
        config["scenario"] = airline.model_dump(mode="json")
        compiled = client.post("/api/compile", json=config).json()
    prompt = compiled["prompt"]
    assert "sister's wedding" not in prompt
    assert "What you know from your confirmation" not in prompt
    assert "you may ask whether you're talking to a bot" not in prompt.lower()
    # CSR facts still include operational seat detail.
    assert "14A" in prompt and "23A and 23B are open" in prompt
