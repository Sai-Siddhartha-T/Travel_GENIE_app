"""Deterministic request and itinerary validation tests."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.attraction import Attraction, FieldProvenance, Hours
from app.schemas.itinerary import ItineraryProposal
from app.schemas.optimization import OptimizationResult
from app.schemas.travel import HotelOrigin, TravelRequest, TripCostInputs
from app.services import itinerary as itinerary_service
from app.services.itinerary import (
    build_proposal,
    modify_proposal,
    plan_itinerary,
    validate_proposal,
    validate_trip_request,
)
from app.tools.attraction_data import MOCK_ATTRACTIONS

REQUEST = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-01-10",
    "return_date": "2027-01-12",
    "travellers": 2,
    "interests": [],
    "budget": 30000,
    "currency": "INR",
}


def _request(**overrides: object) -> TravelRequest:
    return TravelRequest.model_validate({**REQUEST, **overrides})


def _proposal() -> dict:
    attractions = [
        Attraction.model_validate(item) for item in MOCK_ATTRACTIONS["hyderabad"]
    ]
    points = [(a.latitude, a.longitude) for a in attractions]
    routes = [
        {
            "origin": {"latitude": origin[0], "longitude": origin[1]},
            "destination": {"latitude": destination[0], "longitude": destination[1]},
            "travel_mode": "DRIVE",
            "distance_meters": 1500,
            "duration_seconds": 300,
            "route_status": "available",
            "source": "mock_fixture",
            "retrieved_at": "2027-01-01T00:00:00Z",
        }
        for origin in points
        for destination in points
        if origin != destination
    ]
    return build_proposal(uuid4(), _request(), attractions, version=1, routes=routes)


def _google_attraction(place_id: str, name: str, lat: float, lon: float, admission: int = 5000) -> Attraction:
    now = datetime(2027, 1, 1, 8, 0, tzinfo=UTC)
    return Attraction(
        place_id=place_id,
        name=name,
        latitude=lat,
        longitude=lon,
        category="historical_landmark",
        primary_category="historical_landmark",
        canonical_category="historical landmarks",
        opening_hours_status="verified",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 17, "minute": 0}}
                for d in range(7)
            ]
        ),
        source="google_places",
        source_retrieved_at=now,
        verification_status="provider_reported",
        business_status="operational",
        utc_offset_minutes=330,
        visit_duration_minutes=90,
        admission_price_paise=admission,
        field_provenance={
            "place_identity": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "coordinates": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "opening_hours": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "visit_duration": FieldProvenance(status="user_provided", source="user", retrieved_at=now),
            "admission_price": FieldProvenance(status="user_provided", source="user", retrieved_at=now),
        },
    )


def test_validate_trip_request_enforces_inr() -> None:
    with pytest.raises(ValueError, match="INR"):
        validate_trip_request(_request(currency="USD"))


def test_validate_proposal_accepts_mock_fixture_itinerary() -> None:
    validate_proposal(ItineraryProposal.model_validate(_proposal()))


def test_proposal_schema_rejects_empty_visits() -> None:
    with pytest.raises(ValidationError):
        ItineraryProposal.model_validate({**_proposal(), "visits": []})


def test_validate_proposal_rejects_non_mock_provenance() -> None:
    with pytest.raises(ValueError, match="mock provenance"):
        validate_proposal(
            ItineraryProposal.model_validate(
                {**_proposal(), "is_mock_data": False}
            )
        )


def test_validate_proposal_rejects_non_fixture_source() -> None:
    data = _proposal()
    data["visits"][0]["source"] = "live_api"
    with pytest.raises(ValueError, match="non-fixture provenance"):
        validate_proposal(ItineraryProposal.model_validate(data))


def test_validate_proposal_rejects_verified_opening_hours() -> None:
    data = _proposal()
    data["visits"][0]["opening_hours_status"] = "verified"
    with pytest.raises(ValueError, match="unverified opening hours"):
        validate_proposal(ItineraryProposal.model_validate(data))


def test_plan_and_validate_google_places_with_verified_budget() -> None:
    hotel = HotelOrigin(
        name="Taj Krishna",
        latitude=17.4126,
        longitude=78.4480,
        check_in_date="2027-01-10",
        check_out_date="2027-01-12",
        provenance="user_provided",
        estimated_nightly_cost_paise=200000,
        cost_provenance="quoted",
    )
    cost_inputs = TripCostInputs(
        transport_paise=100000,
        transport_provenance="confirmed",
        meals_paise=150000,
        meals_provenance="quoted",
        other_paise=50000,
        other_provenance="confirmed",
    )
    req = _request(hotel=hotel, cost_inputs=cost_inputs)
    attractions = [
        _google_attraction("g_1", "Charminar", 17.3616, 78.4747, admission=5000),
        _google_attraction("g_2", "Golconda Fort", 17.3833, 78.4011, admission=10000),
    ]
    pts = [
        {"latitude": hotel.latitude, "longitude": hotel.longitude},
        {"latitude": attractions[0].latitude, "longitude": attractions[0].longitude},
        {"latitude": attractions[1].latitude, "longitude": attractions[1].longitude},
    ]
    routes = [
        {
            "origin": origin,
            "destination": dest,
            "travel_mode": req.travel_mode,
            "distance_meters": 1000,
            "duration_seconds": 300,
            "route_status": "available",
            "source": "mock_fixture",
            "retrieved_at": "2027-01-01T00:00:00Z",
        }
        for origin in pts
        for dest in pts
        if origin != dest
    ]
    raw = plan_itinerary(uuid4(), req, attractions, version=1, routes=routes)
    proposal = ItineraryProposal.model_validate(raw)
    validate_proposal(proposal)

    assert proposal.is_mock_data is False
    assert proposal.schedule_status in ("verified", "conditional")
    assert proposal.solver_optimality == "optimal"
    assert proposal.budget_confidence == "verified"
    assert proposal.budget_fit == "within_budget"
    # Admission: (5000 + 10000) * 2 = 30000; hotel: 2 * 200000 = 400000;
    # transport: 100000; meals: 150000; other: 50000 => 730000 paise = 7300.00 INR
    assert proposal.estimated_total_cost == Decimal("7300")
    assert proposal.hotel_origin is not None and proposal.hotel_origin.name == "Taj Krishna"

    # Tampering with budget_fit or is_mock_data is rejected.
    with pytest.raises(ValueError, match="Budget fit"):
        validate_proposal(proposal.model_copy(update={"budget_fit": "unknown"}))
    with pytest.raises(ValueError, match="is_mock_data"):
        validate_proposal(proposal.model_copy(update={"is_mock_data": True}))


def test_modify_proposal_preserves_google_places_hotel_and_cost_inputs() -> None:
    hotel = HotelOrigin(
        name="Taj Krishna",
        latitude=17.4126,
        longitude=78.4480,
        estimated_nightly_cost_paise=200000,
        cost_provenance="quoted",
    )
    cost_inputs = TripCostInputs(
        transport_paise=100000,
        transport_provenance="confirmed",
        meals_paise=150000,
        meals_provenance="confirmed",
        other_paise=0,
        other_provenance="confirmed",
    )
    req = _request(hotel=hotel, cost_inputs=cost_inputs)
    attractions = [
        _google_attraction("g_1", "Charminar", 17.3616, 78.4747, admission=5000),
        _google_attraction("g_2", "Golconda Fort", 17.3833, 78.4011, admission=10000),
    ]
    hotel_point = {"latitude": hotel.latitude, "longitude": hotel.longitude}
    g1_point = {"latitude": attractions[0].latitude, "longitude": attractions[0].longitude}
    g1_routes = [
        {"origin": origin, "destination": dest, "travel_mode": req.travel_mode,
         "distance_meters": 1000, "duration_seconds": 300, "route_status": "available",
         "source": "mock_fixture", "retrieved_at": "2027-01-01T00:00:00Z"}
        for origin, dest in [(hotel_point, g1_point), (g1_point, hotel_point)]
    ]
    v1 = plan_itinerary(uuid4(), req, attractions, version=1, selected_place_ids=["g_1"], routes=g1_routes)
    with pytest.raises(ValueError, match="cannot be scheduled"):
        modify_proposal(v1, "g_2", attractions)
    stop_point = {"latitude": attractions[1].latitude, "longitude": attractions[1].longitude}
    v1["routes"] = [
        {"origin": origin, "destination": dest, "travel_mode": req.travel_mode,
         "distance_meters": 1000, "duration_seconds": 300, "route_status": "available",
         "source": "mock_fixture", "retrieved_at": "2027-01-01T00:00:00Z"}
        for origin, dest in [(hotel_point, stop_point), (stop_point, hotel_point)]
    ]
    v2 = modify_proposal(v1, "g_2", attractions)
    assert v2["solver_optimality"] == "optimal"
    assert v1["itinerary_version"] == 1
    parsed = ItineraryProposal.model_validate(v2)
    validate_proposal(parsed)
    assert parsed.itinerary_version == 2
    assert parsed.is_mock_data is False
    assert [v.place_id for v in parsed.visits] == ["g_2"]
    assert parsed.hotel_origin is not None and parsed.hotel_origin.name == "Taj Krishna"
    assert parsed.budget_breakdown is not None
    assert parsed.budget_breakdown.known_subtotal_paise == 670000


def test_modify_proposal_always_uses_authoritative_optimizer(monkeypatch) -> None:
    attractions = [
        Attraction.model_validate(item) for item in MOCK_ATTRACTIONS["hyderabad"]
    ]
    points = [(a.latitude, a.longitude) for a in attractions]
    routes = [
        {
            "origin": {"latitude": origin[0], "longitude": origin[1]},
            "destination": {"latitude": destination[0], "longitude": destination[1]},
            "travel_mode": "DRIVE",
            "distance_meters": 1500,
            "duration_seconds": 300,
            "route_status": "available",
            "source": "mock_fixture",
            "retrieved_at": "2027-01-01T00:00:00Z",
        }
        for origin in points
        for destination in points
        if origin != destination
    ]
    v1 = build_proposal(uuid4(), _request(), attractions, version=1, routes=routes)
    original_order = [visit["place_id"] for visit in v1["visits"]]
    original_version = v1["itinerary_version"]
    original_json = ItineraryProposal.model_validate(v1).model_dump(mode="json")

    seen = []
    real_optimize = itinerary_service.optimize_itinerary

    def observe(request):
        seen.append(request)
        return real_optimize(request)

    monkeypatch.setattr(itinerary_service, "optimize_itinerary", observe)

    v2 = modify_proposal(v1, "hyd_003, hyd_001", attractions)

    assert len(seen) == 1
    solver_request = seen[0]
    assert solver_request.preserve_selection_order is True
    assert solver_request.allow_exclusions is False
    assert [s.attraction.place_id for s in solver_request.selected] == [
        "hyd_003",
        "hyd_001",
    ]
    assert v2["itinerary_version"] == 2
    assert v2["solver_optimality"] == "optimal"
    assert [visit["place_id"] for visit in v2["visits"]] == ["hyd_003", "hyd_001"]

    # The original version is immutable and is never reordered in place.
    assert v1["itinerary_version"] == original_version
    assert [visit["place_id"] for visit in v1["visits"]] == original_order
    assert ItineraryProposal.model_validate(v1).model_dump(mode="json") == original_json


def test_modify_proposal_rejects_infeasible_with_actionable_detail(monkeypatch) -> None:
    v1 = _proposal()
    attractions = [
        Attraction.model_validate(item) for item in MOCK_ATTRACTIONS["hyderabad"]
    ]
    original_json = ItineraryProposal.model_validate(v1).model_dump(mode="json")

    def infeasible(_request):
        return OptimizationResult(
            status="infeasible",
            solver_status="INFEASIBLE",
            days=[],
            warnings=["hyd_003 cannot fit before its verified closing time."],
            alternatives=["Remove hyd_003 or allow another itinerary day."],
        )

    monkeypatch.setattr(itinerary_service, "optimize_itinerary", infeasible)

    with pytest.raises(ValueError) as excinfo:
        modify_proposal(v1, "hyd_003, hyd_001", attractions)

    message = str(excinfo.value)
    assert "cannot be scheduled (infeasible)" in message
    assert "verified closing time" in message
    assert "another itinerary day" in message
    assert ItineraryProposal.model_validate(v1).model_dump(mode="json") == original_json
