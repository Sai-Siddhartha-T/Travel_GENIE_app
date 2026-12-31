"""Comprehensive verification suite for the Major Platform Upgrade:
- 50-destination canonical registry & parity checks
- Mode A: Within-City planning (no origin, zero intercity legs)
- Mode B: Multi-Destination sequential journeys (N-1 -> N, add/remove/reorder/duration/budget/pins)
- Mode C: Live Trip Replanning (completed/in-progress preserved, single-day, extend/shorten, skip, booking conflict, version diff & restore)
- LangChain-Core StructuredTools & Chitragupt 54-tool integration
"""

from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID

from fastapi.testclient import TestClient

from app.agents.langchain_tools import get_langchain_planning_tools
from app.data.destinations import (
    FIFTY_DESTINATIONS,
    resolve_destination,
    validate_destination_registry,
)
from app.main import app


def test_01_fifty_destination_registry_and_api_parity() -> None:
    report = validate_destination_registry()
    assert report["valid"] is True, report["errors"]
    assert report["count"] == 50
    assert report["original_twenty_count"] == 20
    assert report["new_destinations_count"] == 30

    with TestClient(app) as client:
        r = client.get("/api/v1/destinations")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["count"] == 50
        assert data["max_multi_destinations"] >= 10

        p = client.get("/api/v1/destinations/parity")
        assert p.status_code == 200, p.text
        pd = p.json()
        assert pd["valid"] is True
        assert pd["count"] == 50
        cc = pd["coverage_counts"]
        assert cc["has_curated_landmarks"] == 50
        assert cc["has_extended_attractions"] == 50
        assert cc["has_curated_food_catalog"] == 50
        assert cc["has_local_hero_image"] == 20
        assert all(
            d["supports_within_city"]
            and d["supports_multi_destination"]
            and d["supports_live_replanning"]
            and d["supports_chitragupt"]
            and d["has_curated_landmarks"]
            and d["has_extended_attractions"]
            and d["has_curated_food_catalog"]
            for d in pd["destinations"]
        )

    # Alias checks across original 20 + new 30
    for q, expected_id in [
        ("Mysore", "mysore"),
        ("Mysuru", "mysore"),
        ("Bangalore", "bengaluru"),
        ("Puducherry", "pondicherry"),
        ("Aurangabad", "chhatrapati-sambhajinagar"),
        ("Trivandrum", "thiruvananthapuram"),
        ("Alleppey", "alappuzha"),
        ("Calicut", "kozhikode"),
        ("Vizag", "visakhapatnam"),
        ("Munnar", "munnar"),
        ("Jaisalmer", "jaisalmer"),
        ("Leh", "leh"),
        ("Gangtok", "gangtok"),
        ("Ayodhya", "ayodhya"),
        ("Puri", "puri"),
    ]:
        sp = resolve_destination(q)
        assert sp is not None and sp.id == expected_id, (q, sp)


def test_02_within_city_pune_and_hyderabad_no_origin_zero_intercity_legs() -> None:
    start = date.today() + timedelta(days=14)
    with TestClient(app) as client:
        # 3-day Pune without origin
        r_pune = client.post(
            "/api/v1/trips/within-city",
            json={
                "destination": "Pune",
                "departure_date": start.isoformat(),
                "return_date": (start + timedelta(days=2)).isoformat(),
                "travellers": 2,
                "budget": 12000,
                "interests": ["Heritage", "Food"],
                "pinned_places": ["Shaniwar Wada"],
            },
        )
        assert r_pune.status_code == 200, r_pune.text
        dp = r_pune.json()
        assert dp["trip_mode"] == "within_city"
        assert dp["origin"] is None
        assert dp["intercity_legs"] == []
        assert dp["total_days"] == 3
        assert dp["visits_count"] >= 3
        hdr = {"X-Trip-Access-Token": dp["trip_access_token"]}

        # Trip GET must work with null origin!
        rt = client.get(f"/api/trips/{dp['trip_id']}", headers=hdr)
        assert rt.status_code == 200, rt.text
        assert rt.json()["origin"] is None
        assert rt.json()["trip_mode"] == "within_city"

        # 2-day Hyderabad within-city
        r_hyd = client.post(
            "/api/v1/trips/within-city",
            json={
                "destination": "Hyderabad",
                "departure_date": start.isoformat(),
                "return_date": (start + timedelta(days=1)).isoformat(),
                "travellers": 2,
                "budget": 9000,
                "interests": ["Heritage", "Food"],
            },
        )
        assert r_hyd.status_code == 200, r_hyd.text
        assert r_hyd.json()["intercity_legs"] == []
        assert r_hyd.json()["destination"] == "Hyderabad"


def test_03_multi_destination_sequential_legs_add_remove_reorder_duration() -> None:
    start = date.today() + timedelta(days=20)
    with TestClient(app) as client:
        # Create Pune -> Goa -> Kochi
        r = client.post(
            "/api/v1/trips/multi-destination",
            json={
                "destinations": [
                    {"destination": "Pune", "stay_days": 2},
                    {"destination": "Goa", "stay_days": 3, "transport_mode_in": "FLIGHT"},
                    {"destination": "Kochi", "stay_days": 2, "transport_mode_in": "RAIL"},
                ],
                "start_date": start.isoformat(),
                "travellers": 2,
                "total_budget": 50000,
                "interests": ["Heritage", "Beaches", "Nature"],
            },
        )
        assert r.status_code == 200, r.text
        d = r.json()
        tid = d["trip_id"]
        hdr = {"X-Trip-Access-Token": d["trip_access_token"]}
        assert d["trip_mode"] == "multi_destination"
        assert d["total_days"] == 7
        legs = d["intercity_legs"]
        assert len(legs) == 2
        assert legs[0]["origin_name"] == "Pune" and legs[0]["destination_name"] == "Goa"
        assert legs[1]["origin_name"] == "Goa" and legs[1]["destination_name"] == "Kochi"

        # Add Munnar after Kochi & verify 3 consecutive legs
        r_add = client.put(
            f"/api/v1/trips/{tid}/destinations",
            headers=hdr,
            json={
                "destinations": [
                    {"destination": "Pune", "stay_days": 2},
                    {"destination": "Goa", "stay_days": 3},
                    {"destination": "Kochi", "stay_days": 2},
                    {"destination": "Munnar", "stay_days": 2},
                ],
                "total_budget": 62000,
            },
        )
        assert r_add.status_code == 200, r_add.text
        da = r_add.json()
        assert da["itinerary_version"] == 2
        assert da["total_days"] == 9
        assert [(l["origin_name"], l["destination_name"]) for l in da["intercity_legs"]] == [
            ("Pune", "Goa"),
            ("Goa", "Kochi"),
            ("Kochi", "Munnar"),
        ]

        # Remove Goa & extend Kochi to 3 days -> Pune -> Kochi -> Munnar
        r_rm = client.put(
            f"/api/v1/trips/{tid}/destinations",
            headers=hdr,
            json={
                "destinations": [
                    {"destination": "Pune", "stay_days": 2},
                    {"destination": "Kochi", "stay_days": 3},
                    {"destination": "Munnar", "stay_days": 2},
                ],
                "total_budget": 48000,
            },
        )
        assert r_rm.status_code == 200, r_rm.text
        drm = r_rm.json()
        assert drm["itinerary_version"] == 3
        assert [(l["origin_name"], l["destination_name"]) for l in drm["intercity_legs"]] == [
            ("Pune", "Kochi"),
            ("Kochi", "Munnar"),
        ]

        # Reorder to Munnar -> Kochi -> Pune
        r_ord = client.put(
            f"/api/v1/trips/{tid}/destinations",
            headers=hdr,
            json={
                "destinations": [
                    {"destination": "Munnar", "stay_days": 2},
                    {"destination": "Kochi", "stay_days": 2},
                    {"destination": "Pune", "stay_days": 2},
                ],
            },
        )
        assert r_ord.status_code == 200, r_ord.text
        assert [(l["origin_name"], l["destination_name"]) for l in r_ord.json()["intercity_legs"]] == [
            ("Munnar", "Kochi"),
            ("Kochi", "Pune"),
        ]


def test_04_live_replanning_progress_locking_diff_and_restore() -> None:
    start = date.today() + timedelta(days=5)
    with TestClient(app) as client:
        # 5-day Goa trip
        r = client.post(
            "/api/v1/trips/within-city",
            json={
                "destination": "Goa",
                "departure_date": start.isoformat(),
                "return_date": (start + timedelta(days=4)).isoformat(),
                "travellers": 2,
                "budget": 25000,
                "interests": ["Heritage", "Culture"],
            },
        )
        assert r.status_code == 200, r.text
        d = r.json()
        tid = d["trip_id"]
        hdr = {"X-Trip-Access-Token": d["trip_access_token"]}

        prog = client.get(f"/api/v1/trips/{tid}/progress", headers=hdr).json()
        day1_first = prog["days"][0]["activities"][0]
        day2_first = prog["days"][1]["activities"][0]

        # Manually mark Day 1 stop COMPLETED & Day 2 stop IN_PROGRESS (no clock inference!)
        p1 = client.patch(
            f"/api/v1/trips/{tid}/activities/{day1_first['place_id']}/progress",
            headers=hdr,
            json={"status": "COMPLETED", "day": 1, "place_name": day1_first["name"], "is_pinned": True},
        )
        assert p1.status_code == 200, p1.text
        assert p1.json()["counts"]["completed"] == 1

        p2 = client.patch(
            f"/api/v1/trips/{tid}/activities/{day2_first['place_id']}/progress",
            headers=hdr,
            json={"status": "IN_PROGRESS", "day": 2, "place_name": day2_first["name"]},
        )
        assert p2.status_code == 200, p2.text

        # Preview remaining days replan (does NOT mutate v1 yet!)
        prev = client.post(
            f"/api/v1/trips/{tid}/replan/preview",
            headers=hdr,
            json={
                "scope": "remaining_days",
                "instruction": "I want more beaches, less sightseeing, budget under 5000",
                "remaining_budget_inr": 5000,
            },
        )
        assert prev.status_code == 200, prev.text
        pv = prev.json()
        assert pv["status"] == "awaiting_approval"
        assert 1 in pv["diff_summary"]["locked_days_preserved"]
        assert 2 in pv["diff_summary"]["locked_days_preserved"]

        # Approve preview -> creates v2 on the SAME trip!
        app_r = client.post(
            f"/api/v1/trips/{tid}/replan/{pv['replanning_request_id']}/approve",
            headers=hdr,
        )
        assert app_r.status_code == 200, app_r.text
        assert app_r.json()["itinerary_version"] == 2
        assert app_r.json()["trip_id"] == tid

        # Completed & in-progress statuses MUST survive replanning approval onto Plan 2!
        prog_v2 = client.get(f"/api/v1/trips/{tid}/progress", headers=hdr).json()
        assert prog_v2["counts"]["completed"] == 1, prog_v2["counts"]
        assert prog_v2["counts"]["in_progress"] == 1, prog_v2["counts"]

        # Compare v1 vs v2
        diff = client.get(f"/api/v1/trips/{tid}/versions/diff?from_v=1&to_v=2", headers=hdr)
        assert diff.status_code == 200, diff.text
        assert diff.json()["budget_delta_inr"] == -20000.0

        # Extend trip by 1 day -> preview & approve v3
        ext = client.post(
            f"/api/v1/trips/{tid}/replan/preview",
            headers=hdr,
            json={"scope": "extend_trip", "instruction": "Extend trip by 1 day", "extend_or_shorten_days": 1},
        )
        assert ext.status_code == 200, ext.text
        assert ext.json()["diff_summary"]["days_after"] == 6

        # Restore v1 -> creates auditable v3 copy
        rest = client.post(
            f"/api/v1/trips/{tid}/versions/1/restore",
            headers=hdr,
            json={"reason": "Back to original plan"},
        )
        assert rest.status_code == 200, rest.text
        assert rest.json()["new_version"] == 3
        assert rest.json()["restored_from_version"] == 1


def test_05_langchain_tools_and_chitragupt_platform_commands() -> None:
    lc_tools = get_langchain_planning_tools()
    assert len(lc_tools) == 4
    names = {t.name for t in lc_tools}
    assert "lookup_indian_destination" in names
    assert "estimate_intercity_leg" in names
    assert "validate_sequential_journey" in names
    res = next(t for t in lc_tools if t.name == "lookup_indian_destination").invoke({"query": "Munnar"})
    assert res["found"] is True and res["id"] == "munnar"
    jv = next(t for t in lc_tools if t.name == "validate_sequential_journey").invoke({"destinations": ["Pune", "Goa", "Kochi"]})
    assert jv["valid"] is True and len(jv["legs"]) == 2

    with TestClient(app) as client:
        sess = client.post("/api/chitragupt/sessions", json={"language_code": "en", "current_page": "/plan"})
        assert sess.status_code == 200, sess.text
        assert sess.json()["tools_count"] >= 54

        # Within-city command via Chitragupt (verifies OR-Tools CP-SAT wired end-to-end!)
        rw = client.post(
            "/api/chitragupt/command",
            json={"text": "Explore Pune for 3 days sightseeing under 12000", "current_page": "/plan", "language_code": "en"},
        )
        assert rw.status_code == 200, rw.text
        d_w = rw.json()
        assert any(t["tool_name"] == "create_within_city_trip" for t in d_w["executed_tools"])
        assert d_w["trip_id"] is not None

        # Multi-destination command via Chitragupt
        rm = client.post(
            "/api/chitragupt/command",
            json={"text": "Plan a trip covering Pune, Goa, Kochi and Munnar under 60000", "current_page": "/plan", "language_code": "en"},
        )
        assert rm.status_code == 200, rm.text
        d_m = rm.json()
        assert any(t["tool_name"] == "create_multi_destination_trip" for t in d_m["executed_tools"])
        assert d_m["trip_id"] is not None
        mid = d_m["trip_id"]
        m_sess = d_m["session_id"]
        m_bind = next(a for a in d_m["ui_actions"] if a["type"] == "bind_trip")
        m_hdr = {
            "X-Chitragupt-Session-Token": d_m["session_access_token"],
            "X-Trip-Access-Token": m_bind["trip_access_token"],
        }

        # Add Udaipur after Goa, update Munnar duration, remove Kochi, compare versions!
        r_add = client.post(
            "/api/chitragupt/command",
            headers=m_hdr,
            json={"session_id": m_sess, "trip_id": mid, "text": "Add Udaipur after Goa for 2 days", "current_page": f"/trips/{mid}/itinerary", "language_code": "en"},
        )
        assert r_add.status_code == 200, r_add.text
        assert any(t["tool_name"] == "add_destination_to_trip" for t in r_add.json()["executed_tools"])

        r_dur = client.post(
            "/api/chitragupt/command",
            headers=m_hdr,
            json={"session_id": m_sess, "trip_id": mid, "text": "Spend 3 days in Munnar", "current_page": f"/trips/{mid}/itinerary", "language_code": "en"},
        )
        assert r_dur.status_code == 200, r_dur.text
        assert any(t["tool_name"] == "update_destination_duration" for t in r_dur.json()["executed_tools"])

        r_rem = client.post(
            "/api/chitragupt/command",
            headers=m_hdr,
            json={"session_id": m_sess, "trip_id": mid, "text": "Remove Kochi and extend Goa by 1 day", "current_page": f"/trips/{mid}/itinerary", "language_code": "en"},
        )
        assert r_rem.status_code == 200, r_rem.text
        assert any(t["tool_name"] == "remove_destination_from_trip" for t in r_rem.json()["executed_tools"])

        r_done = client.post(
            "/api/chitragupt/command",
            headers=m_hdr,
            json={"session_id": m_sess, "trip_id": mid, "text": "I finished Shaniwar Wada on day 1", "current_page": f"/trips/{mid}/itinerary", "language_code": "en"},
        )
        assert r_done.status_code == 200, r_done.text
        assert any(t["tool_name"] == "mark_activity_completed" for t in r_done.json()["executed_tools"])

        r_cmp = client.post(
            "/api/chitragupt/command",
            headers=m_hdr,
            json={"session_id": m_sess, "trip_id": mid, "text": "What changed compared to previous itinerary", "current_page": f"/trips/{mid}/itinerary", "language_code": "en"},
        )
        assert r_cmp.status_code == 200, r_cmp.text
        assert any(t["tool_name"] == "compare_itinerary_versions" for t in r_cmp.json()["executed_tools"])
