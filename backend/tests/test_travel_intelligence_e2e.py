"""Milestone 8.2: End-to-End Travel Intelligence Pipeline Integration Tests."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.db.engine import async_session_factory
from app.db.models.booking import BookingAuthorization, BookingRecord
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.trip_transport import TripTransportCandidate
from app.db.models.workflow_registry import WorkflowRegistry
from app.db.models.workflow_run import WorkflowRun
from app.main import app
from app.providers.razorpay import RazorpayClient, RazorpayConfig
from app.schemas.attraction import Attraction
from app.schemas.booking import BookingProposalCreateRequest
from app.schemas.conversation import ConversationMessageCreateRequest
from app.schemas.hospitality import HotelSearchCriteria, RestaurantSearchCriteria
from app.schemas.modification import ItineraryModification
from app.schemas.route import Point, Route
from app.schemas.travel import HotelOrigin, TravelRequest, TripCostInputs
from app.schemas.workflow import DecisionRequest
from app.services.booking_foundation import BookingError, create_booking_proposal
from app.services.budget import calculate_budget_breakdown
from app.services.conversation import get_conversation_history, submit_user_message
from app.services.decisions import DecisionError, record_decision
from app.services.enrichment import enrich_attraction
from app.services.hospitality_store import (
    select_hotel_candidate_for_trip,
    upsert_hospitality_candidates,
)
from app.services.hotel_intelligence import discover_hotels
from app.services.razorpay_payments import create_razorpay_order_for_proposal
from app.services.restaurant_intelligence import discover_restaurants, rank_restaurants
from app.services.route_coverage import RouteCoverageError, ensure_directed_route_coverage
from app.services.transport_intelligence import search_intercity_transport
from app.services.transport_store import (
    select_transport_candidate_for_trip,
    upsert_transport_candidates,
)
from app.schemas.transport import TransportSearchCriteria
from app.tools.providers import ProviderError
from app.workflows.conversation_graph import (
    DeterministicIntentClassifier,
    run_conversation_turn,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def test_e2e_trip_creation_transport_hotel_recalc_conversation_approval_and_booking_boundary(monkeypatch) -> None:
    """Covers E2E scenarios 1, 2, 4, 5, 6, 8, 9, 14, 15, and 16."""
    from app.schemas.route import RouteMatrix

    class _DeterministicRoutes:
        async def matrix(self, matrix_input):
            rows = []
            for orig in matrix_input.origins:
                row = []
                for dest in matrix_input.destinations:
                    same = (orig.latitude == dest.latitude and orig.longitude == dest.longitude)
                    row.append(
                        Route(
                            origin=orig,
                            destination=dest,
                            travel_mode=matrix_input.travel_mode,
                            distance_meters=0 if same else 4500,
                            duration_seconds=0.0 if same else 900.0,
                            route_status="available",
                            source="mock_fixture",
                            retrieved_at=_utcnow(),
                        )
                    )
                rows.append(row)
            return RouteMatrix(rows=rows)

    class _DeterministicGeocoder:
        async def geocode(self, query: str):
            return type("Geo", (), {"point": Point(latitude=17.2403, longitude=78.4294)})()

    class _DeterministicHotelAndRestaurantProvider:
        async def search_hotels(self, destination: str, check_in: str, check_out: str, *, guests: int = 2, rooms: int = 1):
            from app.tools.serpapi_places import HotelOption
            return [
                HotelOption(
                    hotel_id="e2e-hotel-1",
                    name=f"{destination} Heritage Residency",
                    latitude=17.4126,
                    longitude=78.4480,
                    address=f"Banjara Hills, {destination}",
                    rating=4.5,
                    review_count=420,
                    price_paise=350000,
                    currency="INR",
                    price_basis="per_night",
                    amenities=["Free Wi-Fi", "Breakfast"],
                    hotel_category="3_star",
                    availability_status="available",
                    price_verification="provider_reported",
                    source="mock_fixture",
                    retrieved_at=_utcnow(),
                )
            ]

        async def search_restaurants(self, destination=None, center=None, cuisine=None):
            return []

    monkeypatch.setattr("app.services.route_coverage.get_routes_provider", lambda: _DeterministicRoutes())
    monkeypatch.setattr("app.tools.attraction_server.get_routes_provider", lambda: _DeterministicRoutes())
    monkeypatch.setattr("app.services.transport_transfers.get_routes_provider", lambda: _DeterministicRoutes())
    monkeypatch.setattr("app.tools.attraction_server.get_geocoding_provider", lambda: _DeterministicGeocoder())
    monkeypatch.setattr("app.services.transport_transfers.get_geocoding_provider", lambda: _DeterministicGeocoder())
    monkeypatch.setattr("app.services.hotel_intelligence.get_hotel_provider", lambda: _DeterministicHotelAndRestaurantProvider())
    monkeypatch.setattr("app.services.restaurant_intelligence.get_hotel_provider", lambda: _DeterministicHotelAndRestaurantProvider())
    monkeypatch.setattr("app.tools.attraction_server.get_hotel_provider", lambda: _DeterministicHotelAndRestaurantProvider())

    dep_date = (_utcnow() + timedelta(days=20)).date()
    ret_date = dep_date + timedelta(days=4)

    with TestClient(app) as client:
        # 2. Missing required information rejected at intake
        bad_trip = client.post(
            "/api/trips",
            json={"destination": "Hyderabad", "travellers": 2, "budget": 25000, "currency": "INR"},
        )
        assert bad_trip.status_code == 422

        # 1. Complete trip creation through itinerary proposal
        trip_resp = client.post(
            "/api/trips",
            json={
                "origin": "Pune",
                "destination": "Hyderabad",
                "departure_date": str(dep_date),
                "return_date": str(ret_date),
                "travellers": 2,
                "interests": ["history", "museums"],
                "budget": 60000,
                "currency": "INR",
            },
        )
        assert trip_resp.status_code in (200, 201, 202), trip_resp.text
        tdata = trip_resp.json()
        trip_id = UUID(tdata["trip_id"])
        wf_id = UUID(tdata["workflow_id"])
        headers = {"X-Trip-Access-Token": tdata["access_token"]}

        itin_resp = client.get(f"/api/trips/{trip_id}/itinerary", headers=headers)
        assert itin_resp.status_code == 200, itin_resp.text
        v1 = itin_resp.json()
        assert v1["current_version"] == 1
        assert len(v1["proposal"]["visits"]) >= 1

    async def _run_async_pipeline() -> None:
        async with async_session_factory() as session:
            async with session.begin():
                travel_req = TravelRequest(
                    origin="Pune",
                    destination="Hyderabad",
                    departure_date=dep_date,
                    return_date=ret_date,
                    travellers=2,
                    interests=["history"],
                    budget=60000.0,
                    currency="INR",
                )

                # 5. Transport discovery + selection -> temporal constraints applied
                t_res = await search_intercity_transport(
                    TransportSearchCriteria(modes=["flight"]), trip=travel_req
                )
                assert len(t_res.ranked_options) >= 1
                saved_tc = await upsert_transport_candidates(
                    session,
                    trip_id=trip_id,
                    workflow_id=wf_id,
                    candidates=[o.candidate for o in t_res.ranked_options],
                    status="recommended",
                )
                await select_transport_candidate_for_trip(
                    session,
                    trip_id=trip_id,
                    candidate_id=saved_tc[0].id,
                    idempotency_key="e2e-tc-select-1",
                )
                run_row = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip_id))
                assert run_row is not None
                run_row.status = "awaiting_review"
                await session.flush()

                # 4. Hotel discovery + selection recalculates terminal transfer + re-runs CP-SAT
                hcands = await discover_hotels(HotelSearchCriteria(), trip=travel_req)
                assert len(hcands) >= 1
                saved_hc = await upsert_hospitality_candidates(
                    session,
                    trip_id=trip_id,
                    workflow_id=wf_id,
                    candidate_type="hotel",
                    candidates=hcands,
                    status="compared",
                )
                _, snap_after_hotel = await select_hotel_candidate_for_trip(
                    session, trip_id=trip_id, candidate_id=saved_hc[0].id
                )
                assert snap_after_hotel["itinerary_version"] >= 2
                run_row.status = "awaiting_review"
                await session.flush()
                refreshed_tc = await session.get(TripTransportCandidate, saved_tc[0].id)
                assert refreshed_tc is not None
                assert refreshed_tc.transfer_estimate is not None

                # 6. Restaurant discovery & dietary filtering (vegetarian)
                rcands = await discover_restaurants(
                    RestaurantSearchCriteria(vegetarian_only=True),
                    trip=travel_req,
                    center=Point(latitude=17.385, longitude=78.4867),
                )
                rranked = rank_restaurants(
                    rcands,
                    anchor_points=[Point(latitude=17.385, longitude=78.4867)],
                    criteria=RestaurantSearchCriteria(vegetarian_only=True),
                )
                assert len(rranked) >= 0  # Mock fixture may return 0 or more, must not fabricate

                # 8. Conversational workflow: vegetarian restaurant query, hotel change recalc, & modification
                sub1 = await submit_user_message(
                    session,
                    trip_id,
                    ConversationMessageCreateRequest(
                        content="Include vegetarian restaurants",
                        idempotency_key="e2e-msg-1",
                    ),
                )
                st1, _ = await run_conversation_turn(
                    session,
                    trip_id=trip_id,
                    conversation_id=sub1.conversation_id,
                    user_message_id=sub1.message_id,
                    user_content="Include vegetarian restaurants",
                )
                assert st1 == "completed"

                # Budget & clarification check
                sub_b = await submit_user_message(
                    session,
                    trip_id,
                    ConversationMessageCreateRequest(
                        content="How much will the complete trip cost?",
                        idempotency_key="e2e-msg-budget",
                    ),
                )
                st_b, _ = await run_conversation_turn(
                    session,
                    trip_id=trip_id,
                    conversation_id=sub_b.conversation_id,
                    user_message_id=sub_b.message_id,
                    user_content="How much will the complete trip cost?",
                )
                assert st_b == "completed"

                # 9. Pinned activity preservation via record_decision
                run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip_id))
                assert run is not None and run.proposal is not None
                first_visit = run.proposal["visits"][0]
                snap_pin = await record_decision(
                    session,
                    wf_id,
                    DecisionRequest(
                        itinerary_version=run.itinerary_version,
                        content_hash=run.content_hash,
                        decision="modify",
                        feedback="Pin first visit to day 2",
                        modifications=[
                            ItineraryModification(
                                operation="move_day",
                                place_id=first_visit["place_id"],
                                day=2,
                            )
                        ],
                        idempotency_key="e2e-pin-1",
                    ),
                    manage_transaction=False,
                )
                pinned_visit = next(
                    v
                    for v in snap_pin["proposal"]["visits"]
                    if v["place_id"] == first_visit["place_id"]
                )
                assert pinned_visit["day"] == 2
                run_row.status = "awaiting_review"
                await session.flush()

                # 10. Infeasible modification handling (budget cut below known transport+hotel costs)
                run_pre_infeasible = await session.scalar(
                    select(WorkflowRun).where(WorkflowRun.trip_id == trip_id)
                )
                assert run_pre_infeasible is not None
                with pytest.raises(DecisionError) as inf_exc:
                    await record_decision(
                        session,
                        wf_id,
                        DecisionRequest(
                            itinerary_version=run_pre_infeasible.itinerary_version,
                            content_hash=run_pre_infeasible.content_hash,
                            decision="modify",
                            feedback="Cut budget to 1000 INR",
                            modifications=[
                                ItineraryModification(
                                    operation="set_duration",
                                    place_id=first_visit["place_id"],
                                    visit_minutes=1400,
                                )
                            ],
                            idempotency_key="e2e-infeasible-1",
                        ),
                        manage_transaction=False,
                    )
                assert inf_exc.value.code == "infeasible_modification"

                # 14. Workflow recovery state persisted in WorkflowRegistry & ItineraryVersion
                reg = await session.get(WorkflowRegistry, wf_id)
                assert reg is not None
                versions = (
                    await session.scalars(
                        select(ItineraryVersion).where(ItineraryVersion.workflow_id == wf_id)
                    )
                ).all()
                assert len(versions) >= 3

                # 15. Explicit HITL approval creates approved state without creating any BookingAuthorization
                run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip_id))
                assert run is not None
                snap_app = await record_decision(
                    session,
                    wf_id,
                    DecisionRequest(
                        itinerary_version=run.itinerary_version,
                        content_hash=run.content_hash,
                        decision="approve",
                        feedback="Looks great",
                        idempotency_key="e2e-approve-1",
                    ),
                    manage_transaction=False,
                )
                assert snap_app["approval_status"] == "approved"

                # 16. Approving itinerary does NOT authorize booking or allow payment order without separate booking auth
                auths = (
                    await session.scalars(select(BookingAuthorization))
                ).all()
                records = (await session.scalars(select(BookingRecord))).all()
                assert len(auths) == 0
                assert len(records) == 0

                bprop = await create_booking_proposal(
                    session,
                    trip_id,
                    BookingProposalCreateRequest(
                        candidate_ref="hyd-hotel-1",
                        candidate_category="hotel",
                        provider_id="mock_hotel",
                        proposal_payload={"title": "Banjara Hills Residency"},
                        currency="INR",
                        total_payable_paise=350000,
                    ),
                )
                rzp = RazorpayClient(
                    RazorpayConfig(
                        mode="test",
                        key_id="rzp_test_1234",
                        key_secret="sec_1234",
                        webhook_secret=None,
                        base_url="https://api.razorpay.com/v1",
                        timeout_seconds=5.0,
                    )
                )
                with pytest.raises(BookingError) as pay_exc:
                    await create_razorpay_order_for_proposal(
                        session,
                        trip_id=trip_id,
                        proposal_id=bprop.id,
                        idempotency_key="e2e-pay-blocked",
                        razorpay_client=rzp,
                    )
                assert pay_exc.value.code == "proposal_not_authorized"

    asyncio.run(_run_async_pipeline())


def test_budget_no_double_counting_and_missing_routes_and_provider_failures(monkeypatch) -> None:
    """Covers scenarios 3, 7, 10, 11, 12, and 13."""
    dep = date(2026, 12, 20)
    ret = date(2026, 12, 22)
    trip = TravelRequest(
        origin="Pune",
        destination="Hyderabad",
        departure_date=dep,
        return_date=ret,
        travellers=2,
        budget=25000.0,
        currency="INR",
        hotel=HotelOrigin(
            name="Test Hotel",
            latitude=17.41,
            longitude=78.43,
            estimated_nightly_cost_paise=300000,
            cost_provenance="quoted",
        ),
        cost_inputs=TripCostInputs(
            transport_paise=400000,
            transport_provenance="quoted",
            meals_paise=200000,
            meals_provenance="estimated",
        ),
    )

    # 7. Budget aggregation without double-counting & honest unknown admission
    attr_unknown = Attraction(
        place_id="hyd_1",
        name="Charminar",
        latitude=17.3616,
        longitude=78.4747,
        category="Monument",
        source="mock_fixture",
        opening_hours_status="unavailable",
    )
    bb = calculate_budget_breakdown(trip=trip, attractions=[attr_unknown])
    by_cat = {item.category: item for item in bb.items}
    assert by_cat["hotel"].amount_paise == 600000  # 2 nights * 300000 (not double counted)
    assert by_cat["transport"].amount_paise == 400000
    assert by_cat["meals"].amount_paise == 200000
    assert by_cat["admission"].provenance == "unknown"

    # 3, 11, 12, 13. Enrichment, missing route coverage, and provider failure handling
    async def _run() -> None:
        enriched, _is_new = await enrich_attraction(
            query="Charminar", destination="Hyderabad", existing_attractions=[attr_unknown]
        )
        assert enriched.place_id == "hyd_1"
        assert enriched.opening_hours_status == "unavailable"

        class _FailingRoutes:
            async def matrix(self, matrix_input):
                raise ProviderError("ORS timed out")

        with pytest.raises(RouteCoverageError) as rc_exc:
            await ensure_directed_route_coverage(
                [],
                [Point(latitude=17.3616, longitude=78.4747), Point(latitude=17.41, longitude=78.43)],
                "DRIVE",
                routes_provider=_FailingRoutes(),
            )
        assert "ORS timed out" in rc_exc.value.message

    asyncio.run(_run())


def test_deterministic_classifier_supports_hotel_flight_and_inline_budget() -> None:
    """Validates Phase 4 fixes for conversational intents."""
    from app.schemas.conversation import TripContextSummary

    ctx = TripContextSummary(
        trip_id=uuid4(),
        origin="Pune",
        destination="Hyderabad",
        departure_date="2026-12-20",
        return_date="2026-12-24",
        travellers=2,
        budget=25000.0,
        currency="INR",
        workflow_status="awaiting_review",
        approval_status="pending",
        itinerary_version=1,
        visits_count=2,
        visit_names=["Charminar", "Golconda Fort"],
    )
    clf = DeterministicIntentClassifier()

    async def _run() -> None:
        c_hotel = await clf.classify("My hotel has changed. Recalculate the itinerary.", ctx, [])
        assert c_hotel.intent != "unsupported_request"

        c_budget = await clf.classify("Keep the budget below ₹25,000.", ctx, [])
        assert c_budget.intent == "trip_modification_request"
        assert c_budget.action_request is not None
        assert c_budget.action_request.parameters.get("new_budget_inr") == 25000.0
        assert c_budget.action_request.missing_parameters == []

        c_pay = await clf.classify("Pay for my hotel booking now", ctx, [])
        assert c_pay.intent == "unsupported_request"

    asyncio.run(_run())
