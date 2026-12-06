"""Deterministic trip budget breakdown and uncertainty classification."""

from collections.abc import Sequence
from decimal import Decimal

from app.schemas.attraction import Attraction
from app.schemas.itinerary import BudgetBreakdown, BudgetFit, BudgetLineItem
from app.schemas.optimization import Selection
from app.schemas.route import Point
from app.schemas.travel import (
    BudgetCategory,
    BudgetConfidence,
    CostProvenance,
    HotelOrigin,
    TravelRequest,
    TripCostInputs,
)


def _normalize_input_provenance(
    amount_paise: int | None, provenance: CostProvenance
) -> CostProvenance:
    if amount_paise is None:
        return "unknown"
    if provenance == "unknown":
        return "estimated"
    return provenance


def _admission_provenance(
    selection: Selection | None, attraction: Attraction, amount_paise: int | None
) -> CostProvenance:
    if amount_paise is None:
        return "unknown"
    prov_map = getattr(attraction, "field_provenance", None) or {}
    entry = prov_map.get("admission_price")
    status = getattr(entry, "status", None) if entry is not None else None
    attr_price = getattr(attraction, "admission_price_paise", None)
    if selection is not None and selection.admission_paise is not None:
        if attr_price is None or selection.admission_paise != attr_price:
            return "confirmed"
    if status in ("verified_provider", "user_provided"):
        return "confirmed"
    if status in ("estimated", "mock_fixture"):
        return "estimated"
    if selection is not None and selection.admission_paise is not None:
        return "confirmed"
    return "estimated"


def calculate_budget_breakdown(
    *,
    trip: TravelRequest,
    selections: Sequence[Selection] | None = None,
    attractions: Sequence[Attraction] | None = None,
    cost_inputs: TripCostInputs | None = None,
    hotel: HotelOrigin | Point | None = None,
    other_trip_cost_paise: int | None = None,
) -> BudgetBreakdown:
    """Compute an honest, category-aware INR budget breakdown."""
    total_budget_paise = int(Decimal(str(trip.budget)) * 100)
    effective_inputs = cost_inputs or trip.cost_inputs or TripCostInputs()
    effective_hotel = hotel if hotel is not None else trip.hotel
    if isinstance(effective_hotel, Point):
        effective_hotel = HotelOrigin(
            latitude=effective_hotel.latitude,
            longitude=effective_hotel.longitude,
            provenance="user_provided",
        )

    items: list[BudgetLineItem] = []

    # 1. Attraction admission
    confirmed_admission = 0
    estimated_admission = 0
    unknown_admission_count = 0
    has_stops = False

    if selections is not None:
        has_stops = len(selections) > 0
        for sel in selections:
            price = (
                sel.admission_paise
                if sel.admission_paise is not None
                else getattr(sel.attraction, "admission_price_paise", None)
            )
            prov = _admission_provenance(sel, sel.attraction, price)
            if price is None or prov == "unknown":
                unknown_admission_count += 1
            elif prov in ("confirmed", "quoted"):
                confirmed_admission += price * trip.travellers
            else:
                estimated_admission += price * trip.travellers
    elif attractions is not None:
        has_stops = len(attractions) > 0
        for attr in attractions:
            price = getattr(attr, "admission_price_paise", None)
            prov = _admission_provenance(None, attr, price)
            if price is None or prov == "unknown":
                unknown_admission_count += 1
            elif prov in ("confirmed", "quoted"):
                confirmed_admission += price * trip.travellers
            else:
                estimated_admission += price * trip.travellers
    else:
        unknown_admission_count = 1

    if has_stops and unknown_admission_count == 0 and estimated_admission == 0:
        items.append(
            BudgetLineItem(
                category="admission",
                amount_paise=confirmed_admission,
                provenance="confirmed",
                note="Confirmed admission for all scheduled attractions",
            )
        )
    else:
        if confirmed_admission > 0:
            items.append(
                BudgetLineItem(
                    category="admission",
                    amount_paise=confirmed_admission,
                    provenance="confirmed",
                    note="Confirmed admission subtotal",
                )
            )
        if estimated_admission > 0:
            items.append(
                BudgetLineItem(
                    category="admission",
                    amount_paise=estimated_admission,
                    provenance="estimated",
                    note="Estimated admission subtotal",
                )
            )
        if unknown_admission_count > 0:
            items.append(
                BudgetLineItem(
                    category="admission",
                    amount_paise=None,
                    provenance="unknown",
                    note=f"Admission price unknown for {unknown_admission_count} attraction(s)",
                )
            )

    # 2. Transportation (intercity + ground transfer)
    timeline = getattr(trip, "transport_timeline", None)
    if effective_inputs.transport_paise is not None:
        transport_prov = _normalize_input_provenance(
            effective_inputs.transport_paise, effective_inputs.transport_provenance
        )
        items.append(
            BudgetLineItem(
                category="transport",
                amount_paise=effective_inputs.transport_paise,
                provenance=transport_prov,
                note="Supplied transportation total",
            )
        )
    elif timeline is not None:
        out_fare = (
            timeline.outbound.fare_paise
            if timeline.outbound.fare_paise is not None
            and timeline.outbound.currency == "INR"
            else None
        )
        ret_fare = (
            timeline.return_leg.fare_paise
            if timeline.return_leg is not None
            and timeline.return_leg.fare_paise is not None
            and timeline.return_leg.currency == "INR"
            else 0
        )
        if out_fare is not None:
            intercity_prov: CostProvenance = (
                "quoted"
                if timeline.outbound.price_verification == "provider_reported"
                else "estimated"
            )
            items.append(
                BudgetLineItem(
                    category="transport",
                    amount_paise=out_fare + ret_fare,
                    provenance=intercity_prov,
                    note=f"Selected {timeline.outbound.mode} fare",
                )
            )
        else:
            items.append(
                BudgetLineItem(
                    category="transport",
                    amount_paise=None,
                    provenance="unknown",
                    note=f"Selected {timeline.outbound.mode} fare unavailable",
                )
            )
        if timeline.transfer_cost_paise is not None:
            t_cost_prov = _normalize_input_provenance(
                timeline.transfer_cost_paise, timeline.transfer_cost_provenance
            )
            items.append(
                BudgetLineItem(
                    category="transport",
                    amount_paise=timeline.transfer_cost_paise,
                    provenance=t_cost_prov,
                    note="Terminal ground transfer cost",
                )
            )
        else:
            items.append(
                BudgetLineItem(
                    category="transport",
                    amount_paise=None,
                    provenance="unknown",
                    note="Terminal ground transfer fare unknown (not fabricated)",
                )
            )
    else:
        items.append(
            BudgetLineItem(
                category="transport",
                amount_paise=None,
                provenance="unknown",
                note="Transportation cost not supplied",
            )
        )

    # 3. Hotel
    if effective_inputs.hotel_paise is not None:
        hotel_prov = _normalize_input_provenance(
            effective_inputs.hotel_paise, effective_inputs.hotel_provenance
        )
        items.append(
            BudgetLineItem(
                category="hotel",
                amount_paise=effective_inputs.hotel_paise,
                provenance=hotel_prov,
            )
        )
    elif (
        isinstance(effective_hotel, HotelOrigin)
        and effective_hotel.estimated_nightly_cost_paise is not None
    ):
        if effective_hotel.check_in_date and effective_hotel.check_out_date:
            nights = (effective_hotel.check_out_date - effective_hotel.check_in_date).days
        elif effective_hotel.check_in_date is not None:
            nights = (trip.return_date - effective_hotel.check_in_date).days
        elif effective_hotel.check_out_date is not None:
            nights = (effective_hotel.check_out_date - trip.departure_date).days
        else:
            nights = (trip.return_date - trip.departure_date).days
        if nights > 0:
            derived_hotel_paise = effective_hotel.estimated_nightly_cost_paise * nights
            hotel_prov = _normalize_input_provenance(
                derived_hotel_paise, effective_hotel.cost_provenance
            )
            items.append(
                BudgetLineItem(
                    category="hotel",
                    amount_paise=derived_hotel_paise,
                    provenance=hotel_prov,
                    note=f"Derived from {nights} night(s) at {effective_hotel.estimated_nightly_cost_paise} paise/night",
                )
            )
        else:
            items.append(
                BudgetLineItem(
                    category="hotel",
                    amount_paise=None,
                    provenance="unknown",
                    note="Hotel nightly cost supplied without positive stay duration",
                )
            )
    else:
        items.append(
            BudgetLineItem(
                category="hotel",
                amount_paise=None,
                provenance="unknown",
                note="Hotel cost not supplied",
            )
        )

    # 4. Meals
    meals_prov = _normalize_input_provenance(
        effective_inputs.meals_paise, effective_inputs.meals_provenance
    )
    items.append(
        BudgetLineItem(
            category="meals",
            amount_paise=effective_inputs.meals_paise,
            provenance=meals_prov,
            note=None if effective_inputs.meals_paise is not None else "Meal cost not supplied",
        )
    )

    # 5. Other
    if effective_inputs.other_paise is not None:
        other_prov = _normalize_input_provenance(
            effective_inputs.other_paise, effective_inputs.other_provenance
        )
        items.append(
            BudgetLineItem(
                category="other",
                amount_paise=effective_inputs.other_paise,
                provenance=other_prov,
            )
        )
    elif other_trip_cost_paise is not None:
        items.append(
            BudgetLineItem(
                category="other",
                amount_paise=other_trip_cost_paise,
                provenance="confirmed",
                note="Trip-level fixed cost",
            )
        )
    else:
        items.append(
            BudgetLineItem(
                category="other",
                amount_paise=None,
                provenance="unknown",
                note="Other trip costs not supplied",
            )
        )

    known_subtotal_paise = sum(
        item.amount_paise
        for item in items
        if item.amount_paise is not None and item.provenance in ("confirmed", "quoted")
    )
    estimated_subtotal_paise = sum(
        item.amount_paise
        for item in items
        if item.amount_paise is not None and item.provenance == "estimated"
    )
    total_accounted_paise = known_subtotal_paise + estimated_subtotal_paise

    unknown_categories: list[BudgetCategory] = []
    for item in items:
        if (item.amount_paise is None or item.provenance == "unknown") and item.category not in unknown_categories:
            unknown_categories.append(item.category)

    if not unknown_categories and estimated_subtotal_paise == 0:
        budget_confidence: BudgetConfidence = "verified"
    elif total_accounted_paise > 0:
        budget_confidence = "conditional"
    else:
        budget_confidence = "unknown"

    if known_subtotal_paise > total_budget_paise or (
        not unknown_categories and total_accounted_paise > total_budget_paise
    ):
        budget_fit: BudgetFit = "over_budget"
    elif unknown_categories:
        budget_fit = "unknown"
    else:
        budget_fit = "within_budget"

    budget_remaining_paise = (
        None if unknown_categories else total_budget_paise - total_accounted_paise
    )
    remaining_after_known_paise = total_budget_paise - known_subtotal_paise

    warnings: list[str] = []
    if unknown_categories:
        warnings.append(
            f"Budget feasibility is {budget_confidence}; unknown cost categories: "
            + ", ".join(unknown_categories)
            + "."
        )
    elif estimated_subtotal_paise > 0:
        warnings.append("Budget includes estimated cost categories and is conditional.")
    if budget_fit == "over_budget":
        warnings.append("Accounted trip costs exceed the stated INR budget.")
        ranked_items = sorted(
            [i for i in items if i.amount_paise is not None and i.amount_paise > 0],
            key=lambda i: i.amount_paise or 0,
            reverse=True,
        )
        if ranked_items:
            top = ranked_items[0]
            warnings.append(
                f"Largest cost contributor: {top.category} (₹{(top.amount_paise or 0) / 100:,.0f})."
            )

    return BudgetBreakdown(
        total_budget_paise=total_budget_paise,
        currency="INR",
        items=items,
        known_subtotal_paise=known_subtotal_paise,
        estimated_subtotal_paise=estimated_subtotal_paise,
        total_accounted_paise=total_accounted_paise,
        unknown_categories=unknown_categories,
        budget_remaining_paise=budget_remaining_paise,
        remaining_after_known_paise=remaining_after_known_paise,
        budget_confidence=budget_confidence,
        budget_fit=budget_fit,
        warnings=warnings,
    )


def budget_estimated_total_cost(breakdown: BudgetBreakdown) -> Decimal | None:
    """Return total accounted cost in INR when all categories are known, else None."""
    if breakdown.unknown_categories:
        return None
    return Decimal(breakdown.total_accounted_paise) / Decimal(100)


__all__ = [
    "BudgetBreakdown",
    "BudgetCategory",
    "BudgetConfidence",
    "BudgetFit",
    "BudgetLineItem",
    "CostProvenance",
    "TripCostInputs",
    "budget_estimated_total_cost",
    "calculate_budget_breakdown",
]
