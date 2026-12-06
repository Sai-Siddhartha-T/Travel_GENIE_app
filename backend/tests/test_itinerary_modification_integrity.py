"""Milestone 7.3: Itinerary modification, CP-SAT integrity, HITL, and concurrency tests."""

import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport

from app.main import app
from app.schemas.attraction import Attraction, FieldProvenance, Hours
from app.schemas.itinerary import ItineraryProposal
from app.schemas.modification import ItineraryModification
from app.schemas.travel import HotelOrigin, TravelRequest
from app.services import itinerary as itinerary_service
from app.services.itinerary import (
    ModificationInfeasibleError,
    modify_proposal,
    plan_itinerary,
    validate_proposal,
)
from app.tools.attraction_data import MOCK_ATTRACTIONS
from app.workflows.runtime import WorkflowRuntime

TRIP_PAYLOAD = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-01-10",
    "return_date": "2027-01-12",
    "travellers": 2,
    "interests": [],
    "budget": 30000,
    "currency": "INR",
}


def _verified_attraction(
    place_id: str,
    name: str,
    lat: float,
    lon: float,
    *,
    closed_days: set[int] | None = None,
    open_hour: int = 9,
    close_hour: int = 17,
    visit_minutes: int = 90,
) -> Attraction:
    now = datetime(2027, 1, 1, 8, 0, tzinfo=UTC)
    closed = closed_days or set()
    periods = [
        {"open": {"day": d, "hour": open_hour, "minute": 0}, "close": {"day": d, "hour": close_hour, "minute": 0}}
        for d in range(7)
        if d not in closed
    ]
    return Attraction(
        place_id=place_id,
        name=name,
        latitude=lat,
        longitude=lon,
        category="historical_landmark",
        primary_category="historical_landmark",
        canonical_category="historical landmarks",
        opening_hours_status="verified",
        opening_hours=Hours(regular_periods=periods),
        source="google_places",
        source_retrieved_at=now,
        verification_status="provider_reported",
        business_status="operational",
        utc_offset_minutes=330,
        visit_duration_minutes=visit_minutes,
        admission_price_paise=5000,
        field_provenance={
            "place_id": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "coordinates": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "opening_hours": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "visit_duration": FieldProvenance(status="user_provided", source="user", retrieved_at=now),
            "admission_price": FieldProvenance(status="user_provided", source="user", retrieved_at=now),
        },
    )


def _routes_for(points: list[tuple[float, float]], duration_seconds: int = 600) -> list[dict]:
    return [
        {
            "origin": {"latitude": o[0], "longitude": o[1]},
            "destination": {"latitude": d[0], "longitude": d[1]},
            "travel_mode": "DRIVE",
            "distance_meters": 3000,
            "duration_seconds": duration_seconds,
            "route_status": "available",
            "source": "mock_fixture",
            "retrieved_at": "2027-01-01T00:00:00Z",
        }
        for o in points
        for d in points
        if o != d
    ]


def _base_setup():
    hotel = HotelOrigin(
        name="Taj Krishna",
        latitude=17.4126,
        longitude=78.4480,
        provenance="user_provided",
    )
    req = TravelRequest.model_validate({**TRIP_PAYLOAD, "hotel": hotel.model_dump()})
    a1 = _verified_attraction("p_1", "Charminar", 17.3616, 78.4747)
    a2 = _verified_attraction("p_2", "Golconda Fort", 17.3833, 78.4011)
    # 2027-01-10 is Sunday (Google day 0), 2027-01-11 is Monday (Google day 1).
    # Make p_3 closed on Sunday (day 0) so pinning it to Day 1 triggers an opening-hour conflict.
    a3 = _verified_attraction("p_3", "Salar Jung Museum", 17.3714, 78.4804, closed_days={0})
    attractions = [a1, a2, a3]
    pts = [(hotel.latitude, hotel.longitude), *[(a.latitude, a.longitude) for a in attractions]]
    routes = _routes_for(pts, duration_seconds=900)  # 15 min per leg
    v1 = plan_itinerary(
        uuid4(),
        req,
        attractions,
        version=1,
        selected_place_ids=["p_1", "p_2"],
        routes=routes,
    )
    return v1, attractions


def test_every_modification_type_invokes_cpsat_and_versions(monkeypatch) -> None:
    v1, attractions = _base_setup()
    calls = []
    real_opt = itinerary_service.optimize_itinerary

    def spy(opt_req):
        calls.append(opt_req)
        return real_opt(opt_req)

    monkeypatch.setattr(itinerary_service, "optimize_itinerary", spy)

    # 1. Add attraction (pinned)
    v2 = modify_proposal(
        v1,
        ItineraryModification(operation="add", place_id="p_3", pin=True),
        attractions,
    )
    assert v2["itinerary_version"] == 2
    assert v2["solver_optimality"] == "optimal"
    assert {v["place_id"] for v in v2["visits"]} == {"p_1", "p_2", "p_3"}
    assert "p_3" in v2["optimization_request"]["mandated_place_ids"]

    # 2. Protected pinned attraction cannot be removed without unpinning
    with pytest.raises(ValueError, match="protected pinned attraction"):
        modify_proposal(v2, ItineraryModification(operation="remove", place_id="p_3"), attractions)

    # 3. Remove non-pinned attraction
    v3 = modify_proposal(v2, ItineraryModification(operation="remove", place_id="p_2"), attractions)
    assert v3["itinerary_version"] == 3
    assert {v["place_id"] for v in v3["visits"]} == {"p_1", "p_3"}

    # 4. Replace attraction
    v4 = modify_proposal(
        v3,
        ItineraryModification(operation="replace", place_id="p_1", replacement_place_id="p_2"),
        attractions,
    )
    assert v4["itinerary_version"] == 4
    assert {v["place_id"] for v in v4["visits"]} == {"p_2", "p_3"}

    # 5. Change visit duration
    v5 = modify_proposal(
        v4,
        ItineraryModification(operation="set_duration", place_id="p_2", visit_minutes=120),
        attractions,
    )
    assert v5["itinerary_version"] == 5
    p2_visit = next(v for v in v5["visits"] if v["place_id"] == "p_2")
    assert p2_visit["visit_minutes"] == 120

    # 6. Change visit day (move p_2 to Day 3)
    v6 = modify_proposal(
        v5,
        ItineraryModification(operation="move_day", place_id="p_2", day=3),
        attractions,
    )
    assert v6["itinerary_version"] == 6
    p2_v6 = next(v for v in v6["visits"] if v["place_id"] == "p_2")
    assert p2_v6["day"] == 3

    # 7. Update visit preferences (preferred_start + priority)
    v7 = modify_proposal(
        v6,
        ItineraryModification(
            operation="update_preferences",
            place_id="p_2",
            preferred_start=660,
            priority=5,
        ),
        attractions,
    )
    assert v7["itinerary_version"] == 7

    # 8. Modify scheduling constraints (add transition buffer / rest break)
    v8 = modify_proposal(
        v7,
        ItineraryModification(
            operation="update_constraints",
            transition_buffer_minutes=45,
            max_daily_travel_minutes=120,
        ),
        attractions,
    )
    assert v8["itinerary_version"] == 8
    assert v8["optimization_request"]["transition_buffer_minutes"] == 45
    assert len(calls) == 7
    validate_proposal(ItineraryProposal.model_validate(v8))


def test_infeasible_opening_hours_and_travel_time_conflicts() -> None:
    v1, attractions = _base_setup()
    # Add p_3 (closed on Sunday / Day 1) pinned to Day 1 -> opening-hour conflict
    with pytest.raises(ModificationInfeasibleError) as exc_hours:
        modify_proposal(
            v1,
            ItineraryModification(operation="add", place_id="p_3", day=1, pin=True),
            attractions,
        )
    assert exc_hours.value.status == "infeasible"
    assert exc_hours.value.alternatives
    assert any("p_3" in w or "window" in w.lower() for w in exc_hours.value.warnings)

    # Duration exceeding opening window (9:00-17:00 = 480 min) -> infeasible
    with pytest.raises(ModificationInfeasibleError) as exc_dur:
        modify_proposal(
            v1,
            ItineraryModification(operation="set_duration", place_id="p_1", visit_minutes=600),
            attractions,
        )
    assert exc_dur.value.status == "infeasible"
    assert exc_dur.value.alternatives

    # Travel-time conflict: hotel->p_1->hotel is 30 min; cap at 10 min -> infeasible
    with pytest.raises(ModificationInfeasibleError) as exc_travel:
        modify_proposal(
            v1,
            ItineraryModification(operation="update_constraints", max_daily_travel_minutes=10),
            attractions,
        )
    assert exc_travel.value.status == "infeasible"
    assert exc_travel.value.alternatives


async def _create_ready_trip(client: httpx.AsyncClient) -> tuple[str, str, dict]:
    created = await client.post("/api/trips", json=TRIP_PAYLOAD)
    assert created.status_code == 202
    body = created.json()
    trip_id = body["trip_id"]
    token = body["access_token"]
    headers = {"X-Trip-Access-Token": token}
    for _ in range(80):
        res = await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)
        wf = res.json()
        if wf["status"] == "awaiting_review":
            return trip_id, token, wf
        await asyncio.sleep(0.05)
    raise AssertionError("Workflow did not reach awaiting_review")


@pytest.mark.anyio
async def test_hitl_version_history_concurrency_stale_approval_and_rollback() -> None:
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}
            wf_id = wf["workflow_id"]
            v1_hash = wf["content_hash"]
            v1_visits = [v["place_id"] for v in wf["proposal"]["visits"]]
            assert len(v1_visits) >= 2

            # 1. Infeasible modification returns 422 with structured details and rolls back cleanly
            infeasible_payload = {
                "itinerary_version": 1,
                "content_hash": v1_hash,
                "decision": "modify",
                "feedback": json.dumps(
                    {"operation": "set_duration", "place_id": v1_visits[0], "visit_minutes": 900}
                ),
            }
            bad_res = await client.post(
                f"/api/workflows/{wf_id}/decisions", headers=headers, json=infeasible_payload
            )
            assert bad_res.status_code == 422
            bad_err = bad_res.json()["error"]
            assert bad_err["code"] == "infeasible_modification"
            assert bad_err["details"]["status"] == "infeasible"
            assert bad_err["details"]["alternatives"]

            # Workflow remains at v1 awaiting_review
            after_fail = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
            assert after_fail["itinerary_version"] == 1
            assert after_fail["content_hash"] == v1_hash
            assert after_fail["status"] == "awaiting_review"

            # 2. Concurrent modifications on v1: only one may succeed; the other is rejected cleanly
            mod_a = {
                "itinerary_version": 1,
                "content_hash": v1_hash,
                "decision": "modify",
                "feedback": json.dumps(
                    {"operation": "set_duration", "place_id": v1_visits[0], "visit_minutes": 60}
                ),
            }
            mod_b = {
                "itinerary_version": 1,
                "content_hash": v1_hash,
                "decision": "modify",
                "feedback": json.dumps(
                    {"operation": "set_duration", "place_id": v1_visits[1], "visit_minutes": 75}
                ),
            }
            res_a, res_b = await asyncio.gather(
                client.post(f"/api/workflows/{wf_id}/decisions", headers=headers, json=mod_a),
                client.post(f"/api/workflows/{wf_id}/decisions", headers=headers, json=mod_b),
            )
            statuses = sorted([res_a.status_code, res_b.status_code])
            assert statuses == [200, 409]

            # Wait for workflow to settle back to awaiting_review at v2
            v2_wf = None
            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 2:
                    v2_wf = cur
                    break
                await asyncio.sleep(0.05)
            assert v2_wf is not None
            assert v2_wf["content_hash"] != v1_hash

            # 3. Version history preserves both v1 and v2
            itin = (await client.get(f"/api/trips/{trip_id}/itinerary", headers=headers)).json()
            assert itin["current_version"] == 2
            assert [v["version"] for v in itin["versions"]] == [1, 2]
            assert itin["versions"][0]["content_hash"] == v1_hash
            assert itin["versions"][1]["content_hash"] == v2_wf["content_hash"]

            # 4. Stale approval targeting v1 is rejected with 409
            stale_approve = await client.post(
                f"/api/workflows/{wf_id}/decisions",
                headers=headers,
                json={
                    "itinerary_version": 1,
                    "content_hash": v1_hash,
                    "decision": "approve",
                },
            )
            assert stale_approve.status_code == 409
            assert stale_approve.json()["error"]["code"] in (
                "duplicate_decision",
                "stale_itinerary_version",
            )

            # 5. Valid approval targeting v2 succeeds
            ok_approve = await client.post(
                f"/api/workflows/{wf_id}/decisions",
                headers=headers,
                json={
                    "itinerary_version": 2,
                    "content_hash": v2_wf["content_hash"],
                    "decision": "approve",
                },
            )
            assert ok_approve.status_code == 200
            assert ok_approve.json()["approval_status"] == "approved"
    finally:
        await runtime.stop()
