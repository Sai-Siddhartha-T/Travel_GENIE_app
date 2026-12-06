"""Deterministic unit tests for Budget Intelligence and HotelOrigin/TripCostInputs schemas."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.attraction import Attraction, FieldProvenance
from app.schemas.itinerary import ItineraryProposal, PlannedVisit
from app.schemas.optimization import Selection
from app.schemas.route import Point
from app.schemas.travel import HotelOrigin, TravelRequest, TripCostInputs
from app.services.budget import budget_estimated_total_cost, calculate_budget_breakdown

BASE_TRIP = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": date(2027, 2, 10),
    "return_date": date(2027, 2, 12),
    "travellers": 2,
    "interests": ["Historical"],
    "budget": 20000.0,
    "currency": "INR",
}


def _attraction(place_id: str, admission_paise: int | None = None, prov_status: str = "unknown") -> Attraction:
    prov = {}
    if admission_paise is not None or prov_status != "unknown":
        prov["admission_price"] = FieldProvenance(
            status=prov_status,
            source="google_places" if prov_status == "verified_provider" else "user",
            retrieved_at=datetime(2027, 2, 1, tzinfo=UTC),
        )
    return Attraction(
        place_id=place_id,
        name=f"Attraction {place_id}",
        latitude=17.36,
        longitude=78.47,
        category="Historical",
        opening_hours_status="not_verified",
        source="mock_fixture",
        country="India",
        admission_price_paise=admission_paise,
        field_provenance=prov,
    )


def test_all_unknown_costs_never_claim_within_budget():
    trip = TravelRequest.model_validate(BASE_TRIP)
    selections = [Selection(attraction=_attraction("hyd_001")), Selection(attraction=_attraction("hyd_002"))]
    breakdown = calculate_budget_breakdown(trip=trip, selections=selections)

    assert breakdown.total_budget_paise == 2_000_000
    assert breakdown.known_subtotal_paise == 0
    assert breakdown.estimated_subtotal_paise == 0
    assert breakdown.total_accounted_paise == 0
    assert breakdown.unknown_categories == ["admission", "transport", "hotel", "meals", "other"]
    assert breakdown.budget_remaining_paise is None
    assert breakdown.remaining_after_known_paise == 2_000_000
    assert breakdown.budget_confidence == "unknown"
    assert breakdown.budget_fit == "unknown"
    assert budget_estimated_total_cost(breakdown) is None


def test_partial_known_and_estimated_is_conditional_and_honest():
    trip = TravelRequest.model_validate({
        **BASE_TRIP,
        "cost_inputs": {
            "transport_paise": 300_000,
            "transport_provenance": "quoted",
            "meals_paise": 200_000,
            "meals_provenance": "estimated",
        },
    })
    # One verified paid stop, one unknown-price stop
    selections = [
        Selection(attraction=_attraction("hyd_001", admission_paise=5_000, prov_status="verified_provider")),
        Selection(attraction=_attraction("hyd_002", admission_paise=None, prov_status="unknown")),
    ]
    breakdown = calculate_budget_breakdown(trip=trip, selections=selections)

    # 5000 * 2 travellers = 10_000 confirmed admission + 300_000 quoted transport
    assert breakdown.known_subtotal_paise == 310_000
    assert breakdown.estimated_subtotal_paise == 200_000
    assert breakdown.total_accounted_paise == 510_000
    assert breakdown.unknown_categories == ["admission", "hotel", "other"]
    assert breakdown.budget_remaining_paise is None
    assert breakdown.remaining_after_known_paise == 2_000_000 - 310_000
    assert breakdown.budget_confidence == "conditional"
    assert breakdown.budget_fit == "unknown"
    assert budget_estimated_total_cost(breakdown) is None


def test_hotel_origin_nightly_rate_derivation_and_override():
    hotel = HotelOrigin(
        name="Banjara Inn",
        latitude=17.4126,
        longitude=78.4480,
        check_in_date=date(2027, 2, 10),
        check_out_date=date(2027, 2, 12),
        estimated_nightly_cost_paise=400_000,  # 4000 INR/night * 2 nights = 800_000 paise
        cost_provenance="quoted",
    )
    trip = TravelRequest.model_validate({**BASE_TRIP, "hotel": hotel})
    selections = [
        Selection(attraction=_attraction("hyd_001"), admission_paise=0),
    ]
    cost_inputs = TripCostInputs(
        transport_paise=250_000,
        transport_provenance="confirmed",
        meals_paise=150_000,
        meals_provenance="confirmed",
        other_paise=50_000,
        other_provenance="confirmed",
    )
    breakdown = calculate_budget_breakdown(trip=trip, selections=selections, cost_inputs=cost_inputs)

    assert breakdown.known_subtotal_paise == 1_250_000
    assert breakdown.estimated_subtotal_paise == 0
    assert breakdown.unknown_categories == []
    assert breakdown.budget_confidence == "verified"
    assert breakdown.budget_fit == "within_budget"
    assert breakdown.budget_remaining_paise == 750_000
    assert budget_estimated_total_cost(breakdown) == Decimal("12500")

    # Explicit cost_inputs.hotel_paise overrides HotelOrigin nightly estimate
    override_inputs = cost_inputs.model_copy(
        update={"hotel_paise": 900_000, "hotel_provenance": "estimated"}
    )
    overridden = calculate_budget_breakdown(trip=trip, selections=selections, cost_inputs=override_inputs)
    assert overridden.known_subtotal_paise == 450_000
    assert overridden.estimated_subtotal_paise == 900_000
    assert overridden.budget_confidence == "conditional"
    assert overridden.budget_fit == "within_budget"
    assert overridden.budget_remaining_paise == 650_000


def test_hotel_origin_partial_check_in_date_uses_remaining_trip_nights():
    # Trip is 2027-02-10..2027-02-12 (2 trip nights), but check_in_date is 2027-02-11 (1 night)
    hotel = HotelOrigin(
        name="Late Checkin Inn",
        latitude=17.4126,
        longitude=78.4480,
        check_in_date=date(2027, 2, 11),
        check_out_date=None,
        estimated_nightly_cost_paise=300_000,
        cost_provenance="quoted",
    )
    trip = TravelRequest.model_validate({**BASE_TRIP, "hotel": hotel})
    breakdown = calculate_budget_breakdown(
        trip=trip,
        selections=[Selection(attraction=_attraction("hyd_001"), admission_paise=0)],
        cost_inputs=TripCostInputs(
            transport_paise=100_000,
            transport_provenance="confirmed",
            meals_paise=100_000,
            meals_provenance="confirmed",
            other_paise=0,
            other_provenance="confirmed",
        ),
    )
    hotel_item = next(item for item in breakdown.items if item.category == "hotel")
    assert hotel_item.amount_paise == 300_000
    assert breakdown.known_subtotal_paise == 500_000


def test_over_budget_detected_even_with_unknown_categories():
    trip = TravelRequest.model_validate({
        **BASE_TRIP,
        "budget": 5000.0,  # 500_000 paise
        "cost_inputs": {
            "hotel_paise": 600_000,
            "hotel_provenance": "confirmed",
        },
    })
    breakdown = calculate_budget_breakdown(
        trip=trip,
        attractions=[_attraction("hyd_001")],
    )
    assert breakdown.known_subtotal_paise == 600_000
    assert breakdown.budget_fit == "over_budget"
    assert breakdown.remaining_after_known_paise == -100_000
    assert breakdown.budget_remaining_paise is None
    assert "admission" in breakdown.unknown_categories


def test_hotel_origin_and_cost_inputs_validation():
    with pytest.raises(ValidationError, match="both be provided or both omitted"):
        HotelOrigin(name="Incomplete Hotel", latitude=17.4)

    with pytest.raises(ValidationError, match="check-out date must follow check-in date"):
        HotelOrigin(
            name="Bad Dates",
            check_in_date=date(2027, 2, 11),
            check_out_date=date(2027, 2, 11),
        )

    with pytest.raises(ValidationError, match="check-in date must fall within the trip dates"):
        TravelRequest.model_validate({
            **BASE_TRIP,
            "hotel": {
                "name": "Early Hotel",
                "check_in_date": "2027-02-09",
                "check_out_date": "2027-02-11",
            },
        })

    # Legacy Point input coerces cleanly into HotelOrigin
    req = TravelRequest.model_validate({**BASE_TRIP, "hotel": Point(latitude=17.41, longitude=78.44)})
    assert isinstance(req.hotel, HotelOrigin)
    assert req.hotel.has_coordinates is True
    assert req.hotel.point == Point(latitude=17.41, longitude=78.44)

    # Extra fields rejected on TripCostInputs and ItineraryProposal
    with pytest.raises(ValidationError):
        TripCostInputs(transport_paise=1000, unknown_field=123)


def test_itinerary_proposal_additive_fields_under_extra_forbid():
    trip = TravelRequest.model_validate(BASE_TRIP)
    breakdown = calculate_budget_breakdown(trip=trip, attractions=[_attraction("hyd_001")])
    from uuid import uuid4

    proposal = ItineraryProposal(
        workflow_id=uuid4(),
        itinerary_version=1,
        request=trip,
        visits=[
            PlannedVisit(
                day=1,
                date=date(2027, 2, 10),
                place_id="hyd_001",
                name="Charminar",
                latitude=17.3616,
                longitude=78.4747,
                category="Historical",
                opening_hours_status="not_verified",
                source="mock_fixture",
            )
        ],
        budget_breakdown=breakdown,
        budget_confidence=breakdown.budget_confidence,
        hotel_origin=HotelOrigin(name="Unlocated Inn"),
        solver_optimality="optimal",
        schedule_status="conditional",
    )
    assert proposal.budget_confidence == "unknown"
    assert proposal.hotel_origin is not None and not proposal.hotel_origin.has_coordinates
    assert proposal.solver_optimality == "optimal"
    assert proposal.schedule_status == "conditional"
