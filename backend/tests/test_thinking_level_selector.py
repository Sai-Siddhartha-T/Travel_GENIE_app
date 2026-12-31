"""Automated tests for CHITRAGUPT Automatic Thinking-Level Orchestration (all 15 criteria)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.main import app
from app.services.thinking_level_selector import (
    normalize_thinking_level,
    select_thinking_level,
    to_generate_content_thinking_level,
)


def test_01_greeting_selects_minimal() -> None:
    res = select_thinking_level("Hello!")
    assert res.thinking_level == "minimal"
    assert res.ui_label == "Quick response"
    assert res.requires_optimization is False


def test_02_simple_hotel_search_selects_low() -> None:
    res = select_thinking_level("Find hotels in Goa")
    assert res.thinking_level == "low"
    assert res.task_type == "hotel_search"
    assert res.requires_optimization is False


def test_03_destination_discovery_selects_low() -> None:
    res = select_thinking_level("Show top attractions in Jaipur")
    assert res.thinking_level == "low"
    assert res.task_type == "destination_discovery"


def test_04_four_day_itinerary_generation_selects_medium() -> None:
    res = select_thinking_level("Plan a 4-day trip from Pune to Goa with ₹30,000 budget")
    assert res.thinking_level == "medium"
    assert res.task_type == "itinerary_generation"
    assert res.requires_optimization is True
    assert res.ui_label == "Standard reasoning"


def test_05_budget_constrained_modification_selects_medium() -> None:
    res = select_thinking_level(
        "Remove the museum from day 2 and keep budget under ₹25,000",
        has_active_trip=True,
    )
    assert res.thinking_level == "medium"
    assert res.task_type == "itinerary_modification"
    assert res.requires_optimization is True


def test_06_multi_city_optimization_selects_high() -> None:
    res = select_thinking_level(
        "Optimize a multi-city itinerary covering Delhi, Agra, Jaipur, and Udaipur"
    )
    assert res.thinking_level == "high"
    assert res.task_type == "multi_city_optimization"
    assert res.requires_optimization is True
    assert res.ui_label == "Deep planning"


def test_07_conflicting_constraints_selects_high() -> None:
    res = select_thinking_level(
        "Find a 5-star luxury hotel in Goa under ₹1,500 per night with direct flight and no flying"
    )
    assert res.thinking_level == "high"
    assert res.task_type == "conflicting_constraints"
    assert res.requires_optimization is True


def test_08_ambiguous_request_falls_back_to_medium() -> None:
    res = select_thinking_level("Maybe something interesting next month")
    assert res.thinking_level == "medium"
    assert res.confidence <= 0.65


def test_09_conversation_context_influences_classification() -> None:
    # Short message alone is ambiguous/low, but inside an active plan draft date slot-fill
    # or multi-city history elevates appropriately (not based purely on message length!).
    res_draft = select_thinking_level(
        "2027-02-12 to 2027-02-15",
        plan_draft={"origin": "Shimla", "destination": "Amritsar", "missing_fields": ["departure_date"]},
    )
    assert res_draft.thinking_level == "medium"
    assert res_draft.task_type == "plan_slot_fill"

    res_hist = select_thinking_level(
        "Check again",
        has_active_trip=True,
        history=[{"role": "user", "text": "Plan a multi-city route across Delhi, Jaipur, Udaipur"}],
    )
    assert res_hist.thinking_level == "high"


def test_10_simple_followup_does_not_recreate_live_session() -> None:
    for msg in ("Thanks!", "ok", "got it", "Find cafes in Pune"):
        res = select_thinking_level(msg, has_active_trip=True)
        assert res.should_recreate_live_session is False


def test_11_and_12_complex_command_metadata_and_same_conversation() -> None:
    with TestClient(app) as client:
        r1 = client.post(
            "/api/chitragupt/command",
            json={"text": "Hello!", "current_page": "/", "language_code": "en"},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["thinking"]["thinking_level"] == "minimal"
        assert d1["thinking"]["ui_label"] == "Quick response"

        hdr = {"X-Chitragupt-Session-Token": d1["session_access_token"]}
        r2 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={
                "session_id": d1["session_id"],
                "text": "Compare hotels and flights from Shimla to Amritsar under ₹15,000",
                "current_page": "/",
                "language_code": "en",
            },
        )
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["session_id"] == d1["session_id"]
        assert d2["thinking"]["thinking_level"] == "medium"
        assert d2["thinking"]["ui_label"] == "Standard reasoning"
        assert len(d2["executed_tools"]) >= 1


def test_13_live_session_reconnection_preserves_context() -> None:
    with TestClient(app) as client:
        r1 = client.post(
            "/api/chitragupt/command",
            json={"text": "Book a trip from Shimla to Amritsar", "current_page": "/", "language_code": "en"},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        hdr = {"X-Chitragupt-Session-Token": d1["session_access_token"]}

        up = client.post(
            f"/api/chitragupt/sessions/{d1['session_id']}/thinking-level",
            headers=hdr,
            json={"text": "Optimize a multi-city itinerary across Shimla, Amritsar, Delhi, and Agra"},
        )
        assert up.status_code == 200, up.text
        du = up.json()
        assert du["session_id"] != d1["session_id"]
        assert du["thinking"]["thinking_level"] == "high"
        assert du["preserved_turns_count"] >= 2
        assert du["plan_draft"]["origin"] == "Shimla"
        assert du["plan_draft"]["destination"] == "Amritsar"


def test_14_unsupported_thinking_level_fails_safely() -> None:
    from app.services.chitragupt_command import _extract_budget_splits

    assert normalize_thinking_level("quantum_ultra_max") == "medium"
    assert normalize_thinking_level(None) == "medium"
    assert normalize_thinking_level("HIGH") == "high"
    assert to_generate_content_thinking_level("low") == "LOW"
    assert to_generate_content_thinking_level("bogus") == "MEDIUM"
    # Regression guard: trailing comma after "hotel," must not raise ValueError
    assert _extract_budget_splits("bus, value hotel, Golden Temple, budget Rs 25000") == {}
    assert _extract_budget_splits("travel ₹10,000, hotel ₹12,000, food ₹9,000, misc ₹5,000") == {
        "travel_budget_inr": 10000,
        "hotel_budget_inr": 12000,
        "food_budget_inr": 9000,
        "misc_budget_inr": 5000,
    }


def test_15_hitl_authorization_enforced_regardless_of_thinking_level() -> None:
    dep = (date.today() + timedelta(days=20)).isoformat()
    ret = (date.today() + timedelta(days=23)).isoformat()
    with TestClient(app) as client:
        tr = client.post(
            "/api/trips",
            json={
                "origin": "Shimla",
                "destination": "Amritsar",
                "departure_date": dep,
                "return_date": ret,
                "travellers": 2,
                "budget": 25000,
                "currency": "INR",
                "interests": ["Heritage"],
                "travel_mode": "DRIVE",
            },
        )
        assert tr.status_code == 202
        trip_id = tr.json()["trip_id"]
        trip_hdr = {"X-Trip-Access-Token": tr.json()["access_token"]}

        sess = client.post(
            "/api/chitragupt/sessions",
            headers=trip_hdr,
            json={"trip_id": trip_id, "language_code": "en", "current_page": f"/trips/{trip_id}/approvals"},
        ).json()
        both = {**trip_hdr, "X-Chitragupt-Session-Token": sess["session_access_token"]}

        prop = client.post(
            "/api/chitragupt/tools/execute",
            headers=both,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-prop-th",
                "tool_name": "prepare_booking_proposal",
                "arguments": {
                    "candidate_ref": "hotel-amritsar-std",
                    "provider_name": "Amritsar Express Inn",
                    "booking_type": "hotel",
                    "total_amount_inr": 5688,
                },
                "trip_id": trip_id,
            },
        )
        assert prop.status_code == 200
        pid = prop.json()["result"]["proposal_id"]

        auth_res = client.post(
            "/api/chitragupt/tools/execute",
            headers=both,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-auth-th",
                "tool_name": "authorize_booking",
                "arguments": {"proposal_id": pid},
                "trip_id": trip_id,
            },
        )
        assert auth_res.status_code == 200
        assert auth_res.json()["status"] == "awaiting_confirmation"
        assert auth_res.json()["requires_confirmation"] is True
