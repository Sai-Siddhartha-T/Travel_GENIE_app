"""Deterministic itinerary planning, validation and content hashing.

LLM output is never trusted for scheduling, budget or constraint checks. All
hard constraints are enforced here in application code.
"""

import hashlib
import json
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from app.core.config import settings
from app.schemas.attraction import Attraction
from app.schemas.itinerary import ItineraryProposal, PlannedVisit
from app.schemas.modification import ItineraryModification, ItineraryModificationBatch
from app.schemas.route import Route
from app.schemas.optimization import AvailableDay, OptimizationRequest, OptimizationResult, Selection
from app.services.optimization import optimize_itinerary
from app.schemas.travel import HotelOrigin, TravelRequest
from app.services.budget import budget_estimated_total_cost, calculate_budget_breakdown
from app.services.temporal_constraints import (
    apply_transport_timeline_to_days,
    validate_hotel_transport_consistency,
)
from app.services.validation import ensure_india_only

ALLOWED_ATTRACTION_SOURCES = {
    "mock_fixture",
    "google_places",
    "serpapi_google_maps",
    "curated_city_catalog",
}


class ModificationInfeasibleError(ValueError):
    """Raised when CP-SAT cannot schedule an itinerary or modification."""

    def __init__(
        self,
        message: str,
        *,
        status: str = "infeasible",
        warnings: list[str] | None = None,
        alternatives: list[str] | None = None,
        missing_route_pairs: list[dict] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.warnings = list(warnings or [])
        self.alternatives = list(alternatives or [])
        self.missing_route_pairs = list(missing_route_pairs or [])

MOCK_ASSUMPTIONS = [
    "All attraction data is unverified mock fixture data (source: mock_fixture).",
    "Opening hours are not verified and must be confirmed before travel.",
    "Visit costs are unknown, so budget fit cannot be confirmed.",
]


def content_hash(proposal: dict) -> str:
    """Return the canonical sha256 hash of a JSON-serializable proposal."""
    encoded = json.dumps(
        proposal, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _duration_is_estimated(attraction: Attraction) -> bool:
    if attraction.visit_duration_minutes is None:
        return False
    prov = (attraction.field_provenance or {}).get("visit_duration")
    status = getattr(prov, "status", None) if prov is not None else None
    return status not in ("verified_provider", "user_provided")


def _run_authoritative_optimization(
    workflow_id: UUID,
    version: int,
    opt_request: OptimizationRequest,
    *,
    error_prefix: str = "Requested itinerary cannot be scheduled",
) -> ItineraryProposal:
    """Execute CP-SAT, enforce feasibility, build proposal, and validate."""
    result = optimize_itinerary(opt_request)
    if not result.days or result.status in ("incomplete", "infeasible"):
        detail = " ".join([*result.warnings, *result.alternatives]).strip()
        if not detail:
            detail = (
                "Try removing a stop, shortening visit durations, increasing the "
                "daily travel limit, or allowing another day."
            )
        raise ModificationInfeasibleError(
            f"{error_prefix} ({result.status}). {detail}",
            status=result.status,
            warnings=result.warnings,
            alternatives=result.alternatives,
            missing_route_pairs=result.missing_route_pairs,
        )
    proposal = optimized_proposal(workflow_id, version, opt_request, result)
    validate_proposal(proposal)
    return proposal


def plan_itinerary(
    workflow_id: UUID,
    request: TravelRequest,
    attractions: list[Attraction],
    version: int,
    selected_place_ids: list[str] | None = None,
    routes: list[Route | dict] | None = None,
) -> dict:
    """Build a deterministic, CP-SAT-optimized itinerary proposal."""
    if version < 1:
        raise ValueError("Itinerary version must be at least 1")

    by_id = {attraction.place_id: attraction for attraction in attractions}
    if selected_place_ids is not None:
        missing = [place_id for place_id in selected_place_ids if place_id not in by_id]
        if missing:
            raise ValueError(f"Unknown attraction place IDs: {', '.join(missing)}")
        ordered = [by_id[place_id] for place_id in selected_place_ids]
    else:
        ordered = list(attractions)
    if not ordered:
        raise ValueError("At least one attraction is required to plan an itinerary")

    opt_request = build_optimization_request(request, ordered, routes or [])
    if selected_place_ids is not None:
        opt_request = opt_request.model_copy(update={"preserve_selection_order": True})
    proposal = _run_authoritative_optimization(
        workflow_id,
        version,
        opt_request,
        error_prefix="Itinerary cannot be scheduled",
    )
    return proposal.model_dump(mode="json")


def build_proposal(
    workflow_id: UUID,
    request: TravelRequest,
    attractions: list[Attraction],
    version: int,
    routes: list[Route | dict] | None = None,
) -> dict:
    """Build a complete proposal bound to a workflow ID via CP-SAT."""
    return plan_itinerary(workflow_id, request, attractions, version, routes=routes)


def validate_proposal(proposal: ItineraryProposal) -> None:
    """Enforce deterministic itinerary constraints on a proposal."""
    validate_trip_request(proposal.request)

    if proposal.itinerary_version < 1:
        raise ValueError("Itinerary version must be at least 1")
    if not proposal.visits:
        raise ValueError("An itinerary must contain at least one visit")

    days = (proposal.request.return_date - proposal.request.departure_date).days + 1
    seen: set[str] = set()
    has_mock_visit = False
    for visit in proposal.visits:
        if visit.source not in ALLOWED_ATTRACTION_SOURCES:
            raise ValueError(
                f"Visit {visit.place_id} contains non-fixture provenance: {visit.source}"
            )
        if visit.source == "mock_fixture":
            has_mock_visit = True
            if visit.opening_hours_status == "verified":
                raise ValueError(
                    f"Visit {visit.place_id} must retain unverified opening hours"
                )
        if visit.place_id in seen:
            raise ValueError(f"Duplicate attraction in itinerary: {visit.place_id}")
        seen.add(visit.place_id)
        if not 1 <= visit.day <= days:
            raise ValueError(f"Visit day {visit.day} is outside the trip window")
        expected_date = proposal.request.departure_date + timedelta(days=visit.day - 1)
        if visit.date != expected_date:
            raise ValueError(
                f"Visit date {visit.date} does not match day {visit.day} of the trip"
            )

    if has_mock_visit and not proposal.is_mock_data:
        raise ValueError("Itineraries with mock_fixture attractions must preserve mock provenance")
    if not has_mock_visit and proposal.is_mock_data:
        raise ValueError("Itineraries without mock_fixture attractions must not set is_mock_data=True")

    if proposal.budget_breakdown is not None:
        breakdown = proposal.budget_breakdown
        if proposal.budget_fit != breakdown.budget_fit:
            raise ValueError("Budget fit does not match budget breakdown")
        if proposal.budget_confidence != breakdown.budget_confidence:
            raise ValueError("Budget confidence does not match budget breakdown")
        expected_total = budget_estimated_total_cost(breakdown)
        if proposal.estimated_total_cost != expected_total:
            raise ValueError("Estimated total cost does not match budget breakdown")
    else:
        known_costs = [visit.estimated_cost for visit in proposal.visits]
        if any(cost is None for cost in known_costs):
            if proposal.estimated_total_cost is not None:
                raise ValueError("Estimated total cost must be unknown when any visit cost is unknown")
            if proposal.budget_fit != "unknown":
                raise ValueError("Budget fit must be unknown when costs are unknown")
        else:
            total = sum(known_costs, start=0)
            if proposal.estimated_total_cost is None or proposal.estimated_total_cost != total:
                raise ValueError("Estimated total cost does not match the sum of visit costs")
            expected_fit = "within_budget" if total <= proposal.request.budget else "over_budget"
            if proposal.budget_fit != expected_fit:
                raise ValueError("Budget fit does not match deterministic cost comparison")


def validate_trip_request(request: TravelRequest) -> None:
    """Validate a travel request against deterministic product constraints."""
    ensure_india_only(request)
    if request.currency != "INR":
        raise ValueError("Currency must be INR for domestic Indian travel")
    duration_days = (request.return_date - request.departure_date).days + 1
    if duration_days > settings.max_trip_duration_days:
        raise ValueError(
            f"Trip duration must not exceed {settings.max_trip_duration_days} days"
        )
    if request.travellers > settings.max_travellers:
        raise ValueError(f"Group size must not exceed {settings.max_travellers} travellers")


def _parse_modification_operations(
    feedback: str | dict | list[ItineraryModification] | ItineraryModification | ItineraryModificationBatch,
) -> list[ItineraryModification] | None:
    """Return structured modification operations, or None for legacy place-ID lists."""
    if isinstance(feedback, list):
        return [
            item if isinstance(item, ItineraryModification) else ItineraryModification.model_validate(item)
            for item in feedback
        ]
    if isinstance(feedback, ItineraryModification):
        return [feedback]
    if isinstance(feedback, ItineraryModificationBatch):
        return list(feedback.operations)
    if isinstance(feedback, dict):
        if "operations" in feedback:
            return list(ItineraryModificationBatch.model_validate(feedback).operations)
        return [ItineraryModification.model_validate(feedback)]
    if isinstance(feedback, str):
        stripped = feedback.strip()
        if stripped.startswith("{"):
            try:
                raw = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON modification payload: {exc}") from exc
            if not isinstance(raw, dict):
                raise ValueError("Modification JSON payload must be an object")
            if "operations" in raw:
                return list(ItineraryModificationBatch.model_validate(raw).operations)
            return [ItineraryModification.model_validate(raw)]
    return None


def _apply_structured_modifications(
    previous: OptimizationRequest,
    baseline: OptimizationRequest,
    current_visits: list[PlannedVisit],
    operations: list[ItineraryModification],
) -> OptimizationRequest:
    """Apply structured operations onto the authoritative OptimizationRequest."""
    catalog = {s.attraction.place_id: s for s in [*baseline.selected, *previous.selected]}
    current_ids = [v.place_id for v in current_visits]
    # Start from the current itinerary's scheduled attractions if previous has extras,
    # otherwise use previous.selected in order.
    prev_by_id = {s.attraction.place_id: s for s in previous.selected}
    selected_map: dict[str, Selection] = {}
    for pid in current_ids:
        if pid in prev_by_id:
            selected_map[pid] = prev_by_id[pid]
        elif pid in catalog:
            selected_map[pid] = catalog[pid]
    if not selected_map:
        selected_map = dict(prev_by_id)

    mandated = list(previous.mandated_place_ids)
    days = [d.model_copy() for d in previous.days]
    max_daily_travel = previous.max_daily_travel_minutes
    default_visit = previous.default_visit_minutes
    transition_buffer = previous.transition_buffer_minutes
    pref_start = previous.preferred_day_start
    pref_end = previous.preferred_day_end
    hotel = previous.hotel
    trip = previous.trip
    cost_inputs = previous.cost_inputs

    for op in operations:
        kind = op.operation
        if kind == "add":
            pid = op.place_id or ""
            if pid not in catalog:
                raise ValueError(f"Unknown attraction place ID: {pid}")
            if pid in selected_map:
                raise ValueError(f"Duplicate attraction in itinerary: {pid}")
            sel = catalog[pid].model_copy(
                update={
                    k: v
                    for k, v in {
                        "visit_minutes": op.visit_minutes,
                        "preferred_start": op.preferred_start,
                        "priority": op.priority,
                        "pinned_day": op.day,
                    }.items()
                    if v is not None
                }
            )
            selected_map[pid] = sel
            if op.pin and pid not in mandated:
                mandated.append(pid)

        elif kind == "remove":
            pid = op.place_id or ""
            if pid not in selected_map:
                raise ValueError(f"Attraction {pid} is not in the current itinerary")
            if pid in mandated and op.pin is not False:
                raise ValueError(f"Modification removes a protected pinned attraction: {pid}")
            del selected_map[pid]
            mandated = [m for m in mandated if m != pid]
            if not selected_map:
                raise ValueError("An itinerary must contain at least one visit")

        elif kind == "replace":
            old_pid = op.place_id or ""
            new_pid = op.replacement_place_id or ""
            if old_pid not in selected_map:
                raise ValueError(f"Attraction {old_pid} is not in the current itinerary")
            if new_pid not in catalog:
                raise ValueError(f"Unknown replacement attraction place ID: {new_pid}")
            if new_pid == old_pid or new_pid in selected_map:
                raise ValueError(f"Duplicate attraction in itinerary: {new_pid}")
            if old_pid in mandated and op.pin is False:
                raise ValueError(f"Modification removes a protected pinned attraction: {old_pid}")
            old_sel = selected_map[old_pid]
            new_sel = catalog[new_pid].model_copy(
                update={
                    "visit_minutes": op.visit_minutes if op.visit_minutes is not None else catalog[new_pid].visit_minutes,
                    "preferred_start": op.preferred_start if op.preferred_start is not None else old_sel.preferred_start,
                    "priority": op.priority if op.priority is not None else old_sel.priority,
                    "pinned_day": op.day if op.day is not None else old_sel.pinned_day,
                }
            )
            # Preserve insertion order by rebuilding dict
            selected_map = {
                (new_pid if k == old_pid else k): (new_sel if k == old_pid else v)
                for k, v in selected_map.items()
            }
            if old_pid in mandated:
                mandated = [new_pid if m == old_pid else m for m in mandated]
            elif op.pin and new_pid not in mandated:
                mandated.append(new_pid)

        elif kind == "set_duration":
            pid = op.place_id or ""
            if pid not in selected_map:
                raise ValueError(f"Attraction {pid} is not in the current itinerary")
            selected_map[pid] = selected_map[pid].model_copy(
                update={"visit_minutes": op.visit_minutes}
            )

        elif kind == "move_day":
            pid = op.place_id or ""
            if pid not in selected_map:
                raise ValueError(f"Attraction {pid} is not in the current itinerary")
            selected_map[pid] = selected_map[pid].model_copy(update={"pinned_day": op.day})
            if op.pin is not False and pid not in mandated:
                mandated.append(pid)

        elif kind == "update_preferences":
            pid = op.place_id or ""
            if pid not in selected_map:
                raise ValueError(f"Attraction {pid} is not in the current itinerary")
            updates: dict = {}
            if op.clear_preferred_start:
                updates["preferred_start"] = None
            elif op.preferred_start is not None:
                updates["preferred_start"] = op.preferred_start
            if op.priority is not None:
                updates["priority"] = op.priority
            if op.day is not None:
                updates["pinned_day"] = op.day
            if updates:
                selected_map[pid] = selected_map[pid].model_copy(update=updates)
            if op.pin is True and pid not in mandated:
                mandated.append(pid)
            elif op.pin is False:
                mandated = [m for m in mandated if m != pid]
                if op.day is None:
                    selected_map[pid] = selected_map[pid].model_copy(update={"pinned_day": None})

        elif kind == "update_constraints":
            if op.max_daily_travel_minutes is not None:
                max_daily_travel = op.max_daily_travel_minutes
            if op.default_visit_minutes is not None:
                default_visit = op.default_visit_minutes
            if op.transition_buffer_minutes is not None:
                transition_buffer = op.transition_buffer_minutes
            if op.preferred_day_start is not None:
                pref_start = op.preferred_day_start
            if op.preferred_day_end is not None:
                pref_end = op.preferred_day_end
            if op.day_start is not None or op.day_end is not None:
                target_indices = (
                    [op.day - 1]
                    if op.day is not None
                    else list(range(len(days)))
                )
                for idx in target_indices:
                    if not (0 <= idx < len(days)):
                        raise ValueError(f"Day {idx + 1} is outside the trip window")
                    days[idx] = days[idx].model_copy(
                        update={
                            "start": op.day_start if op.day_start is not None else days[idx].start,
                            "end": op.day_end if op.day_end is not None else days[idx].end,
                        }
                    )

        elif kind == "set_hotel" and op.hotel is not None:
            if trip.transport_timeline is not None:
                validate_hotel_transport_consistency(op.hotel, trip.transport_timeline)
            hotel = op.hotel
            if cost_inputs is not None:
                cost_inputs = cost_inputs.model_copy(
                    update={"hotel_paise": None, "hotel_provenance": "unknown"}
                )
            trip = trip.model_copy(
                update={"hotel": op.hotel, "cost_inputs": cost_inputs}
            )

        elif kind == "set_transport" and op.transport_timeline is not None:
            validate_hotel_transport_consistency(
                hotel if isinstance(hotel, HotelOrigin) else None,
                op.transport_timeline,
            )
            if cost_inputs is not None:
                cost_inputs = cost_inputs.model_copy(
                    update={"transport_paise": None, "transport_provenance": "unknown"}
                )
            trip = trip.model_copy(
                update={
                    "transport_timeline": op.transport_timeline,
                    "cost_inputs": cost_inputs,
                }
            )
            num_days = (trip.return_date - trip.departure_date).days + 1
            base_days = [
                AvailableDay(
                    date=trip.departure_date + timedelta(days=i), start=540, end=1020
                )
                for i in range(num_days)
            ]
            days, _ = apply_transport_timeline_to_days(base_days, op.transport_timeline)

    return OptimizationRequest.model_validate(
        {
            **previous.model_dump(),
            "selected": [s.model_dump() for s in selected_map.values()],
            "mandated_place_ids": mandated,
            "days": [d.model_dump() for d in days],
            "max_daily_travel_minutes": max_daily_travel,
            "default_visit_minutes": default_visit,
            "transition_buffer_minutes": transition_buffer,
            "preferred_day_start": pref_start,
            "preferred_day_end": pref_end,
            "hotel": hotel.model_dump() if hotel is not None else None,
            "trip": trip.model_dump(),
            "cost_inputs": cost_inputs.model_dump() if cost_inputs is not None else None,
            "preserve_selection_order": False,
            "allow_exclusions": False,
        }
    )


def modify_proposal(
    proposal: dict,
    feedback: str | dict | list[ItineraryModification] | ItineraryModification | ItineraryModificationBatch,
    attractions: list[Attraction],
) -> dict:
    """Create a new itinerary version via CP-SAT from structured or place-ID feedback."""
    current = ItineraryProposal.model_validate(proposal)
    effective_request = current.request
    if effective_request.hotel is None and current.hotel_origin is not None:
        effective_request = effective_request.model_copy(
            update={"hotel": current.hotel_origin}
        )

    baseline = build_optimization_request(effective_request, attractions, current.routes)
    if current.optimization_request:
        previous = OptimizationRequest.model_validate(current.optimization_request)
        if current.routes:
            previous = previous.model_copy(update={"routes": baseline.routes})
    else:
        previous = baseline

    operations = _parse_modification_operations(feedback)
    if operations is not None:
        revised = _apply_structured_modifications(
            previous, baseline, current.visits, operations
        )
    else:
        if not isinstance(feedback, str):
            raise ValueError("Modification feedback must be a string or structured operation")
        place_ids = [part.strip() for part in feedback.split(",")]
        if not all(place_ids):
            raise ValueError("Modification feedback must list at least one attraction place ID")
        if len(set(place_ids)) != len(place_ids):
            raise ValueError("Modification feedback contains duplicate place IDs")

        allowed = {attraction.place_id for attraction in attractions}
        unknown = [place_id for place_id in place_ids if place_id not in allowed]
        if unknown:
            raise ValueError(f"Unknown attraction place IDs: {', '.join(unknown)}")

        current_ids = [visit.place_id for visit in current.visits]
        if place_ids == current_ids:
            raise ValueError("Modification must change the itinerary")

        options = {s.attraction.place_id: s for s in [*baseline.selected, *previous.selected]}
        if set(previous.mandated_place_ids) - set(place_ids):
            raise ValueError("Modification removes a mandatory attraction")
        revised = OptimizationRequest.model_validate({
            **previous.model_dump(),
            "selected": [options[pid] for pid in place_ids],
            "preserve_selection_order": True,
            "allow_exclusions": False,
        })

    new_proposal = _run_authoritative_optimization(
        current.workflow_id,
        current.itinerary_version + 1,
        revised,
        error_prefix="Requested order cannot be scheduled",
    )
    return new_proposal.model_dump(mode="json")


def build_optimization_request(request: TravelRequest, attractions: list[Attraction], routes: list[Route | dict]) -> OptimizationRequest:
    num_days = (request.return_date - request.departure_date).days + 1
    days = [
        AvailableDay(date=request.departure_date + timedelta(days=i), start=540, end=1020)
        for i in range(num_days)
    ]
    if request.transport_timeline is not None:
        days, _ = apply_transport_timeline_to_days(days, request.transport_timeline)
    selections = [
        Selection(
            attraction=a,
            confirmed_country="IN" if a.country in (None, "India", "IN") else None,
            admission_paise=a.admission_price_paise,
        )
        for a in attractions
    ]
    return OptimizationRequest(
        trip=request,
        selected=selections,
        days=days,
        hotel=request.hotel,
        routes=routes,
        travel_mode=request.travel_mode,
        max_daily_travel_minutes=180,
        default_visit_minutes=90,
        allow_exclusions=False,
        cost_inputs=request.cost_inputs,
    )


def optimized_proposal(workflow_id: UUID, version: int, opt_request: OptimizationRequest, opt_result: OptimizationResult) -> ItineraryProposal:
    request = opt_request.trip
    selections = opt_request.selected
    attractions = [s.attraction for s in selections]
    by_id = {a.place_id: a for a in attractions}
    visits: list[PlannedVisit] = []
    for opt_day in opt_result.days:
        for sv in opt_day.visits:
            attr = by_id[sv.place_id]
            visit_cost = (
                Decimal(attr.admission_price_paise * request.travellers) / Decimal(100)
                if attr.admission_price_paise is not None
                else None
            )
            visits.append(
                PlannedVisit(
                    day=opt_day.day_number,
                    date=opt_day.date,
                    place_id=attr.place_id,
                    name=attr.name,
                    latitude=attr.latitude,
                    longitude=attr.longitude,
                    category=attr.category,
                    opening_hours_status=attr.opening_hours_status,
                    source=attr.source,
                    estimated_cost=visit_cost,
                    arrival=sv.arrival,
                    departure=sv.departure,
                    visit_minutes=sv.visit_minutes,
                    duration_estimated=sv.duration_estimated,
                )
            )

    excluded_ids = set(opt_result.excluded_place_ids)
    retained_selections = [s for s in selections if s.attraction.place_id not in excluded_ids]
    breakdown = calculate_budget_breakdown(
        trip=request,
        selections=retained_selections,
        cost_inputs=request.cost_inputs,
        hotel=request.hotel,
    )
    estimated_total = budget_estimated_total_cost(breakdown)
    hotel_origin = request.hotel if isinstance(request.hotel, HotelOrigin) else None
    schedule_status = (
        "verified"
        if opt_result.days and all(d.status == "scheduled" for d in opt_result.days)
        else "conditional"
    )
    optimization_warnings: list[str] = []
    for item in [
        *opt_result.warnings,
        *(warning for day in opt_result.days for warning in day.warnings),
    ]:
        if item not in optimization_warnings:
            optimization_warnings.append(item)

    combined_assumptions: list[str] = []
    for item in [*optimization_warnings, *breakdown.warnings]:
        if item not in combined_assumptions:
            combined_assumptions.append(item)

    return ItineraryProposal(
        workflow_id=workflow_id,
        itinerary_version=version,
        request=request,
        visits=visits,
        estimated_total_cost=estimated_total,
        budget_fit=breakdown.budget_fit,
        assumptions=combined_assumptions,
        is_mock_data=any(v.source == "mock_fixture" for v in visits),
        solver_status=opt_result.status,
        objective_values=opt_result.objective_values,
        routes=[r.model_dump(mode="json") for r in opt_request.routes],
        optimization_request=opt_request.model_dump(mode="json"),
        optimization_warnings=optimization_warnings,
        budget_breakdown=breakdown,
        budget_confidence=breakdown.budget_confidence,
        hotel_origin=hotel_origin,
        solver_optimality=opt_result.solver_optimality,
        schedule_status=schedule_status,
    )
