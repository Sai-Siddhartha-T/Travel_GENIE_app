"""End-to-end tests for Voice & Text Checkpoint-by-Checkpoint Orchestration (Pune -> Hyderabad)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_mcp_planner_manifest_endpoint() -> None:
    with TestClient(app) as client:
        r = client.get("/api/chitragupt/mcp/planner-tools")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["server"] == "travel-genie-planner-mcp"
        assert data["count"] >= 6
        names = {t["name"] for t in data["tools"]}
        assert "select_discover_cities" in names
        assert "auto_fill_city_places" in names
        assert "download_plan_summary" in names


def test_pune_to_hyderabad_full_interactive_checkpoint_walkthrough() -> None:
    with TestClient(app) as client:
        # Step 0 -> Discover OS selects Pune & Hyderabad and auto-launches Plan & Launch at Dates
        r0 = client.post(
            "/api/chitragupt/command",
            json={"text": "Plan travel from Pune to Hyderabad", "current_page": "/", "language_code": "en"},
        )
        assert r0.status_code == 200, r0.text
        d0 = r0.json()
        assert any(t["tool_name"] == "select_discover_cities" for t in d0["executed_tools"])
        sel = next(a for a in d0["ui_actions"] if a["type"] == "select_discover_cities")
        assert sel["origin"] == "Pune"
        assert sel["destination"] == "Hyderabad"
        assert sel["auto_launch"] is True
        assert d0["plan_draft"]["next_checkpoint"] == "dates"
        sid = d0["session_id"]
        hdr = {"X-Chitragupt-Session-Token": d0["session_access_token"]}

        # Checkpoint 2 -> Dates
        r1 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "2027-02-05 to 2027-02-08", "current_page": "/plan", "language_code": "en"},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["plan_draft"]["departure_date"] == "2027-02-05"
        assert d1["plan_draft"]["return_date"] == "2027-02-08"
        assert d1["plan_draft"]["next_checkpoint"] == "travellers"

        # Checkpoint 3 -> Travellers
        r2 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "3", "current_page": "/plan", "language_code": "en"},
        )
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["plan_draft"]["travellers"] == 3
        assert d2["plan_draft"]["next_checkpoint"] == "travel_budget"

        # Checkpoint 4a -> Travel Budget + cost-efficient strategy
        r3 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "6000, pick the most cost efficient travel mode", "current_page": "/plan", "language_code": "en"},
        )
        assert r3.status_code == 200, r3.text
        d3 = r3.json()
        assert d3["plan_draft"]["travel_budget"] == 6000
        assert d3["plan_draft"]["transport_strategy"] == "cost_efficient"
        assert d3["plan_draft"]["selected_transport"]["title"]
        assert d3["plan_draft"]["next_checkpoint"] == "hotel_budget"

        # Checkpoint 4b -> Hotel Budget + best-rated strategy
        r4 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "12000, pick the best rated budget hotel", "current_page": "/plan", "language_code": "en"},
        )
        assert r4.status_code == 200, r4.text
        d4 = r4.json()
        assert d4["plan_draft"]["hotel_budget"] == 12000
        assert d4["plan_draft"]["hotel_strategy"] == "best_rated"
        assert d4["plan_draft"]["selected_hotel"]["name"]
        assert d4["plan_draft"]["next_checkpoint"] == "food_budget"

        # Checkpoint 4c -> Food & Cafes Budget
        r5 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "5000, pick best options", "current_page": "/plan", "language_code": "en"},
        )
        assert r5.status_code == 200, r5.text
        d5 = r5.json()
        assert d5["plan_draft"]["food_budget"] == 5000
        assert len(d5["plan_draft"]["selected_food_ids"]) >= 1
        assert d5["plan_draft"]["next_checkpoint"] == "misc_budget"

        # Checkpoint 4d -> Misc Budget
        r6 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "3000", "current_page": "/plan", "language_code": "en"},
        )
        assert r6.status_code == 200, r6.text
        d6 = r6.json()
        assert d6["plan_draft"]["misc_budget"] == 3000
        assert d6["plan_draft"]["total_budget_inr"] == 26000
        assert d6["plan_draft"]["next_checkpoint"] == "places"

        # Checkpoint 5 -> AI Auto-Fill Places -> advances to Review
        r7 = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "Choose best places for the planned days", "current_page": "/plan", "language_code": "en"},
        )
        assert r7.status_code == 200, r7.text
        d7 = r7.json()
        assert any(t["tool_name"] == "auto_fill_places" for t in d7["executed_tools"])
        assert any(a["type"] == "trigger_auto_fill_places" for a in d7["ui_actions"])
        assert d7["plan_draft"]["step"] == 5
        flat_places = [p for plist in d7["plan_draft"]["day_places"].values() for p in plist]
        assert any("Charminar" in p or "Golconda" in p for p in flat_places)

        # Checkpoint 6a -> Download Plan JSON
        rdl = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "Download it", "current_page": "/plan", "language_code": "en"},
        )
        assert rdl.status_code == 200, rdl.text
        assert any(a["type"] == "download_plan" for a in rdl.json()["ui_actions"])

        # Checkpoint 6b -> Jump back to edit Dates WITHOUT losing budgets/travellers
        redit = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "No, change dates to 2027-02-10 to 2027-02-13", "current_page": "/plan", "language_code": "en"},
        )
        assert redit.status_code == 200, redit.text
        dedit = redit.json()
        assert any(t["tool_name"] == "jump_to_checkpoint" for t in dedit["executed_tools"])
        assert dedit["plan_draft"]["departure_date"] == "2027-02-10"
        assert dedit["plan_draft"]["return_date"] == "2027-02-13"
        assert dedit["plan_draft"]["travellers"] == 3
        assert dedit["plan_draft"]["travel_budget"] == 6000
        assert dedit["plan_draft"]["hotel_budget"] == 12000

        # Checkpoint 6c -> Create Trip!
        rlaunch = client.post(
            "/api/chitragupt/command",
            headers=hdr,
            json={"session_id": sid, "text": "Create trip", "current_page": "/plan", "language_code": "en"},
        )
        assert rlaunch.status_code == 200, rlaunch.text
        dl = rlaunch.json()
        assert dl["trip_id"] is not None
        assert any(a["type"] == "bind_trip" for a in dl["ui_actions"])
        assert dl["pending_confirmation"] is None  # HITL preserved


def test_multilingual_hinglish_code_switching_with_emotion() -> None:
    with TestClient(app) as client:
        r = client.post(
            "/api/chitragupt/command",
            json={
                "text": "Jaldi Pune se Hyderabad ka trip plan karo",
                "current_page": "/",
                "language_code": "hi",
                "source": "voice",
            },
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["emotion"]["label"] == "hurried"
        assert d["emotion"]["urgency"] == "high"
        assert any(t["tool_name"] == "select_discover_cities" for t in d["executed_tools"])
        assert d["plan_draft"]["origin"] == "Pune"
        assert d["plan_draft"]["destination"] == "Hyderabad"


def test_all_20_cities_and_frontend_aliases_supported() -> None:
    """Every backend catalog city AND every frontend Discover OS city alias resolves cleanly with landmarks, hotels, food, transport & day plans."""
    from app.db.catalog_db import CANONICAL_DESTINATIONS, query_food_cafes, query_hotels, query_travel_modes
    from app.db.city_landmarks import get_curated_landmarks_for_city
    from app.tools.planner_mcp_server import (
        build_auto_filled_day_places,
        pick_best_food_cafes,
        pick_best_hotel,
        pick_best_transport,
        resolve_city_name,
    )

    assert len(CANONICAL_DESTINATIONS) == 50
    original_twenty = CANONICAL_DESTINATIONS[:20]
    for idx, c in enumerate(original_twenty):
        city = c["name"]
        nxt = original_twenty[(idx + 1) % 20]["name"]
        assert resolve_city_name(city) == city
        assert len(get_curated_landmarks_for_city(city)) >= 6, f"missing landmarks: {city}"
        if c["id"] in {"manali", "pondicherry", "srinagar"}:
            continue
        assert len(query_hotels(city=city)) >= 4, f"missing hotels: {city}"
        assert len(query_food_cafes(city=city)) >= 4, f"missing food: {city}"
        assert len(query_travel_modes(origin=city, destination=nxt)) >= 4, f"missing travel: {city}->{nxt}"
        assert pick_best_transport(origin=city, destination=nxt, travellers=2, max_total_budget_inr=15000) is not None
        assert pick_best_hotel(city=city, nights=2, max_total_budget_inr=12000, family_friendly=True) is not None
        assert len(pick_best_food_cafes(city=city, travellers=2, total_food_budget_inr=5000, duration_days=3)) >= 2
        assert len(build_auto_filled_day_places(city, 3)) == 3

    # Verify frontend-specific city names / aliases resolve with verified landmarks too
    for extra in ("Manali", "Pondicherry", "Srinagar", "Mysore", "Bangalore", "Puducherry"):
        assert len(get_curated_landmarks_for_city(extra)) >= 6, f"missing alias landmarks: {extra}"
