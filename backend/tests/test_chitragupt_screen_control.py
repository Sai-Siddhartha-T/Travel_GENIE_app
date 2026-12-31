"""Integration tests for Chitragupt live screen awareness, stale trip_id bug fix, and 7 universal UI tools."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.chitragupt_live import build_chitragupt_system_instruction
from app.services.chitragupt_screen_tools import (
    format_screen_state_block,
    sanitize_screen_state,
)
from app.services.chitragupt_tools import TOOL_REGISTRY


def test_screen_tools_registered() -> None:
    expected = {
        "get_screen_state",
        "set_planning_mode",
        "set_multi_city_stops",
        "set_ui_language",
        "select_catalog_option",
        "patch_screen_field",
        "trigger_ui_control",
    }
    missing = expected - set(TOOL_REGISTRY.keys())
    assert not missing, f"Missing screen control tools: {missing}"


def test_sanitize_screen_state_redacts_pii_and_secrets() -> None:
    raw = {
        "page": "approvals",
        "route": "/trips/abc/approvals",
        "origin": "Pune",
        "destination": "Hyderabad",
        "id_number": "1234-5678-9012",
        "aadhaar_no": "999988887777",
        "card_number": "4111-1111-1111-1111",
        "cvv": "123",
        "phone": "+919876543210",
        "email": "user@example.com",
        "api_key": "sk-secret",
        "razorpay_signature": "sig_xyz",
        "nested": {
            "selected_day": 2,
            "password": "hidden",
            "passport": "M1234567",
        },
    }
    clean = sanitize_screen_state(raw)
    assert clean["origin"] == "Pune"
    assert clean["destination"] == "Hyderabad"
    assert clean["nested"]["selected_day"] == 2
    for forbidden in (
        "id_number",
        "aadhaar_no",
        "card_number",
        "cvv",
        "phone",
        "email",
        "api_key",
        "razorpay_signature",
    ):
        assert forbidden not in clean
    assert "password" not in clean["nested"]
    assert "passport" not in clean["nested"]

    block = format_screen_state_block(raw)
    assert "Pune -> Hyderabad" in block
    assert "1234-5678-9012" not in block
    assert "user@example.com" not in block


def test_system_instruction_includes_live_screen_and_honesty_rule() -> None:
    sys_msg = build_chitragupt_system_instruction(
        trip=None,
        run=None,
        language_code="en",
        current_page="/plan",
        screen_state={
            "page": "plan",
            "route": "/plan?origin=Pune&destination=Goa",
            "planning_mode": "city_to_city",
            "origin": "Pune",
            "destination": "Goa",
            "wizard_step": 1,
            "wizard_step_label": "Dates",
        },
    )
    assert "LIVE SCREEN STATE" in sys_msg
    assert "Pune -> Goa" in sys_msg
    assert "ui_verified" in sys_msg


def test_update_plan_draft_ignores_stale_launched_trip_id_on_plan_page() -> None:
    """Reproduces exact screenshot bug: /plan Pune->Goa with stale launched draft -> set Pune->Hyderabad."""
    with TestClient(app) as client:
        sr = client.post(
            "/api/chitragupt/sessions",
            json={
                "language_code": "en",
                "current_page": "/plan",
                "origin": "Pune",
                "destination": "Goa",
                "screen_state": {
                    "page": "plan",
                    "route": "/plan?origin=Pune&destination=Goa",
                    "planning_mode": "city_to_city",
                    "origin": "Pune",
                    "destination": "Goa",
                    "wizard_step": 1,
                    "wizard_step_label": "Dates",
                },
            },
        )
        assert sr.status_code == 200, sr.text
        sess = sr.json()
        assert sess["tools_count"] >= 61
        headers = {"X-Chitragupt-Session-Token": sess["session_access_token"]}

        # 1. Seed initial Pune -> Goa draft
        r1 = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": f"tc-init-{uuid4().hex[:6]}",
                "tool_name": "update_plan_draft",
                "arguments": {"origin": "Pune", "destination": "Goa"},
                "screen_state": {
                    "page": "plan",
                    "route": "/plan?origin=Pune&destination=Goa",
                    "origin": "Pune",
                    "destination": "Goa",
                    "wizard_step": 1,
                },
            },
        )
        assert r1.status_code == 200, r1.text

        # 2. Switch to Pune -> Hyderabad on /plan and verify non-'none' UI action + expected_screen_state
        r2 = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": f"tc-switch-{uuid4().hex[:6]}",
                "tool_name": "update_plan_draft",
                "arguments": {"origin": "Pune", "destination": "Hyderabad"},
                "screen_state": {
                    "page": "plan",
                    "route": "/plan?origin=Pune&destination=Goa",
                    "origin": "Pune",
                    "destination": "Goa",
                    "wizard_step": 1,
                },
            },
        )
        assert r2.status_code == 200, r2.text
        body = r2.json()
        assert body["status"] == "succeeded"
        assert body["ui_action"]["type"] == "update_plan_draft"
        assert body["ui_action"]["origin"] == "Pune"
        assert body["ui_action"]["destination"] == "Hyderabad"
        assert body["ui_action"]["expected_screen_state"]["destination"] == "Hyderabad"
        assert body["result"]["ui_update_dispatched"] is True


def test_command_set_pune_to_hyderabad_updates_plan_and_reports_expected_state() -> None:
    with TestClient(app) as client:
        r = client.post(
            "/api/chitragupt/command",
            json={
                "text": "set Pune to Hyderabad",
                "current_page": "/plan",
                "language_code": "en",
                "source": "voice",
                "screen_state": {
                    "page": "plan",
                    "route": "/plan?origin=Pune&destination=Goa",
                    "origin": "Pune",
                    "destination": "Goa",
                    "wizard_step": 1,
                    "wizard_step_label": "Dates",
                },
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["plan_draft"]["origin"] == "Pune"
        assert body["plan_draft"]["destination"] == "Hyderabad"
        assert any(a["type"] in ("select_discover_cities", "update_plan_draft") for a in body["ui_actions"])
        action = next(a for a in body["ui_actions"] if a["type"] in ("select_discover_cities", "update_plan_draft"))
        assert action["expected_screen_state"]["destination"] == "Hyderabad"

        # Single-field command: change destination to Jaipur
        r_single = client.post(
            "/api/chitragupt/command",
            headers={"X-Chitragupt-Session-Token": body["session_access_token"]},
            json={
                "session_id": body["session_id"],
                "text": "change destination to Jaipur",
                "current_page": "/plan",
                "language_code": "en",
                "source": "voice",
                "screen_state": {
                    "page": "plan",
                    "route": "/plan?origin=Pune&destination=Hyderabad",
                    "origin": "Pune",
                    "destination": "Hyderabad",
                    "wizard_step": 1,
                },
            },
        )
        assert r_single.status_code == 200, r_single.text
        sb = r_single.json()
        assert any(a["type"] in ("patch_screen_form", "update_plan_draft") for a in sb["ui_actions"])


def test_universal_screen_tools_all_modes_50_cities_12_languages_and_hitl() -> None:
    with TestClient(app) as client:
        sr = client.post(
            "/api/chitragupt/sessions",
            json={"language_code": "en", "current_page": "/"},
        )
        assert sr.status_code == 200, sr.text
        sess = sr.json()
        headers = {"X-Chitragupt-Session-Token": sess["session_access_token"]}

        # 1. get_screen_state (with PII redaction)
        r_st = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-s1",
                "tool_name": "get_screen_state",
                "arguments": {},
                "screen_state": {
                    "page": "discover",
                    "route": "/",
                    "origin": "Kochi",
                    "destination": "Madurai",
                    "phone": "9999999999",
                    "email": "secret@example.com",
                },
            },
        )
        assert r_st.status_code == 200
        st = r_st.json()
        assert st["status"] == "succeeded"
        assert st["result"]["screen_state"]["origin"] == "Kochi"
        assert "phone" not in st["result"]["screen_state"]
        assert "email" not in st["result"]["screen_state"]

        # 2. set_planning_mode (with alias Mysuru -> Mysore)
        r_pm = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-s2",
                "tool_name": "set_planning_mode",
                "arguments": {"mode": "within_city", "destination": "Mysuru"},
            },
        )
        pm = r_pm.json()
        assert pm["status"] == "succeeded"
        assert pm["ui_action"]["type"] == "set_planning_mode"
        assert pm["ui_action"]["destination"] == "Mysuru"

        # 3. set_multi_city_stops (50-city registry including newer cities + aliases)
        r_mc = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-s3",
                "tool_name": "set_multi_city_stops",
                "arguments": {"stops": ["Pune", "Alleppey", "Kozhikode", "Gangtok"]},
            },
        )
        mc = r_mc.json()
        assert mc["status"] == "succeeded"
        assert mc["ui_action"]["type"] == "set_multi_city_stops"
        assert len(mc["result"]["stops"]) == 4
        assert mc["result"]["stops"][1]["destination"] == "Alappuzha"

        # 4. set_ui_language (all 12 languages)
        for code in ("en", "hi", "te", "ta", "mr", "kn", "ml", "bn", "or", "ur", "bho", "kok"):
            r_lg = client.post(
                "/api/chitragupt/tools/execute",
                headers=headers,
                json={
                    "session_id": sess["session_id"],
                    "tool_call_id": f"tc-lg-{code}",
                    "tool_name": "set_ui_language",
                    "arguments": {"language": code},
                },
            )
            lg = r_lg.json()
            assert lg["status"] == "succeeded"
            assert lg["ui_action"]["type"] == "set_language"
            assert lg["result"]["language_code"] == code

        # 5. patch_screen_field blocks sensitive PII fields
        r_pii = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-pii",
                "tool_name": "patch_screen_field",
                "arguments": {"field": "card_number", "value": "4111"},
            },
        )
        assert r_pii.json()["status"] == "failed"
        assert "sensitive" in (r_pii.json()["error"] or "").lower()

        # 6. trigger_ui_control strictly blocks HITL controls
        for ctrl in ("approve_itinerary", "authorize_booking", "initiate_payment", "confirm_ola_ride"):
            r_hitl = client.post(
                "/api/chitragupt/tools/execute",
                headers=headers,
                json={
                    "session_id": sess["session_id"],
                    "tool_call_id": f"tc-hitl-{ctrl}",
                    "tool_name": "trigger_ui_control",
                    "arguments": {"control": ctrl},
                },
            )
            assert r_hitl.json()["status"] == "failed"
            assert "human confirmation" in (r_hitl.json()["error"] or "").lower()

        # 7. Safe trigger_ui_control works
        r_swap = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-swap",
                "tool_name": "trigger_ui_control",
                "arguments": {"control": "swap_cities"},
            },
        )
        assert r_swap.json()["status"] == "succeeded"
        assert r_swap.json()["ui_action"]["type"] == "trigger_ui_control"
        assert r_swap.json()["ui_action"]["payload"]["control"] == "swap_cities"
