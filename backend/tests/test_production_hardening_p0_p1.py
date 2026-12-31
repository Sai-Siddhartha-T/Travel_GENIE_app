"""Regression suite verifying ALL 11 P0 & P1 production-hardening findings."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.optimization import AvailableDay, OptimizationRequest, Selection
from app.schemas.attraction import Attraction
from app.schemas.route import Point, Route
from app.schemas.travel import TravelRequest
from app.services.booking_outbox import ExecutionOutcome, run_outbox_worker_cycle
from app.services.chitragupt_tools import _sanitize_args
from app.services.optimization import optimize_itinerary
from app.services.trip_modes import _assemble_multi_destination_plan, _compute_multi_city_budget_ledger
from app.services.trip_replanning import _compute_visits_diff
from app.schemas.planning import DestinationStopInput


def test_finding_01_two_user_memory_and_booking_isolation() -> None:
    """P0: User B must NEVER read, modify, or delete User A's memories, behavior, trips, or bookings."""
    with TestClient(app) as client:
        # Unauthenticated memory access must be rejected with 401
        unauth = client.get("/api/chitragupt/memory")
        assert unauth.status_code == 401, unauth.text

        # User A creates a trip + Chitragupt session + private memory
        trip_a = client.post(
            "/api/v1/trips/within-city",
            json={
                "destination": "Pune",
                "departure_date": (date.today() + timedelta(days=10)).isoformat(),
                "return_date": (date.today() + timedelta(days=12)).isoformat(),
                "travellers": 2,
                "budget": 18000,
                "interests": ["Heritage"],
            },
        )
        assert trip_a.status_code == 200, trip_a.text
        ta = trip_a.json()
        ta_headers = {"X-Trip-Access-Token": ta["trip_access_token"]}

        sess_a = client.post(
            "/api/chitragupt/sessions",
            headers=ta_headers,
            json={"trip_id": ta["trip_id"], "language_code": "en", "current_page": "/"},
        ).json()
        ha = {**ta_headers, "X-Chitragupt-Session-Token": sess_a["session_access_token"]}

        mem_a = client.post(
            "/api/chitragupt/memory",
            headers=ha,
            json={
                "memory_type": "preference",
                "memory_key": "secret_user_a_hotel",
                "content": "User A secret preference: Taj West End ₹22000",
                "trip_id": ta["trip_id"],
            },
        )
        assert mem_a.status_code == 200, mem_a.text
        mem_a_id = mem_a.json()["id"]

        # User B creates an independent guest Chitragupt session
        sess_b = client.post(
            "/api/chitragupt/sessions",
            json={"language_code": "en", "current_page": "/"},
        ).json()
        hb = {"X-Chitragupt-Session-Token": sess_b["session_access_token"]}

        mem_b_view = client.get("/api/chitragupt/memory?query=Taj", headers=hb)
        assert mem_b_view.status_code == 200, mem_b_view.text
        body_b = mem_b_view.json()
        assert all("Taj West End" not in m["content"] for m in body_b["memories"])
        assert all(t["trip_id"] != ta["trip_id"] for t in body_b["past_bookings"]["past_trips"])
        assert body_b["past_bookings"]["catalog_tickets"] == []

        # User B cannot delete User A's memory
        del_b = client.delete(f"/api/chitragupt/memory/{mem_a_id}", headers=hb)
        assert del_b.status_code == 404

        # User A still sees their own memory and trip
        mem_a_view = client.get("/api/chitragupt/memory?query=Taj", headers=ha).json()
        assert any(m["id"] == mem_a_id for m in mem_a_view["memories"])
        assert any(t["trip_id"] == ta["trip_id"] for t in mem_a_view["past_bookings"]["past_trips"])


def test_finding_02_multi_city_replanning_is_destination_aware() -> None:
    """P0: Replanning Day 2 (Goa) of Pune->Goa->Kochi->Munnar must use GOA, never Munnar."""
    with TestClient(app) as client:
        start_dt = date.today() + timedelta(days=12)
        cr = client.post(
            "/api/v1/trips/multi-destination",
            json={
                "destinations": [
                    {"destination": "Pune", "stay_days": 1},
                    {"destination": "Goa", "stay_days": 2},
                    {"destination": "Kochi", "stay_days": 1},
                    {"destination": "Munnar", "stay_days": 1},
                ],
                "start_date": start_dt.isoformat(),
                "travellers": 2,
                "total_budget": 45000,
                "interests": ["Heritage", "Beaches", "Nature"],
            },
        )
        assert cr.status_code == 200, cr.text
        t = cr.json()
        tid = t["trip_id"]
        hdrs = {"X-Trip-Access-Token": t["trip_access_token"]}

        # Replan ONLY Day 2 (which is in Goa, NOT final destination Munnar!)
        rp = client.post(
            f"/api/v1/trips/{tid}/replan/preview",
            headers=hdrs,
            json={"scope": "selected_day", "target_day": 2, "instruction": "More beaches please"},
        )
        assert rp.status_code == 200, rp.text
        day2_visits = [v for v in rp.json()["proposed_proposal"]["visits"] if int(v["day"]) == 2]
        assert day2_visits
        assert all(v["destination_id"] == "goa" for v in day2_visits), day2_visits

        # Mark Day 1 (Pune) completed, then skip Kochi -> Pune stays preserved & destination_state populated
        day1_first = next(v for v in t["proposal"]["visits"] if int(v["day"]) == 1)
        prog = client.patch(
            f"/api/v1/trips/{tid}/activities/{day1_first['place_id']}/progress",
            headers=hdrs,
            json={"status": "COMPLETED", "day": 1, "place_name": day1_first["name"]},
        )
        assert prog.status_code == 200, prog.text

        rp_skip = client.post(
            f"/api/v1/trips/{tid}/replan/preview",
            headers=hdrs,
            json={"scope": "remaining_destinations", "skip_destination": "Kochi", "instruction": "Skip Kochi"},
        )
        assert rp_skip.status_code == 200, rp_skip.text
        pp = rp_skip.json()["proposed_proposal"]
        assert "Kochi" not in pp["route_label"]
        assert "Pune" in pp["route_label"]
        assert pp["destination_state"]["completed_legs_count"] >= 0
        assert any(v["destination_id"] == "pune" for v in pp["visits"])


def test_finding_03_put_destinations_enforces_approval_on_active_trip() -> None:
    """P0: PUT /trips/{id}/destinations on an active trip MUST return 202 awaiting_approval."""
    with TestClient(app) as client:
        cr = client.post(
            "/api/v1/trips/multi-destination",
            json={
                "destinations": [
                    {"destination": "Pune", "stay_days": 2},
                    {"destination": "Goa", "stay_days": 2},
                ],
                "start_date": (date.today() + timedelta(days=15)).isoformat(),
                "travellers": 2,
                "total_budget": 30000,
            },
        )
        assert cr.status_code == 200, cr.text
        t = cr.json()
        tid = t["trip_id"]
        hdrs = {"X-Trip-Access-Token": t["trip_access_token"]}

        # Mark one stop IN_PROGRESS -> trip is now active
        first_v = t["proposal"]["visits"][0]
        p_res = client.patch(
            f"/api/v1/trips/{tid}/activities/{first_v['place_id']}/progress",
            headers=hdrs,
            json={"status": "IN_PROGRESS", "day": 1, "place_name": first_v["name"]},
        )
        assert p_res.status_code == 200

        # Direct PUT /destinations MUST go through preview + approval (HTTP 202), NOT mutate v1->v2!
        put_res = client.put(
            f"/api/v1/trips/{tid}/destinations",
            headers=hdrs,
            json={"destinations": [{"destination": "Pune", "stay_days": 2}, {"destination": "Kochi", "stay_days": 2}]},
        )
        assert put_res.status_code == 202, put_res.text
        assert put_res.json()["status"] == "awaiting_approval"
        assert "replanning_request_id" in put_res.json()

        # Verify live version remained untouched at v1
        snap = client.get(f"/api/v1/trips/{tid}/progress", headers=hdrs).json()
        assert snap["current_version"] == 1


def test_finding_04_stale_replan_approval_rejected_with_409() -> None:
    """P1: Approving replan B (base_version=1) after replan A bumped to v2 MUST return 409."""
    with TestClient(app) as client:
        cr = client.post(
            "/api/v1/trips/within-city",
            json={
                "destination": "Jaipur",
                "departure_date": (date.today() + timedelta(days=10)).isoformat(),
                "return_date": (date.today() + timedelta(days=12)).isoformat(),
                "travellers": 2,
                "budget": 20000,
            },
        )
        t = cr.json()
        tid = t["trip_id"]
        hdrs = {"X-Trip-Access-Token": t["trip_access_token"]}

        a = client.post(f"/api/v1/trips/{tid}/replan/preview", headers=hdrs, json={"scope": "selected_day", "target_day": 2, "instruction": "More heritage"}).json()
        b = client.post(f"/api/v1/trips/{tid}/replan/preview", headers=hdrs, json={"scope": "selected_day", "target_day": 3, "instruction": "More food"}).json()

        ok_a = client.post(f"/api/v1/trips/{tid}/replan/{a['replanning_request_id']}/approve", headers=hdrs)
        assert ok_a.status_code == 200, ok_a.text
        assert ok_a.json()["itinerary_version"] == 2

        stale_b = client.post(f"/api/v1/trips/{tid}/replan/{b['replanning_request_id']}/approve", headers=hdrs)
        assert stale_b.status_code == 409, stale_b.text
        assert "stale" in stale_b.text.lower()


def test_finding_05_visit_id_diffing_handles_duplicate_names() -> None:
    """P1: Same attraction name on multiple days diffs accurately via visit_id."""
    old_visits = [
        {"visit_id": "goa:baga:d1:i0", "day": 1, "destination_id": "goa", "name": "Baga Beach"},
        {"visit_id": "goa:baga:d2:i0", "day": 2, "destination_id": "goa", "name": "Baga Beach"},
    ]
    new_visits = [
        {"visit_id": "goa:baga:d1:i0", "day": 1, "destination_id": "goa", "name": "Baga Beach"},
        {"visit_id": "goa:fort:d2:i0", "day": 2, "destination_id": "goa", "name": "Fort Aguada"},
    ]
    added, removed, rescheduled = _compute_visits_diff(old_visits, new_visits)
    assert [v["name"] for v in added] == ["Fort Aguada"]
    assert [v["visit_id"] for v in removed] == ["goa:baga:d2:i0"]
    assert rescheduled == []


def test_finding_06_audit_sanitization_recurses_into_lists_and_pii() -> None:
    """P1: _sanitize_args must redact sensitive fields nested inside lists & expanded PII policy."""
    raw = {
        "passengers": [
            {
                "full_name": "Example User",
                "id_number": "123456789012",
                "passport": "M9988776",
                "phone": "+919876543210",
                "email": "a@example.com",
                "dob": "1995-05-05",
                "address": "12 MG Road",
                "seat_preference": "window",
            }
        ],
        "nested_tuple": ({"cvv": "999", "aadhaar": "111122223333"},),
    }
    clean = _sanitize_args(raw)
    pax = clean["passengers"][0]
    assert pax["seat_preference"] == "window"
    for k in ("full_name", "id_number", "passport", "phone", "email", "dob", "address"):
        assert pax[k] == "[REDACTED]", f"{k} was not redacted"
    assert clean["nested_tuple"][0]["cvv"] == "[REDACTED]"
    assert clean["nested_tuple"][0]["aadhaar"] == "[REDACTED]"


def test_finding_07_hitl_confirmation_token_consumed_even_on_failure() -> None:
    """P1: Failed confirmation handler MUST leave token permanently consumed (replay -> 409)."""
    with TestClient(app) as client:
        sess = client.post(
            "/api/chitragupt/sessions",
            json={"language_code": "en", "current_page": "/"},
        ).json()
        hdrs = {"X-Chitragupt-Session-Token": sess["session_access_token"]}

        # prepare_ola_ride pauses for HITL; pass an intentionally empty drop_name via confirm failure?
        # Even cleaner: approve_itinerary requires active trip — force failure via authorize_booking with bogus proposal_id
        trip_res = client.post(
            "/api/v1/trips/within-city",
            json={
                "destination": "Pune",
                "departure_date": (date.today() + timedelta(days=10)).isoformat(),
                "return_date": (date.today() + timedelta(days=11)).isoformat(),
                "travellers": 1,
                "budget": 10000,
            },
        ).json()
        hdrs_t = {**hdrs, "X-Trip-Access-Token": trip_res["trip_access_token"]}

        prop = client.post(
            "/api/chitragupt/tools/execute",
            headers=hdrs_t,
            json={
                "session_id": sess["session_id"],
                "tool_call_id": "tc-fail-hitl",
                "tool_name": "authorize_booking",
                "trip_id": trip_res["trip_id"],
                "arguments": {"proposal_id": str(uuid.uuid4()), "summary": "nonexistent proposal"},
            },
        ).json()
        assert prop["status"] == "awaiting_confirmation"
        tok = prop["confirmation_token"]
        audit_id = prop["audit_id"]

        # First confirm attempt executes handler & FAILS (missing proposal_id)
        c1 = client.post(
            "/api/chitragupt/confirm",
            headers=hdrs_t,
            json={
                "session_id": sess["session_id"],
                "audit_id": audit_id,
                "confirmation_token": tok,
                "action": "confirm",
                "trip_id": trip_res["trip_id"],
            },
        )
        assert c1.status_code == 200
        assert c1.json()["status"] == "failed"

        # Replay of the SAME token MUST be rejected with 409!
        c2 = client.post(
            "/api/chitragupt/confirm",
            headers=hdrs_t,
            json={
                "session_id": sess["session_id"],
                "audit_id": audit_id,
                "confirmation_token": tok,
                "action": "confirm",
                "trip_id": trip_res["trip_id"],
            },
        )
        assert c2.status_code == 409, c2.text


def test_finding_08_outbox_two_tx_claim_lease_and_expired_recovery() -> None:
    """P1: Two-transaction worker commits lease before adapter call & recovers expired lease."""
    import asyncio
    from app.db.engine import async_session_factory
    from app.db.models.booking import BookingAttempt, BookingOutboxEvent, BookingProposal
    from app.db.models.trip import Trip
    from app.db.models.user import User
    from app.db.models.workflow_registry import WorkflowRegistry
    from app.db.models.workflow_run import WorkflowRun

    class RecordingAdapter:
        def __init__(self) -> None:
            self.calls = 0
            self.saw_lease = False

        async def execute_booking_attempt(self, *, attempt, proposal, payload):
            self.calls += 1
            async with async_session_factory() as check_sess:
                ev = await check_sess.get(BookingOutboxEvent, uuid.UUID(str(payload["event_id_probe"])))
                if ev is not None:
                    self.saw_lease = bool(ev.status == "processing" and ev.lease_owner and ev.lease_expires_at)
            return ExecutionOutcome(status="confirmed", provider_reference="SUP-LEASE-1")

    async def _run():
        wf_id = uuid.uuid4()
        trip_id = uuid.uuid4()
        prop_id = uuid.uuid4()
        att_id = uuid.uuid4()
        ev_id = uuid.uuid4()
        async with async_session_factory() as s, s.begin():
            u = User(email=f"outbox-{wf_id}@travel-genie.local")
            s.add(u)
            await s.flush()
            s.add(WorkflowRegistry(workflow_id=wf_id, checkpoint_thread_id=str(wf_id), lifecycle_status="completed", recovery_status="healthy", initial_state={}))
            s.add(Trip(id=trip_id, user_id=u.id, workflow_id=wf_id, status="approved", origin="Pune", destination="Goa", departure_date=date.today() + timedelta(days=20), return_date=date.today() + timedelta(days=22), travellers=1, budget=Decimal("10000"), currency="INR"))
            await s.flush()
            s.add(WorkflowRun(workflow_id=wf_id, trip_id=trip_id, status="completed", itinerary_version=1, approval_status="approved"))
            await s.flush()
            s.add(BookingProposal(
                id=prop_id,
                trip_id=trip_id,
                candidate_ref="c1",
                candidate_category="hotel",
                provider_id="mock",
                proposal_payload={"summary": "Test stay"},
                proposal_hash="h" * 64,
                currency="INR",
                total_payable_paise=500000,
                price_verification_status="verified",
                inventory_verification_status="verified",
                status="authorized",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            ))
            await s.flush()
            s.add(BookingAttempt(
                id=att_id,
                booking_proposal_id=prop_id,
                provider="mock",
                provider_idempotency_key=f"pk-{ev_id}",
                internal_idempotency_key=f"ik-{ev_id}",
                attempt_number=1,
                execution_status="created",
                request_hash="r" * 64,
            ))
            await s.flush()
            # Simulate an expired-lease processing row from a crashed prior worker!
            s.add(BookingOutboxEvent(
                id=ev_id,
                booking_proposal_id=prop_id,
                event_type="booking.execute",
                idempotency_key=f"ek-{ev_id}",
                payload={"booking_attempt_id": str(att_id), "event_id_probe": str(ev_id)},
                status="processing",
                attempts=1,
                lease_owner="dead-worker",
                lease_expires_at=datetime.now(timezone.utc) - timedelta(seconds=30),
            ))

        adapter = RecordingAdapter()
        counts = await run_outbox_worker_cycle(async_session_factory, adapter=adapter, worker_id="live-worker")
        assert adapter.calls == 1
        assert adapter.saw_lease is True
        assert counts["processed"] == 1

        # Running again must NOT invoke adapter twice
        counts2 = await run_outbox_worker_cycle(async_session_factory, adapter=adapter, worker_id="live-worker")
        assert adapter.calls == 1
        assert counts2["claimed"] == 0

    asyncio.run(_run())


def test_finding_09_budget_ledger_nights_unknown_fares_and_cap() -> None:
    """P1: 2-day stay=1 night, missing fare=None (partial), allocated sum > total_budget raises."""
    dest_items = [{"stay_days": 2, "hotel_nights": 1, "hotel": {"nightly_inr": 2000}, "allocated_budget_inr": 10000}]
    legs_unknown = [{"total_fare_inr": None}]
    bs = _compute_multi_city_budget_ledger(dest_items, legs_unknown, 20000)
    assert bs["estimated_hotel_inr"] == 2000  # 1 night, NOT 2!
    assert bs["estimated_intercity_inr"] is None
    assert bs["unknown_fare_legs_count"] == 1
    assert bs["budget_completeness"] == "partial"
    assert len(bs["budget_ledger"]) == 6

    import pytest
    with pytest.raises(ValueError, match="exceed total trip budget"):
        _assemble_multi_destination_plan(
            [
                DestinationStopInput(destination="Pune", stay_days=2, allocated_budget=15000),
                DestinationStopInput(destination="Goa", stay_days=2, allocated_budget=15000),
            ],
            start_date=date.today() + timedelta(days=10),
            travellers=2,
            total_budget=20000,
            interests=["Heritage"],
        )


def test_finding_10_cpsat_budget_objective_and_route_provenance() -> None:
    """P1: optimize_for='budget' succeeds and multi-city routes never masquerade as mock_fixture."""
    dep = date.today() + timedelta(days=10)
    a1 = Attraction(place_id="p1", name="Costly Spot", latitude=18.52, longitude=73.85, category="heritage", opening_hours_status="not_verified", source="curated_city_catalog", city="Pune", country="IN")
    a2 = Attraction(place_id="p2", name="Free Spot", latitude=18.53, longitude=73.86, category="nature", opening_hours_status="not_verified", source="curated_city_catalog", city="Pune", country="IN")
    req = OptimizationRequest(
        trip=TravelRequest(origin="Pune", destination="Pune", departure_date=dep, return_date=dep + timedelta(days=1), travellers=1, budget=5000, currency="INR", interests=["heritage", "nature"], travel_mode="DRIVE"),
        selected=[
            Selection(attraction=a1, confirmed_country="IN", visit_minutes=60, admission_paise=200000, priority=5),
            Selection(attraction=a2, confirmed_country="IN", visit_minutes=60, admission_paise=0, priority=5),
        ],
        days=[AvailableDay(date=dep, start=540, end=1080)],
        routes=[
            Route(origin=Point(latitude=18.52, longitude=73.85), destination=Point(latitude=18.53, longitude=73.86), travel_mode="DRIVE", distance_meters=2000, duration_seconds=360, route_status="available", source="haversine_city_estimate", retrieved_at=datetime.now(timezone.utc)),
            Route(origin=Point(latitude=18.53, longitude=73.86), destination=Point(latitude=18.52, longitude=73.85), travel_mode="DRIVE", distance_meters=2000, duration_seconds=360, route_status="available", source="haversine_city_estimate", retrieved_at=datetime.now(timezone.utc)),
        ],
        travel_mode="DRIVE",
        max_daily_travel_minutes=120,
        optimize_for="budget",
        allow_exclusions=True,
    )
    res = optimize_itinerary(req)
    assert res.solver_optimality in ("optimal", "feasible")

    _, _, _, routes, _ = _assemble_multi_destination_plan(
        [DestinationStopInput(destination="Pune", stay_days=2), DestinationStopInput(destination="Goa", stay_days=2)],
        start_date=dep,
        travellers=2,
        total_budget=25000,
        interests=["Heritage"],
    )
    assert all(r.get("source") != "mock_fixture" for r in routes)


def test_finding_11_parity_reports_per_destination_coverage_matrix() -> None:
    """P1: GET /api/v1/destinations/parity returns per-destination coverage_matrix (no global stamp)."""
    with TestClient(app) as client:
        r = client.get("/api/v1/destinations/parity")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["count"] == 50
        by_id = {d["id"]: d for d in data["destinations"]}
        for cid in ("pune", "goa", "munnar"):
            assert "coverage_matrix" in by_id[cid]
            cm = by_id[cid]["coverage_matrix"]
            assert set(cm.keys()) == {"attractions", "hotels", "routing", "transport"}
        # Munnar (hill_station, not a major airport hub) must NOT be falsely stamped live attractions/routing!
        assert by_id["munnar"]["coverage_matrix"]["attractions"] == "curated"
        assert by_id["munnar"]["coverage_matrix"]["routing"] == "estimated"
