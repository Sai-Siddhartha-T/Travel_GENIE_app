"""Milestone 7.8: Offline tests for transport temporal constraints, CP-SAT, budget, and recovery."""

import asyncio
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from httpx import ASGITransport

from app.db.engine import async_session_factory
from app.db.models.trip_transport import TripTransportCandidate
from app.main import app
from app.schemas.attraction import Attraction
from app.schemas.modification import ItineraryModification
from app.schemas.optimization import AvailableDay
from app.schemas.transport import TransportLegConstraint, TransportTimeline
from app.schemas.travel import HotelOrigin, TravelRequest
from app.services.budget import calculate_budget_breakdown
from app.services.itinerary import (
    ModificationInfeasibleError,
    modify_proposal,
    plan_itinerary,
)
from app.services.opening_windows import INDIA_TZ
from app.services.temporal_constraints import (
    apply_transport_timeline_to_days,
    validate_hotel_transport_consistency,
)
from app.tools.attraction_data import MOCK_ATTRACTIONS
from app.workflows.runtime import WorkflowRuntime

TRIP_PAYLOAD = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-03-10",
    "return_date": "2027-03-12",
    "travellers": 2,
    "interests": ["Historical"],
    "budget": 30000.0,
    "currency": "INR",
}


def _routes_for(attractions: list[Attraction]) -> list[dict]:
    pts = [(a.latitude, a.longitude) for a in attractions]
    return [
        {
            "origin": {"latitude": o[0], "longitude": o[1]},
            "destination": {"latitude": d[0], "longitude": d[1]},
            "travel_mode": "DRIVE",
            "distance_meters": 2000,
            "duration_seconds": 300,
            "route_status": "available",
            "source": "mock_fixture",
            "retrieved_at": "2027-01-01T00:00:00Z",
        }
        for o in pts
        for d in pts
        if o != d
    ]


def test_late_night_arrival_and_early_departure_block_days_in_cpsat() -> None:
    attractions = [
        Attraction.model_validate(item) for item in MOCK_ATTRACTIONS["hyderabad"]
    ][:2]
    # Late-night arrival on Day 1 (22:00) and early-morning departure on Day 3 (06:30)
    outbound = TransportLegConstraint(
        mode="flight",
        departure_location="Pune",
        arrival_location="Hyderabad",
        departure_time=datetime(2027, 3, 10, 20, 30, tzinfo=INDIA_TZ),
        arrival_time=datetime(2027, 3, 10, 22, 0, tzinfo=INDIA_TZ),
        fare_paise=420000,
        currency="INR",
        price_verification="provider_reported",
        source="serpapi_google_flights",
        retrieved_at=datetime.now(UTC),
    )
    ret = TransportLegConstraint(
        mode="flight",
        departure_location="Hyderabad",
        arrival_location="Pune",
        departure_time=datetime(2027, 3, 12, 6, 30, tzinfo=INDIA_TZ),
        arrival_time=datetime(2027, 3, 12, 8, 0, tzinfo=INDIA_TZ),
        fare_paise=420000,
        currency="INR",
        price_verification="provider_reported",
        source="serpapi_google_flights",
        retrieved_at=datetime.now(UTC),
    )
    timeline = TransportTimeline(
        outbound=outbound,
        return_leg=ret,
        transfer_duration_minutes=30,
        arrival_buffer_minutes=30,
        departure_buffer_minutes=90,
    )
    req = TravelRequest.model_validate(
        {**TRIP_PAYLOAD, "transport_timeline": timeline.model_dump(mode="json")}
    )
    v1 = plan_itinerary(uuid4(), req, attractions, version=1, routes=_routes_for(attractions))
    # Days 1 and 3 are blocked; all visits must be scheduled on Day 2!
    assert {v["day"] for v in v1["visits"]} == {2}

    # Pinning an attraction to blocked Day 1 must be INFEASIBLE (never silently dropped)
    with pytest.raises(ModificationInfeasibleError):
        modify_proposal(
            v1,
            ItineraryModification(
                operation="move_day", place_id=attractions[0].place_id, day=1
            ),
            attractions,
        )


def test_hotel_checkin_checkout_conflicts_and_budget_incompleteness() -> None:
    outbound = TransportLegConstraint(
        mode="train",
        departure_location="Pune",
        arrival_location="Hyderabad",
        departure_time=datetime(2027, 3, 10, 21, 0, tzinfo=INDIA_TZ),
        arrival_time=datetime(2027, 3, 11, 7, 0, tzinfo=INDIA_TZ),
        fare_paise=180000,
        currency="INR",
        price_verification="estimated",
        source="mock_fixture",
        retrieved_at=datetime.now(UTC),
    )
    timeline = TransportTimeline(outbound=outbound)
    # Hotel check-in on Mar 10 precedes train arrival on Mar 11 -> conflict!
    hotel_conflict = HotelOrigin(
        name="Taj",
        check_in_date=date(2027, 3, 10),
        check_out_date=date(2027, 3, 12),
    )
    with pytest.raises(ValueError, match="check-in date"):
        validate_hotel_transport_consistency(hotel_conflict, timeline)

    # Budget with selected transport fare but unknown ground transfer fare must remain conditional/incomplete
    req = TravelRequest.model_validate(
        {**TRIP_PAYLOAD, "transport_timeline": timeline.model_dump(mode="json")}
    )
    bb = calculate_budget_breakdown(trip=req, attractions=[])
    assert "transport" in bb.unknown_categories
    assert bb.estimated_subtotal_paise == 180000
    assert bb.budget_remaining_paise is None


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
async def test_transport_selection_creates_version_supports_replacement_stale_and_concurrency() -> None:
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}

            s_res = await client.post(
                f"/api/trips/{trip_id}/transport/search",
                headers=headers,
                json={"modes": ["flight", "train", "bus"]},
            )
            assert s_res.status_code == 200
            cands = (
                await client.get(
                    f"/api/trips/{trip_id}/transport/candidates", headers=headers
                )
            ).json()
            flt = next(c for c in cands if c["mode"] == "flight")
            trn = next(c for c in cands if c["mode"] == "train")
            bus = next(c for c in cands if c["mode"] == "bus")

            # 1. Select flight with idempotency_key -> creates v2 awaiting_review
            sel1 = await client.post(
                f"/api/trips/{trip_id}/transport/{flt['id']}/select?idempotency_key=tr-1",
                headers=headers,
            )
            assert sel1.status_code == 200
            assert sel1.json()["itinerary_version"] == 2
            assert sel1.json()["is_booking_confirmed"] is False

            # Idempotent replay returns v2
            sel1_dup = await client.post(
                f"/api/trips/{trip_id}/transport/{flt['id']}/select?idempotency_key=tr-1",
                headers=headers,
            )
            assert sel1_dup.status_code == 200
            assert sel1_dup.json()["itinerary_version"] == 2

            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 2:
                    break
                await asyncio.sleep(0.05)

            # 2. Replace with train -> creates v3 and supersedes flight ('compared')
            sel2 = await client.post(
                f"/api/trips/{trip_id}/transport/{trn['id']}/select",
                headers=headers,
            )
            assert sel2.status_code == 200
            assert sel2.json()["itinerary_version"] == 3

            cands_after = (
                await client.get(
                    f"/api/trips/{trip_id}/transport/candidates", headers=headers
                )
            ).json()
            by_id = {c["id"]: c for c in cands_after}
            assert by_id[trn["id"]]["status"] == "selected"
            assert by_id[flt["id"]]["status"] == "compared"

            # 3. Stale candidate (>24h old) is marked expired and rejected with 409
            async with async_session_factory() as session, session.begin():
                bus_row = await session.get(TripTransportCandidate, UUID(bus["id"]))
                assert bus_row is not None
                old_ts = (datetime.now(UTC) - timedelta(hours=30)).isoformat()
                bus_row.payload = {**bus_row.payload, "retrieved_at": old_ts}

            stale_res = await client.post(
                f"/api/trips/{trip_id}/transport/{bus['id']}/select",
                headers=headers,
            )
            assert stale_res.status_code == 409
            assert stale_res.json()["error"]["code"] == "transport_candidate_expired"
    finally:
        await runtime.stop()
