"""Integration tests for GENIE — CHITRAGUPT session, tool bridge, HITL gate, and audit security."""

from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def _future_dates() -> tuple[str, str]:
    dep = date.today() + timedelta(days=25)
    ret = dep + timedelta(days=2)
    return dep.isoformat(), ret.isoformat()


def test_chitragupt_guest_session_tools_security_and_close() -> None:
    with TestClient(app) as client:
        # 1. Guest session on Discover OS (never leaks GEMINI_API_KEY)
        r = client.post(
            "/api/chitragupt/sessions",
            json={"language_code": "en", "current_page": "/", "origin": "Pune", "destination": "Goa"},
        )
        assert r.status_code == 200, r.text
        sess = r.json()
        assert sess["model"] == "gemini-live-1"
        assert sess["tools_count"] >= 20
        assert "GEMINI_API_KEY" not in str(sess)
        headers = {"X-Chitragupt-Session-Token": sess["session_access_token"]}

        # 2. Rejects unauthorized / missing session token
        bad = client.post(
            "/api/chitragupt/tools/execute",
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-bad",
                "tool_name": "search_destinations",
                "arguments": {"query": "Goa"},
            },
        )
        assert bad.status_code == 401

        # 3. Unknown tool blocked
        unk = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-unk",
                "tool_name": "execute_raw_sql",
                "arguments": {"query": "DROP TABLE trips"},
            },
        )
        assert unk.status_code == 200
        assert unk.json()["status"] == "blocked"

        # 4. Strict Pydantic validation failure
        inv = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-inv",
                "tool_name": "calculate_routes",
                "arguments": {"origin_lat": 999, "origin_lng": 0, "dest_lat": 0, "dest_lng": 0},
            },
        )
        assert inv.status_code == 200
        assert inv.json()["status"] == "failed"

        # 5. Real destination, attraction, hotel, flight, bus, train, cab, restaurant tools
        dest_res = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-dest",
                "tool_name": "search_destinations",
                "arguments": {"query": "Goa"},
            },
        )
        assert dest_res.status_code == 200
        assert dest_res.json()["status"] == "succeeded"
        assert dest_res.json()["result"]["count"] >= 1

        cab_res = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-cab",
                "tool_name": "search_cabs",
                "arguments": {"pickup_name": "Pune Home", "drop_name": "Pune Airport"},
            },
        )
        assert cab_res.status_code == 200
        assert "book.olacabs.com" in cab_res.json()["result"]["booking_url"]

        hotel_res = client.post(
            "/api/chitragupt/tools/execute",
            headers=headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-hotel",
                "tool_name": "search_hotels",
                "arguments": {"city": "Goa", "max_nightly_inr": 5000},
            },
        )
        assert hotel_res.status_code == 200
        assert hotel_res.json()["status"] == "succeeded"
        assert len(hotel_res.json()["result"]["hotels"]) >= 1

        # 6. Audit endpoint works and close releases session
        audit_res = client.get(f"/api/chitragupt/sessions/{sess['session_id']}/audit", headers=headers)
        assert audit_res.status_code == 200
        assert len(audit_res.json()) >= 4

        close_res = client.post(f"/api/chitragupt/sessions/{sess['session_id']}/close", headers=headers)
        assert close_res.status_code == 200
        assert close_res.json()["status"] == "closed"


def test_chitragupt_trip_hitl_gate_and_unified_transcript() -> None:
    dep, ret = _future_dates()
    with TestClient(app) as client:
        # Create authoritative trip first
        create_resp = client.post(
            "/api/trips",
            json={
                "origin": "Pune",
                "destination": "Hyderabad",
                "departure_date": dep,
                "return_date": ret,
                "travellers": 2,
                "budget": 30000,
                "currency": "INR",
                "interests": ["Historical", "Museum"],
                "travel_mode": "DRIVE",
            },
        )
        assert create_resp.status_code == 202, create_resp.text
        trip_id = create_resp.json()["trip_id"]
        trip_token = create_resp.json()["access_token"]
        trip_headers = {"X-Trip-Access-Token": trip_token}

        # Catalog booking routes enforce X-Trip-Access-Token
        unauth_cat = client.get(f"/api/v1/trips/{trip_id}/booking-status")
        assert unauth_cat.status_code == 401
        auth_cat = client.get(f"/api/v1/trips/{trip_id}/booking-status", headers=trip_headers)
        assert auth_cat.status_code == 200

        # Session without trip token fails
        unauth_sess = client.post(
            "/api/chitragupt/sessions",
            json={"trip_id": trip_id, "language_code": "hi", "current_page": f"/trips/{trip_id}/itinerary"},
        )
        assert unauth_sess.status_code == 401

        # Authenticated session with Hindi language code
        r = client.post(
            "/api/chitragupt/sessions",
            headers=trip_headers,
            json={"trip_id": trip_id, "language_code": "hi", "current_page": f"/trips/{trip_id}/itinerary"},
        )
        assert r.status_code == 200, r.text
        sess = r.json()
        both_headers = {
            **trip_headers,
            "X-Chitragupt-Session-Token": sess["session_access_token"],
        }

        # Sync voice transcript into unified PostgreSQL conversation table
        tr = client.post(
            "/api/chitragupt/transcript",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "trip_id": trip_id,
                "role": "user",
                "content": "Chitragupt, Hyderabad mein achhe hotels under 5000 dikhao",
                "source": "voice",
                "language_code": "hi",
                "idempotency_key": f"voice-test-{uuid4().hex[:8]}",
            },
        )
        assert tr.status_code == 200
        conv_hist = client.get(f"/api/trips/{trip_id}/conversation", headers=trip_headers)
        assert conv_hist.status_code == 200
        assert any("Hyderabad" in m["content"] for m in conv_hist.json()["messages"])

        # Trip status & budget recalculation tools work
        st = client.post(
            "/api/chitragupt/tools/execute",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-st",
                "tool_name": "get_trip_status",
                "arguments": {},
                "trip_id": trip_id,
            },
        )
        assert st.status_code == 200
        assert st.json()["status"] == "succeeded"

        # Stage 1: prepare booking proposal
        prop = client.post(
            "/api/chitragupt/tools/execute",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-prop",
                "tool_name": "prepare_booking_proposal",
                "arguments": {
                    "candidate_ref": "hotel-hyderabad-standard",
                    "provider_name": "Hyderabad Residency",
                    "booking_type": "hotel",
                    "total_amount_inr": 7700,
                    "summary": "2 nights standard room",
                },
                "trip_id": trip_id,
            },
        )
        assert prop.status_code == 200, prop.text
        assert prop.json()["status"] == "succeeded"
        proposal_id = prop.json()["result"]["proposal_id"]

        # Stage 2: authorize_booking MUST pause for explicit user confirmation!
        auth_req = client.post(
            "/api/chitragupt/tools/execute",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-auth",
                "tool_name": "authorize_booking",
                "arguments": {"proposal_id": proposal_id, "summary": "Confirm 2-night hotel"},
                "trip_id": trip_id,
            },
        )
        assert auth_req.status_code == 200, auth_req.text
        auth_data = auth_req.json()
        assert auth_data["status"] == "awaiting_confirmation"
        assert auth_data["requires_confirmation"] is True
        assert auth_data["confirmation_token"]

        # Forged confirmation token is rejected
        forged = client.post(
            "/api/chitragupt/confirm",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "audit_id": auth_data["audit_id"],
                "confirmation_token": "cgconf_forged_000000000000",
                "action": "confirm",
                "trip_id": trip_id,
            },
        )
        assert forged.status_code == 403

        # Valid explicit confirmation succeeds
        ok_conf = client.post(
            "/api/chitragupt/confirm",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "audit_id": auth_data["audit_id"],
                "confirmation_token": auth_data["confirmation_token"],
                "action": "confirm",
                "trip_id": trip_id,
            },
        )
        assert ok_conf.status_code == 200, ok_conf.text
        assert ok_conf.json()["status"] == "succeeded"

        # Replaying single-use confirmation token is blocked (409)
        replay = client.post(
            "/api/chitragupt/confirm",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "audit_id": auth_data["audit_id"],
                "confirmation_token": auth_data["confirmation_token"],
                "action": "confirm",
                "trip_id": trip_id,
            },
        )
        assert replay.status_code == 409

        # Stage 3: initiate_payment MUST pause for explicit confirmation too!
        pay_req = client.post(
            "/api/chitragupt/tools/execute",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-pay",
                "tool_name": "initiate_payment",
                "arguments": {"proposal_id": proposal_id, "amount_inr": 7700},
                "trip_id": trip_id,
            },
        )
        assert pay_req.status_code == 200
        assert pay_req.json()["status"] == "awaiting_confirmation"
        # Cancel payment cleanly
        cancel_pay = client.post(
            "/api/chitragupt/confirm",
            headers=both_headers,
            json={
                "session_id": sess["session_id"],
                "audit_id": pay_req.json()["audit_id"],
                "confirmation_token": pay_req.json()["confirmation_token"],
                "action": "cancel",
                "trip_id": trip_id,
            },
        )
        assert cancel_pay.status_code == 200
        assert cancel_pay.json()["status"] == "blocked"


def test_chitragupt_emotion_analyzer_english_and_code_switched() -> None:
    from app.services.chitragupt_emotion import analyze_emotion

    fr = analyze_emotion("Ugh this is frustrating, nothing is working, fix it!!")
    assert fr.label == "frustrated"
    assert fr.urgency == "high"

    hu = analyze_emotion("Jaldi karo bhai, urgent flights to Goa right now asap")
    assert hu.label == "hurried"
    assert hu.urgency == "high"

    un = analyze_emotion("Maybe Goa or Kerala? I'm not sure what to choose")
    assert un.label == "uncertain"

    ex = analyze_emotion("So excited for our awesome Goa beach trip!!")
    assert ex.label == "excited"

    nu = analyze_emotion("Show me trains from Pune to Hyderabad.")
    assert nu.label == "neutral"


def test_chitragupt_memory_crud_and_cosine_recall() -> None:
    from app.services.chitragupt_memory import compute_semantic_embedding, cosine_similarity

    v1 = compute_semantic_embedding("vegetarian heritage cafe food")
    v2 = compute_semantic_embedding("vegetarian cafe restaurant")
    v3 = compute_semantic_embedding("overnight diesel bus highway")
    assert cosine_similarity(v1, v2) > cosine_similarity(v1, v3)

    with TestClient(app) as client:
        sess = client.post(
            "/api/chitragupt/sessions",
            json={"language_code": "en", "current_page": "/"},
        )
        assert sess.status_code == 200, sess.text
        sess_headers = {"X-Chitragupt-Session-Token": sess.json()["session_access_token"]}

        key = f"test_pref_{uuid4().hex[:6]}"
        cr = client.post(
            "/api/chitragupt/memory",
            headers=sess_headers,
            json={
                "memory_type": "food_habit",
                "memory_key": key,
                "content": "Loves South Indian filter coffee and vegetarian heritage cafes",
            },
        )
        assert cr.status_code == 200, cr.text
        mem_id = cr.json()["id"]

        ls = client.get(
            "/api/chitragupt/memory",
            headers=sess_headers,
            params={"query": "vegetarian cafe coffee", "limit": 10},
        )
        assert ls.status_code == 200, ls.text
        data = ls.json()
        assert any(m["id"] == mem_id for m in data["memories"])
        assert "behavior" in data
        assert "past_bookings" in data

        dl = client.delete(f"/api/chitragupt/memory/{mem_id}", headers=sess_headers)
        assert dl.status_code == 200
        assert dl.json()["deleted"] is True


def test_chitragupt_command_cases_a_to_g() -> None:
    dep, ret = _future_dates()
    with TestClient(app) as client:
        # Case A: Guest multi-step command on '/' (compare transport + hotels under ₹4,000)
        ca = client.post(
            "/api/chitragupt/command",
            json={
                "text": "Compare flights and hotels to Goa under ₹4,000",
                "current_page": "/",
                "language_code": "en",
                "source": "text",
            },
        )
        assert ca.status_code == 200, ca.text
        da = ca.json()
        assert da["engine"] in ("gemini_agentic", "fallback_planner")
        tool_names_a = {t["tool_name"] for t in da["executed_tools"]}
        assert "compare_transport_options" in tool_names_a
        assert "compare_hotels" in tool_names_a
        session_id = da["session_id"]
        sess_headers = {"X-Chitragupt-Session-Token": da["session_access_token"]}

        # Case C: Save explicit preference memory & verify recall on next turn
        cc1 = client.post(
            "/api/chitragupt/command",
            headers=sess_headers,
            json={
                "session_id": session_id,
                "text": "Remember that I am vegetarian and prefer window seat and avoid overnight bus",
                "current_page": "/",
                "language_code": "en",
            },
        )
        assert cc1.status_code == 200, cc1.text
        assert len(cc1.json()["saved_memory_keys"]) >= 1

        cc2 = client.post(
            "/api/chitragupt/command",
            headers=sess_headers,
            json={
                "session_id": session_id,
                "text": "What do you remember about my vegetarian window seat preferences?",
                "current_page": "/",
                "language_code": "en",
            },
        )
        assert cc2.status_code == 200, cc2.text
        assert cc2.json()["recalled_memories_count"] >= 1
        assert any(t["tool_name"] == "recall_user_memories" for t in cc2.json()["executed_tools"])

        # Case D: Past bookings recall
        cd = client.post(
            "/api/chitragupt/command",
            headers=sess_headers,
            json={
                "session_id": session_id,
                "text": "Show my past bookings and previous tickets",
                "current_page": "/",
                "language_code": "en",
            },
        )
        assert cd.status_code == 200, cd.text
        assert any(t["tool_name"] == "get_past_bookings" for t in cd.json()["executed_tools"])

        # Case B: Autonomous create_trip returning bind_trip UI action
        cb = client.post(
            "/api/chitragupt/command",
            headers=sess_headers,
            json={
                "session_id": session_id,
                "text": f"Plan a trip from Pune to Jaipur {dep} to {ret} for 2 people budget ₹28000",
                "current_page": "/plan",
                "language_code": "en",
            },
        )
        assert cb.status_code == 200, cb.text
        db_ = cb.json()
        assert db_["trip_id"] is not None
        bind_actions = [a for a in db_["ui_actions"] if a["type"] == "bind_trip"]
        assert len(bind_actions) == 1
        trip_id = bind_actions[0]["trip_id"]
        trip_token = bind_actions[0]["trip_access_token"]
        both_headers = {**sess_headers, "X-Trip-Access-Token": trip_token}

        # Case F: AutoGen specialist analysis on active trip
        cf = client.post(
            "/api/chitragupt/command",
            headers=both_headers,
            json={
                "session_id": session_id,
                "trip_id": trip_id,
                "text": "Run specialist budget analysis on my trip",
                "current_page": f"/trips/{trip_id}/itinerary",
                "language_code": "en",
            },
        )
        assert cf.status_code == 200, cf.text
        assert any(t["tool_name"] == "run_specialist_analysis" for t in cf.json()["executed_tools"])

        # Case G: Frustrated/hurried cost breakdown command preserves tone cue
        cg = client.post(
            "/api/chitragupt/command",
            headers=both_headers,
            json={
                "session_id": session_id,
                "trip_id": trip_id,
                "text": "Ugh jaldi show my cost breakdown right now!!",
                "current_page": f"/trips/{trip_id}/itinerary",
                "language_code": "en",
            },
        )
        assert cg.status_code == 200, cg.text
        assert cg.json()["emotion"]["label"] in ("frustrated", "hurried")
        assert cg.json()["emotion"]["urgency"] == "high"
        assert any(t["tool_name"] == "recalculate_budget" for t in cg.json()["executed_tools"])

        # Case E: Emotion ('excited'!) NEVER bypasses HITL authorize_booking confirmation gate
        prop = client.post(
            "/api/chitragupt/tools/execute",
            headers=both_headers,
            json={
                "session_id": session_id,
                "tool_call_id": "tc-v2-prop",
                "tool_name": "prepare_booking_proposal",
                "arguments": {
                    "candidate_ref": "hotel-jaipur-heritage",
                    "provider_name": "Jaipur Heritage Haveli",
                    "booking_type": "hotel",
                    "total_amount_inr": 6500,
                    "summary": "2 nights heritage room",
                },
                "trip_id": trip_id,
            },
        )
        assert prop.status_code == 200, prop.text

        ce = client.post(
            "/api/chitragupt/command",
            headers=both_headers,
            json={
                "session_id": session_id,
                "trip_id": trip_id,
                "text": "Awesome I'm so excited!! Authorize my booking immediately!!",
                "current_page": f"/trips/{trip_id}/approvals",
                "language_code": "en",
            },
        )
        assert ce.status_code == 200, ce.text
        de = ce.json()
        assert de["pending_confirmation"] is not None
        assert de["pending_confirmation"]["toolName"] == "authorize_booking"

        # Forged confirmation rejected
        forged = client.post(
            "/api/chitragupt/confirm",
            headers=both_headers,
            json={
                "session_id": session_id,
                "audit_id": de["pending_confirmation"]["auditId"],
                "confirmation_token": "cgconf_forged_999999999999",
                "action": "confirm",
                "trip_id": trip_id,
            },
        )
        assert forged.status_code == 403

        # Clean valid confirm & replay protection
        ok = client.post(
            "/api/chitragupt/confirm",
            headers=both_headers,
            json={
                "session_id": session_id,
                "audit_id": de["pending_confirmation"]["auditId"],
                "confirmation_token": de["pending_confirmation"]["confirmationToken"],
                "action": "confirm",
                "trip_id": trip_id,
            },
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["status"] == "succeeded"

        replay = client.post(
            "/api/chitragupt/confirm",
            headers=both_headers,
            json={
                "session_id": session_id,
                "audit_id": de["pending_confirmation"]["auditId"],
                "confirmation_token": de["pending_confirmation"]["confirmationToken"],
                "action": "confirm",
                "trip_id": trip_id,
            },
        )
        assert replay.status_code == 409

        # Unified conversation persistence check
        conv = client.get(f"/api/trips/{trip_id}/conversation", headers={"X-Trip-Access-Token": trip_token})
        assert conv.status_code == 200
        assert len(conv.json()["messages"]) >= 4


def test_chitragupt_shimla_amritsar_autonomous_plan_and_launch() -> None:
    """Multi-turn Plan & Launch orchestration: asks for missing dates, remembers route, launches full pipeline."""
    dep = (date.today() + timedelta(days=20)).isoformat()
    ret = (date.today() + timedelta(days=23)).isoformat()

    with TestClient(app) as client:
        # Turn 1: User gives cities only (NO dates!) -> must fill Step 0/1 & ask for dates, never invent them
        t1 = client.post(
            "/api/chitragupt/command",
            json={
                "text": "Book a trip from Shimla to Amritsar",
                "current_page": "/",
                "language_code": "en",
                "source": "text",
            },
        )
        assert t1.status_code == 200, t1.text
        d1 = t1.json()
        assert d1["trip_id"] is None
        assert any(t["tool_name"] in ("update_plan_draft", "select_discover_cities") for t in d1["executed_tools"])
        assert any(a["type"] in ("update_plan_draft", "select_discover_cities") for a in d1["ui_actions"])
        draft1 = d1["plan_draft"]
        assert draft1["origin"] == "Shimla"
        assert draft1["destination"] == "Amritsar"
        assert draft1["step"] == 1
        assert "departure_date" in draft1["missing_fields"]
        assert "return_date" in draft1["missing_fields"]
        assert "departure_date" in d1["reply"].lower() or "date" in d1["reply"].lower()

        session_id = d1["session_id"]
        sess_headers = {"X-Chitragupt-Session-Token": d1["session_access_token"]}

        # Turn 2: User supplies ONLY dates -> must remember Shimla -> Amritsar & advance to Step 2 (Travellers)
        t2 = client.post(
            "/api/chitragupt/command",
            headers=sess_headers,
            json={
                "session_id": session_id,
                "text": f"{dep} to {ret}",
                "current_page": "/plan",
                "language_code": "en",
                "source": "text",
            },
        )
        assert t2.status_code == 200, t2.text
        d2 = t2.json()
        draft2 = d2["plan_draft"]
        assert draft2["origin"] == "Shimla"
        assert draft2["destination"] == "Amritsar"
        assert draft2["departure_date"] == dep
        assert draft2["return_date"] == ret
        assert "departure_date" not in draft2["missing_fields"]
        assert draft2["step"] == 2
        assert d2["trip_id"] is None

        # Turn 3: User supplies travellers, budget & mode -> autonomously completes all steps & launches pipeline!
        t3 = client.post(
            "/api/chitragupt/command",
            headers=sess_headers,
            json={
                "session_id": session_id,
                "text": "2 people, budget ₹25000, bus, launch the booking",
                "current_page": "/plan",
                "language_code": "en",
                "source": "text",
            },
        )
        assert t3.status_code == 200, t3.text
        d3 = t3.json()
        tool_names_3 = {t["tool_name"] for t in d3["executed_tools"]}
        assert "update_plan_draft" in tool_names_3
        assert "launch_plan_and_orchestrate" in tool_names_3
        assert d3["trip_id"] is not None
        bind = next(a for a in d3["ui_actions"] if a["type"] == "bind_trip")
        assert bind["trip_id"] == d3["trip_id"]
        assert bind["trip_access_token"]
        launch_res = next(t for t in d3["executed_tools"] if t["tool_name"] == "launch_plan_and_orchestrate")["result"]
        assert launch_res["launched"] is True
        assert launch_res["proposal_id"]
        assert launch_res["selected_transport"]["title"]
        assert launch_res["selected_hotel"]["name"]
        assert "langgraph_workflow" in launch_res["agents_executed"]
        assert "autogen_budget_analysis" in launch_res["agents_executed"]
        assert launch_res["agent_reports"]["destination_research"].get("status") != "degraded", launch_res["agent_reports"]
        assert launch_res["agent_reports"]["budget_analysis"].get("status") != "degraded", launch_res["agent_reports"]
        assert d3["pending_confirmation"] is None  # HITL authorization NOT auto-executed!

        # Verify authoritative trip status is live in PostgreSQL
        st = client.get(
            f"/api/trips/{d3['trip_id']}",
            headers={"X-Trip-Access-Token": bind["trip_access_token"]},
        )
        assert st.status_code == 200
        assert st.json()["origin"] == "Shimla"
        assert st.json()["destination"] == "Amritsar"


def test_single_shot_jaipur_udaipur_family_sse() -> None:
    """Single-shot command covers all 6 Plan & Launch stages, 4-way budget split, family constraints & SSE streaming."""
    import json as _json

    cmd = (
        "Plan and launch a complete 4-day middle-class family trip from Jaipur to Udaipur "
        "from 2027-02-12 to 2027-02-15 for 4 family members (2 adults, 2 kids) with a total budget of ₹36,000 "
        "(travel ₹10,000, hotel ₹12,000, food ₹9,000, misc ₹5,000). Use AC train (no overnight bus), "
        "pick a clean family-friendly value hotel with breakfast, pure vegetarian heritage dining, "
        "relaxed pace, and prepare the booking proposal."
    )
    with TestClient(app) as client:
        with client.stream(
            "POST",
            "/api/chitragupt/command/stream",
            json={"text": cmd, "current_page": "/", "language_code": "en", "source": "text"},
        ) as resp:
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers.get("content-type", "")
            raw = resp.read().decode("utf-8")

        events: list[tuple[str, dict]] = []
        for block in raw.split("\n\n"):
            if not block.strip():
                continue
            ev_name = "message"
            data_str = ""
            for line in block.splitlines():
                if line.startswith("event:"):
                    ev_name = line[6:].strip()
                elif line.startswith("data:"):
                    data_str += line[5:].strip()
            if data_str:
                events.append((ev_name, _json.loads(data_str)))

        ev_names = {e[0] for e in events}
        assert "stage" in ev_names
        assert "tool" in ev_names
        assert "ui_action" in ev_names
        assert "final" in ev_names

        final_data = next(d for name, d in events if name == "final")
        draft = final_data["plan_draft"]
        assert draft["origin"] == "Jaipur"
        assert draft["destination"] == "Udaipur"
        assert draft["departure_date"] == "2027-02-12"
        assert draft["return_date"] == "2027-02-15"
        assert draft["travellers"] == 4
        assert draft["travel_budget"] == 10000
        assert draft["hotel_budget"] == 12000
        assert draft["food_budget"] == 9000
        assert draft["misc_budget"] == 5000
        assert draft["total_budget_inr"] == 36000
        assert draft["intercity_mode"] == "RAIL"
        assert "family_friendly" in draft["constraints"]
        assert "pure_veg" in draft["constraints"]
        assert "no_overnight_bus" in draft["constraints"]
        assert "hostel" not in draft["selected_hotel"]["name"].lower()
        assert "backpacker" not in draft["selected_hotel"]["name"].lower()
        assert len(draft["selected_food_ids"]) >= 1
        flat_places = [p for plist in draft["day_places"].values() for p in plist]
        assert any("City Palace" in p or "Lake Pichola" in p for p in flat_places)

        launch = next(t for t in final_data["executed_tools"] if t["tool_name"] == "launch_plan_and_orchestrate")["result"]
        assert launch["launched"] is True
        assert launch["proposal_id"]
        assert launch["agent_reports"]["destination_research"].get("status") != "degraded"
        assert launch["agent_reports"]["budget_analysis"].get("status") != "degraded"
        assert final_data["pending_confirmation"] is None  # HITL NOT auto-executed!
