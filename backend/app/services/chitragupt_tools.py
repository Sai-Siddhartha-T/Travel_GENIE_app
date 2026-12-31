"""GENIE — CHITRAGUPT Authoritative Tool Registry & Backend Execution Bridge.

Every tool reuses existing Travel-Genie services, enforces Pydantic input
validation, trip ownership authorization, audit logging, and strict 3-stage
Human-in-the-Loop (HITL) confirmation gates for financial or state-critical
operations (itinerary approval, booking authorization, payment initiation,
cancellation, and refund).
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
import hashlib
import hmac
import json
import logging
import secrets
import time
from typing import Any, Awaitable, Callable
from urllib.parse import urlencode
from uuid import UUID, uuid4

from sqlalchemy.orm.attributes import flag_modified
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.specialists import (
    AttractionSummary,
    BudgetAnalysisContext,
    CostSummary,
    DestinationResearchContext,
    ItineraryAnalysisContext,
    SpecialistKind,
    SpecialistRequest,
    run_bounded_specialist,
)
from app.core.config import settings
from app.db.catalog_db import (
    TWENTY_CITIES,
    get_booking_state_for_trip,
    query_food_cafes,
    query_hotels,
    query_travel_modes,
)
from app.db.city_landmarks import get_landmark_names_for_city
from app.db.models.booking import BookingAuthorization, BookingProposal, BookingRecord
from app.db.models.chitragupt import ChitraguptSession, ChitraguptToolAuditLog
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.trip import Trip
from app.db.models.workflow_run import WorkflowRun
from app.providers.razorpay import RazorpayClient, load_razorpay_config
from app.schemas.booking import (
    BookingAuthorizationRequest,
    BookingProposalCreateRequest,
)
from app.schemas.chitragupt import ChitraguptToolExecuteResponse, ChitraguptUIAction
from app.schemas.hospitality import HotelSearchCriteria, RestaurantSearchCriteria
from app.schemas.itinerary import ItineraryProposal
from app.schemas.route import Point, TravelMode
from app.schemas.transport import TransportMode, TransportSearchCriteria
from app.schemas.travel import TravelRequest
from app.schemas.workflow import DecisionRequest
from app.services.booking_foundation import (
    BookingError,
    authorize_booking_proposal,
    create_booking_proposal,
)
from app.services.budget import calculate_budget_breakdown
from app.services.chitragupt_brain import (
    ask_unified_brain,
    extract_trip_route_insights,
)
from app.services.chitragupt_memory import (
    get_past_bookings_context,
    recall_relevant_memories,
    record_behavior_event,
    upsert_user_memory,
)
from app.services.decisions import DecisionError, record_decision
from app.services.hotel_intelligence import discover_hotels, rank_hotels
from app.services.pending_modifications import (
    PendingModificationError,
    create_pending_modification,
)
from app.services.razorpay_payments import create_razorpay_order_for_proposal
from app.services.restaurant_intelligence import discover_restaurants, rank_restaurants
from app.services.transport_intelligence import search_intercity_transport
from app.tools.attraction_server import get_attraction_provider, get_routes_provider
from app.tools.planner_mcp_server import (
    CHECKPOINT_TO_STEP,
    build_auto_filled_day_places,
    compute_next_checkpoint,
    pick_best_food_cafes,
    pick_best_hotel,
    pick_best_transport,
    resolve_city_name,
)
from app.tools.transport_providers import get_flight_provider
from app.workflows.runtime import WorkflowRuntime

logger = logging.getLogger("travel_genie.chitragupt.tools")

_SENSITIVE_ARG_KEYS = frozenset(
    {"id_number", "card_number", "cvv", "pan", "password", "secret", "token", "api_key"}
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _sanitize_args(args: dict[str, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for k, v in args.items():
        if k.lower() in _SENSITIVE_ARG_KEYS:
            sanitized[k] = "[REDACTED]"
        elif isinstance(v, dict):
            sanitized[k] = _sanitize_args(v)
        else:
            sanitized[k] = v
    return sanitized


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _sign_confirmation_token(session_id: UUID, audit_id: UUID, tool_name: str, args_hash: str) -> str:
    secret = (
        settings.chitragupt_guest_session_secret.get_secret_value()
        if settings.chitragupt_guest_session_secret
        else (settings.razorpay_key_secret.get_secret_value() if settings.razorpay_key_secret else "chitragupt-local-hitl")
    )
    nonce = secrets.token_hex(8)
    payload = f"{session_id}:{audit_id}:{tool_name}:{args_hash}:{nonce}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"cgconf_{nonce}_{sig}"


# ---------------------------------------------------------------------------
# Strict Input Schemas for Every Chitragupt Tool
# ---------------------------------------------------------------------------

class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")


class CreateTripArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str = Field(min_length=2, max_length=120)
    destination: str = Field(min_length=2, max_length=120)
    departure_date: date
    return_date: date
    travellers: int = Field(default=1, ge=1, le=50)
    budget: float = Field(gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    interests: list[str] = Field(default_factory=lambda: ["Heritage", "Culture", "Food"])
    travel_mode: TravelMode = "DRIVE"


class TripIdArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    trip_id: UUID | None = None


class SearchDestinationsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str = Field(default="", max_length=120)


class SearchAttractionsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str = Field(min_length=2, max_length=120)
    interests: list[str] = Field(default_factory=list)


class SearchRestaurantsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str | None = Field(default=None, max_length=120)
    max_budget_per_day_inr: int | None = Field(default=None, ge=100)
    vegetarian_only: bool = False
    cuisine: str | None = Field(default=None, max_length=64)


class SearchTransportArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    departure_date: date | None = None
    passengers: int = Field(default=1, ge=1, le=50)
    max_price_inr: int | None = Field(default=None, ge=100)


class SearchCabsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    pickup_name: str = Field(min_length=2, max_length=160)
    drop_name: str = Field(min_length=2, max_length=160)
    category: str = Field(default="economy_sedan", max_length=40)


class CalculateRoutesArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin_lat: float = Field(ge=-90, le=90)
    origin_lng: float = Field(ge=-180, le=180)
    dest_lat: float = Field(ge=-90, le=90)
    dest_lng: float = Field(ge=-180, le=180)
    travel_mode: TravelMode = "DRIVE"


class SearchHotelsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    city: str | None = Field(default=None, max_length=120)
    max_nightly_inr: int | None = Field(default=None, ge=100)


class ModifyItineraryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    instruction: str = Field(min_length=3, max_length=400)


class SpecialistAnalysisArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    specialist_kind: SpecialistKind
    focus_note: str = Field(default="", max_length=240)


class PrepareBookingProposalArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    candidate_ref: str = Field(min_length=2, max_length=255)
    provider_name: str = Field(default="Travel-Genie Partner", max_length=120)
    booking_type: str = Field(default="hotel", max_length=40)
    total_amount_inr: int = Field(ge=1)
    summary: str = Field(default="Selected travel booking", max_length=300)


class ApproveItineraryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    feedback: str = Field(default="Approved via Chitragupt", max_length=400)


class AuthorizeBookingArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    proposal_id: UUID
    summary: str = Field(default="", max_length=300)


class InitiatePaymentArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    proposal_id: UUID
    amount_inr: int = Field(ge=1)


class SaveMemoryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    memory_type: str = Field(default="preference", max_length=40)
    memory_key: str = Field(min_length=2, max_length=120)
    content: str = Field(min_length=2, max_length=800)


class RecallMemoryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str = Field(default="", max_length=240)
    limit: int = Field(default=6, ge=1, le=20)


class CompareTransportArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    max_price_inr: int | None = Field(default=None, ge=100)


class NavigateArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    page: str = Field(min_length=1, max_length=64)
    day: int | None = Field(default=None, ge=1, le=30)


class UpdatePlanDraftArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120, description="Origin city name (e.g. Shimla)")
    destination: str | None = Field(default=None, max_length=120, description="Destination city name (e.g. Amritsar)")
    departure_date: date | None = Field(default=None, description="Departure date YYYY-MM-DD. NEVER guess or invent!")
    return_date: date | None = Field(default=None, description="Return date YYYY-MM-DD. NEVER guess or invent!")
    travellers: int | None = Field(default=None, ge=1, le=50)
    total_budget_inr: int | None = Field(default=None, ge=1000)
    travel_budget_inr: int | None = Field(default=None, ge=0)
    hotel_budget_inr: int | None = Field(default=None, ge=0)
    food_budget_inr: int | None = Field(default=None, ge=0)
    misc_budget_inr: int | None = Field(default=None, ge=0)
    intercity_mode: str | None = Field(default=None, description="FLIGHT, RAIL, BUS, or DRIVE")
    interests: list[str] | None = Field(default=None)
    day_places: list[str] | None = Field(default=None, description="Optional list of attraction names to distribute across days")
    constraints: list[str] | None = Field(
        default=None,
        description="Optional constraints e.g. middle_class_family, family_friendly, pure_veg, no_overnight_bus, relaxed_pace, breakfast_included, ac_train",
    )
    transport_strategy: str | None = Field(default=None, description="cost_efficient, fastest, or balanced")
    hotel_strategy: str | None = Field(default=None, description="best_rated, budget_friendly, or balanced")
    active_checkpoint: str | None = Field(default=None, description="cities, dates, travellers, travel_budget, hotel_budget, food_budget, misc_budget, places, or review")
    step: int | None = Field(default=None, ge=0, le=5, description="Optional target wizard step 0=Cities, 1=Dates, 2=Travellers, 3=Budget&Mode, 4=Places, 5=Review")


class SelectDiscoverCitiesArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str = Field(min_length=2, max_length=120, description="Origin city (e.g. Pune)")
    destination: str = Field(min_length=2, max_length=120, description="Destination city (e.g. Hyderabad)")
    auto_launch: bool = Field(default=True, description="Automatically click Launch Trip OS to enter Plan & Launch at Dates checkpoint")


class AutoFillPlacesArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str | None = Field(default=None, max_length=120)
    advance_to_review: bool = Field(default=True)


class JumpToCheckpointArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    checkpoint: str = Field(description="cities, dates, travellers, travel_budget, hotel_budget, food_budget, misc_budget, places, or review")


class PrepareOlaRideArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    drop_name: str = Field(min_length=2, max_length=200, description="Destination drop address/landmark for Ola ride")
    pickup_name: str | None = Field(default=None, max_length=200, description="Pickup address; defaults to user's hotel or city center")
    category: str = Field(default="economy_sedan", max_length=40, description="auto, micro, compact, economy_sedan, luxury_sedan, economy_suv, bike")
    when: str = Field(default="now", max_length=16, description="now or later")


class WorldKnowledgeArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str = Field(min_length=2, max_length=300, description="Any outside-world, travel, weather, visa, history, news, or general question")


class RouteInsightsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    day: int | None = Field(default=None, ge=1, le=30)


class FocusItineraryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    day: int | None = Field(default=None, ge=1, le=30)
    place_name: str | None = Field(default=None, max_length=160)


class LaunchPlanArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    departure_date: date | None = Field(default=None, description="Required YYYY-MM-DD. NEVER invent if user did not specify!")
    return_date: date | None = Field(default=None, description="Required YYYY-MM-DD. NEVER invent if user did not specify!")
    travellers: int | None = Field(default=None, ge=1, le=50)
    total_budget_inr: int | None = Field(default=None, ge=1000)
    travel_budget_inr: int | None = Field(default=None, ge=0)
    hotel_budget_inr: int | None = Field(default=None, ge=0)
    food_budget_inr: int | None = Field(default=None, ge=0)
    misc_budget_inr: int | None = Field(default=None, ge=0)
    intercity_mode: str | None = Field(default=None, description="FLIGHT, RAIL, BUS, or DRIVE")
    interests: list[str] | None = Field(default=None)
    day_places: list[str] | None = Field(default=None)
    constraints: list[str] | None = Field(default=None)


class ToolSpec:
    def __init__(
        self,
        *,
        name: str,
        description: str,
        args_model: type[BaseModel],
        requires_trip: bool,
        requires_confirmation: bool,
        blocking: bool,
        handler: Callable[..., Awaitable[tuple[dict[str, Any], ChitraguptUIAction, str]]],
        confirmation_builder: Callable[[dict[str, Any], Trip | None], tuple[str, dict[str, Any]]] | None = None,
    ) -> None:
        self.name = name
        self.description = description
        self.args_model = args_model
        self.requires_trip = requires_trip
        self.requires_confirmation = requires_confirmation
        self.blocking = blocking
        self.handler = handler
        self.confirmation_builder = confirmation_builder

    def gemini_declaration(self) -> dict[str, Any]:
        schema = self.args_model.model_json_schema()
        # Clean Pydantic metadata unsupported by Gemini function schema
        cleaned_props: dict[str, Any] = {}
        for k, v in (schema.get("properties") or {}).items():
            if not isinstance(v, dict):
                continue
            prop: dict[str, Any] = {}
            if "type" in v:
                prop["type"] = v["type"]
            elif "anyOf" in v:
                non_null = [t for t in v["anyOf"] if isinstance(t, dict) and t.get("type") != "null"]
                prop["type"] = non_null[0].get("type", "string") if non_null else "string"
            else:
                prop["type"] = "string"
            if prop["type"] == "array":
                prop["items"] = {"type": "string"}
            if "description" in v:
                prop["description"] = v["description"]
            cleaned_props[k] = prop
        params: dict[str, Any] = {"type": "object", "properties": cleaned_props}
        if schema.get("required"):
            params["required"] = list(schema["required"])
        return {
            "type": "function",
            "name": self.name,
            "description": self.description,
            "parameters": params,
        }


# ---------------------------------------------------------------------------
# Tool Helper Builders
# ---------------------------------------------------------------------------

async def _load_trip_and_run(
    session: AsyncSession, trip_id: UUID | None
) -> tuple[Trip, WorkflowRun]:
    if trip_id is None:
        raise ValueError("No active trip is selected yet. Ask the user to create or open a trip first.")
    trip = await session.get(Trip, trip_id)
    if trip is None:
        raise ValueError("Trip not found.")
    run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))
    if run is None:
        raise ValueError("Workflow run not found for this trip.")
    return trip, run


def _trip_to_travel_request(trip: Trip) -> TravelRequest:
    return TravelRequest(
        origin=trip.origin,
        destination=trip.destination,
        departure_date=trip.departure_date,
        return_date=trip.return_date,
        travellers=trip.travellers,
        interests=list(trip.interests or []),
        budget=float(trip.budget),
        currency=trip.currency,
        travel_mode=trip.travel_mode,  # type: ignore[arg-type]
    )


# ---------------------------------------------------------------------------
# Tool Handlers (All Reuse Existing Authoritative Backend Services)
# ---------------------------------------------------------------------------

async def _h_create_trip(
    args: CreateTripArgs, session: AsyncSession, trip: Trip | None, runtime: WorkflowRuntime | None, _sess: ChitraguptSession
):
    if runtime is None:
        raise RuntimeError("Workflow runtime unavailable.")
    if args.return_date <= args.departure_date:
        raise ValueError("Return date must be after departure date.")
    req = TravelRequest(
        origin=args.origin,
        destination=args.destination,
        departure_date=args.departure_date,
        return_date=args.return_date,
        travellers=args.travellers,
        budget=args.budget,
        currency=args.currency,
        interests=args.interests,
        travel_mode=args.travel_mode,
    )
    workflow_id = await runtime.start_workflow(req)
    run = await session.get(WorkflowRun, workflow_id)
    if run is None:
        raise RuntimeError("Workflow started but record could not be loaded.")
    created_trip = await session.get(Trip, run.trip_id)
    if created_trip is None:
        raise RuntimeError("Trip record missing after workflow start.")
    # Issue a trip access token so the frontend binds cleanly to the new trip
    access_token = secrets.token_urlsafe(32)
    created_trip.access_token_hash = _hash_token(access_token)
    _sess.trip_id = created_trip.id
    await session.flush()

    return (
        {
            "trip_id": str(created_trip.id),
            "workflow_id": str(workflow_id),
            "origin": created_trip.origin,
            "destination": created_trip.destination,
            "departure_date": created_trip.departure_date.isoformat(),
            "return_date": created_trip.return_date.isoformat(),
            "travellers": created_trip.travellers,
            "budget": float(created_trip.budget),
            "status": run.status,
        },
        ChitraguptUIAction(
            type="bind_trip",
            path=f"/trips/{created_trip.id}/itinerary",
            trip_id=str(created_trip.id),
            trip_access_token=access_token,
            query_keys=["trip", "trip-itinerary"],
        ),
        f"Created trip {created_trip.origin} → {created_trip.destination} ({run.status})",
    )


async def _h_get_trip_status(
    _args: TripIdArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, run = await _load_trip_and_run(session, trip.id if trip else None)
    return (
        {
            "trip_id": str(active_trip.id),
            "origin": active_trip.origin,
            "destination": active_trip.destination,
            "departure_date": active_trip.departure_date.isoformat(),
            "return_date": active_trip.return_date.isoformat(),
            "travellers": active_trip.travellers,
            "budget": float(active_trip.budget),
            "currency": active_trip.currency,
            "workflow_status": run.status,
            "approval_status": run.approval_status,
            "itinerary_version": run.itinerary_version,
        },
        ChitraguptUIAction(type="none"),
        f"{active_trip.origin} → {active_trip.destination}: {run.status}",
    )


async def _h_search_destinations(
    args: SearchDestinationsArgs, _session: AsyncSession, _trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    q = args.query.strip().lower()
    matches = [
        c for c in TWENTY_CITIES if not q or q in c["name"].lower() or q in c["state"].lower()
    ]
    return (
        {"count": len(matches), "destinations": matches[:20]},
        ChitraguptUIAction(type="none"),
        f"Found {len(matches)} destinations",
    )


async def _h_search_attractions(
    args: SearchAttractionsArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    dest = args.destination or (trip.destination if trip else "Hyderabad")
    provider = get_attraction_provider()
    res = await provider.search(dest, args.interests, None, None, None)
    top = [
        {
            "place_id": a.place_id,
            "name": a.name,
            "category": a.category,
            "rating": a.rating,
            "opening_hours_status": a.opening_hours_status,
            "source": a.source,
        }
        for a in res.attractions[:8]
    ]
    return (
        {"destination": dest, "attractions": top, "is_mock": res.is_mock},
        ChitraguptUIAction(type="none"),
        f"Found {len(top)} attractions in {dest}",
    )


async def _h_search_restaurants(
    args: SearchRestaurantsArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    dest = args.destination or (trip.destination if trip else "Hyderabad")
    items = query_food_cafes(city=dest)
    pax = trip.travellers if trip else 1
    filtered = []
    for f in items:
        est_daily = max(200, round((f["avg_cost_for_two_inr"] / 2) * pax))
        if args.max_budget_per_day_inr and est_daily > args.max_budget_per_day_inr:
            continue
        if args.cuisine and args.cuisine.lower() not in f["category"].lower() and args.cuisine.lower() not in f["signature_dish"].lower():
            continue
        filtered.append({**f, "estimated_daily_inr": est_daily})
    # Also note live discovery capability when trip exists
    live_note = "curated_catalog"
    if trip and args.vegetarian_only:
        try:
            rcands = await discover_restaurants(
                RestaurantSearchCriteria(vegetarian_only=True, cuisine=args.cuisine),
                trip=_trip_to_travel_request(trip),
            )
            ranked = rank_restaurants(
                rcands,
                anchor_points=[],
                criteria=RestaurantSearchCriteria(vegetarian_only=True, cuisine=args.cuisine),
            )
            if ranked:
                live_note = "live_provider"
                filtered = [
                    {
                        "name": r.candidate.name,
                        "rating": r.candidate.rating,
                        "explanation": r.explanation,
                    }
                    for r in ranked[:6]
                ]
        except Exception:
            pass
    return (
        {"destination": dest, "source": live_note, "restaurants": filtered[:8]},
        ChitraguptUIAction(type="none"),
        f"Found {len(filtered[:8])} cafes/restaurants in {dest}",
    )


async def _h_search_flights(
    args: SearchTransportArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    origin = args.origin or (trip.origin if trip else "Pune")
    dest = args.destination or (trip.destination if trip else "Goa")
    dep = args.departure_date or (trip.departure_date if trip else date.today())
    pax = args.passengers or (trip.travellers if trip else 1)
    catalog = query_travel_modes(origin=origin, destination=dest, mode_type="FLIGHT", max_budget=args.max_price_inr)
    live_items: list[dict[str, Any]] = []
    try:
        provider = get_flight_provider()
        live = await provider.search_flights(origin, dest, dep, pax)
        live_items = [
            {
                "carrier": f.carrier,
                "flight_number": f.flight_number,
                "departure_time": f.departure_time,
                "arrival_time": f.arrival_time,
                "fare_inr": round(f.fare_paise / 100) if f.fare_paise else None,
                "source": f.source,
            }
            for f in live[:5]
        ]
    except Exception:
        pass
    return (
        {
            "origin": origin,
            "destination": dest,
            "departure_date": dep.isoformat(),
            "catalog_flights": catalog[:6],
            "live_flights": live_items,
        },
        ChitraguptUIAction(
            type="navigate",
            path=f"/trips/{trip.id}/mobility" if trip else None,
            query_keys=["india-flights-outbound"],
        ),
        f"Found {len(catalog) + len(live_items)} flight options ({origin} → {dest})",
    )


async def _h_search_trains(
    args: SearchTransportArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    origin = args.origin or (trip.origin if trip else "Pune")
    dest = args.destination or (trip.destination if trip else "Hyderabad")
    items = query_travel_modes(origin=origin, destination=dest, mode_type="RAIL", max_budget=args.max_price_inr)
    return (
        {"origin": origin, "destination": dest, "trains": items[:6]},
        ChitraguptUIAction(
            type="navigate",
            path=f"/trips/{trip.id}/mobility" if trip else None,
        ),
        f"Found {len(items[:6])} train options ({origin} → {dest})",
    )


async def _h_search_buses(
    args: SearchTransportArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    origin = args.origin or (trip.origin if trip else "Pune")
    dest = args.destination or (trip.destination if trip else "Goa")
    items = query_travel_modes(origin=origin, destination=dest, mode_type="BUS", max_budget=args.max_price_inr)
    return (
        {"origin": origin, "destination": dest, "buses": items[:6]},
        ChitraguptUIAction(
            type="navigate",
            path=f"/trips/{trip.id}/mobility" if trip else None,
        ),
        f"Found {len(items[:6])} bus options ({origin} → {dest})",
    )


async def _h_search_cabs(
    args: SearchCabsArgs, _session: AsyncSession, _trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    qs = urlencode(
        {
            "utm_source": "travel_genie",
            "pickup_name": args.pickup_name,
            "drop_name": args.drop_name,
            "category": args.category,
            "when": "later",
        }
    )
    url = f"https://book.olacabs.com/?{qs}"
    return (
        {
            "provider": "Ola Cabs",
            "pickup": args.pickup_name,
            "drop": args.drop_name,
            "category": args.category,
            "booking_url": url,
            "note": "External booking link — opens Ola Web checkout.",
        },
        ChitraguptUIAction(type="none"),
        f"Prepared Ola cab link: {args.pickup_name} → {args.drop_name}",
    )


async def _h_calculate_routes(
    args: CalculateRoutesArgs, _session: AsyncSession, _trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    routes = get_routes_provider()
    res = await routes.route(
        Point(latitude=args.origin_lat, longitude=args.origin_lng),
        Point(latitude=args.dest_lat, longitude=args.dest_lng),
        args.travel_mode,
    )
    return (
        res.model_dump(mode="json"),
        ChitraguptUIAction(type="none"),
        f"Route computed ({res.route_status}, {res.distance_meters}m)",
    )


async def _h_search_hotels(
    args: SearchHotelsArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    city = args.city or (trip.destination if trip else "Goa")
    items = query_hotels(city=city, max_budget=args.max_nightly_inr)
    return (
        {"city": city, "hotels": items[:8]},
        ChitraguptUIAction(
            type="navigate",
            path=f"/trips/{trip.id}/mobility" if trip else None,
        ),
        f"Found {len(items[:8])} hotels in {city}",
    )


async def _h_get_itinerary(
    _args: TripIdArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, run = await _load_trip_and_run(session, trip.id if trip else None)
    proposal = run.proposal or {}
    visits = proposal.get("visits", []) if isinstance(proposal, dict) else []
    return (
        {
            "trip_id": str(active_trip.id),
            "version": run.itinerary_version,
            "approval_status": run.approval_status,
            "content_hash": run.content_hash,
            "stops_count": len(visits),
            "stops": visits[:20],
        },
        ChitraguptUIAction(type="navigate", path=f"/trips/{active_trip.id}/itinerary"),
        f"Loaded itinerary v{run.itinerary_version} ({len(visits)} stops)",
    )


async def _h_recalculate_budget(
    _args: TripIdArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, run = await _load_trip_and_run(session, trip.id if trip else None)
    travel_req = _trip_to_travel_request(active_trip)
    breakdown = None
    if run.proposal:
        try:
            prop = ItineraryProposal.model_validate(run.proposal)
            breakdown = calculate_budget_breakdown(travel_req, prop).model_dump(mode="json")
        except Exception:
            breakdown = None
    booking_state = get_booking_state_for_trip(str(active_trip.id))
    return (
        {
            "trip_budget_inr": float(active_trip.budget),
            "currency": active_trip.currency,
            "breakdown": breakdown,
            "catalog_booking_total_inr": (
                booking_state["form"]["total_amount_inr"] if booking_state.get("form") else None
            ),
        },
        ChitraguptUIAction(type="none"),
        f"Calculated budget for ₹{float(active_trip.budget):,.0f} trip",
    )


async def _h_modify_itinerary(
    args: ModifyItineraryArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, run = await _load_trip_and_run(session, trip.id if trip else None)
    return (
        {
            "trip_id": str(active_trip.id),
            "current_version": run.itinerary_version,
            "instruction": args.instruction,
            "next_step": "Use the Assistant text composer or Approve & Finalize to review and apply this modification safely.",
        },
        ChitraguptUIAction(
            type="invalidate_queries",
            path=f"/trips/{active_trip.id}/itinerary",
            query_keys=["trip", "trip-itinerary", "trip-conversation"],
        ),
        f"Queued modification request: {args.instruction[:60]}",
    )


async def _h_run_specialist_analysis(
    args: SpecialistAnalysisArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, _run = await _load_trip_and_run(session, trip.id if trip else None)
    if args.specialist_kind == "destination_research":
        ctx: Any = DestinationResearchContext(
            trip_id=active_trip.id,
            destination=active_trip.destination,
            interests=list(active_trip.interests or []),
            attractions=[],
        )
    elif args.specialist_kind == "budget_analysis":
        ctx = BudgetAnalysisContext(
            trip_id=active_trip.id,
            travellers=active_trip.travellers,
            budget=float(active_trip.budget),
            currency=active_trip.currency,
            budget_fit="unknown",
            costs=[],
        )
    else:
        ctx = ItineraryAnalysisContext(
            trip_id=active_trip.id,
            stops=[],
            routes=[],
            day_windows=[],
        )
    req = SpecialistRequest(
        trip_id=active_trip.id,
        specialist=args.specialist_kind,
        user_question=args.focus_note or f"Run {args.specialist_kind} for {active_trip.destination}",
        context=ctx,
    )
    result = await run_bounded_specialist(req)
    return (
        result.model_dump(mode="json") if hasattr(result, "model_dump") else {"result": str(result)},
        ChitraguptUIAction(type="none"),
        f"Completed AutoGen {args.specialist_kind} analysis",
    )


async def _h_prepare_booking_proposal(
    args: PrepareBookingProposalArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, run = await _load_trip_and_run(session, trip.id if trip else None)
    cat = args.booking_type if args.booking_type in {"flight", "hotel", "train", "bus", "ground_transfer"} else "hotel"
    proposal = await create_booking_proposal(
        session,
        trip_id=active_trip.id,
        req=BookingProposalCreateRequest(
            candidate_ref=args.candidate_ref,
            candidate_category=cat,  # type: ignore[arg-type]
            provider_id=args.provider_name[:64].lower().replace(" ", "_") or "travel_genie",
            proposal_payload={
                "summary": args.summary,
                "itinerary_version": max(1, run.itinerary_version),
                "content_hash": run.content_hash or "",
                "provider_name": args.provider_name,
            },
            currency="INR",
            total_payable_paise=args.total_amount_inr * 100,
        ),
    )
    return (
        {
            "proposal_id": str(proposal.id),
            "proposal_hash": proposal.proposal_hash,
            "status": proposal.status,
            "total_amount_inr": args.total_amount_inr,
            "provider_id": proposal.provider_id,
            "next_step": "Ask user for explicit booking authorization via authorize_booking.",
        },
        ChitraguptUIAction(
            type="navigate",
            path=f"/trips/{active_trip.id}/approvals",
            query_keys=["trip"],
        ),
        f"Prepared booking proposal for ₹{args.total_amount_inr:,}",
    )


async def _h_get_booking_status(
    _args: TripIdArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, _ = await _load_trip_and_run(session, trip.id if trip else None)
    catalog_state = get_booking_state_for_trip(str(active_trip.id))
    proposals = (
        await session.scalars(
            select(BookingProposal).where(BookingProposal.trip_id == active_trip.id)
        )
    ).all()
    return (
        {
            "trip_id": str(active_trip.id),
            "proposals": [
                {
                    "id": str(p.id),
                    "status": p.status,
                    "provider": p.provider_id,
                    "amount_inr": round(p.total_payable_paise / 100),
                }
                for p in proposals
            ],
            "catalog_booking": {
                "has_form": bool(catalog_state.get("form")),
                "has_ticket": bool(catalog_state.get("ticket")),
                "travel_pnr": (catalog_state.get("ticket") or {}).get("travel_pnr"),
                "hotel_confirmation_code": (catalog_state.get("ticket") or {}).get("hotel_confirmation_code"),
            },
        },
        ChitraguptUIAction(type="none"),
        f"Retrieved booking status ({len(proposals)} proposals)",
    )


async def _h_approve_itinerary(
    args: ApproveItineraryArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, run = await _load_trip_and_run(session, trip.id if trip else None)
    snap = await record_decision(
        session,
        run.workflow_id,
        DecisionRequest(
            itinerary_version=run.itinerary_version,
            content_hash=run.content_hash or "",
            decision="approve",
            feedback=args.feedback,
        ),
    )
    return (
        {"approval_status": snap.get("approval_status"), "workflow_status": snap.get("workflow_status")},
        ChitraguptUIAction(
            type="invalidate_queries",
            path=f"/trips/{active_trip.id}/approvals",
            query_keys=["trip", "trip-itinerary"],
        ),
        f"Itinerary v{run.itinerary_version} approved",
    )


async def _h_authorize_booking(
    args: AuthorizeBookingArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, _ = await _load_trip_and_run(session, trip.id if trip else None)
    proposal = await session.get(BookingProposal, args.proposal_id)
    if proposal is None or proposal.trip_id != active_trip.id:
        raise BookingError("booking_proposal_not_found", "Booking proposal not found", 404)
    _prop, auth, attempt = await authorize_booking_proposal(
        session,
        trip_id=active_trip.id,
        proposal_id=proposal.id,
        req=BookingAuthorizationRequest(
            proposal_hash=proposal.proposal_hash,
            user_authorization_ref=f"chitragupt:{_sess.id}:{uuid4().hex[:8]}",
            idempotency_key=f"cg-auth-{proposal.id}-{uuid4().hex[:8]}",
        ),
    )
    return (
        {
            "authorization_id": str(auth.id),
            "attempt_id": str(attempt.id),
            "status": auth.status,
            "proposal_id": str(proposal.id),
        },
        ChitraguptUIAction(type="invalidate_queries", query_keys=["trip"]),
        "Booking authorized by user",
    )


async def _h_initiate_payment(
    args: InitiatePaymentArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    active_trip, _ = await _load_trip_and_run(session, trip.id if trip else None)
    cfg = load_razorpay_config()
    rzp_client = RazorpayClient(cfg)
    payment, checkout = await create_razorpay_order_for_proposal(
        session,
        trip_id=active_trip.id,
        proposal_id=args.proposal_id,
        idempotency_key=f"cg-pay-{args.proposal_id}-{uuid4().hex[:8]}",
        razorpay_client=rzp_client,
    )
    return (
        {
            "payment_id": str(payment.id),
            "razorpay_order_id": checkout.order_id,
            "amount_inr": round(checkout.amount_paise / 100),
            "status": payment.status,
        },
        ChitraguptUIAction(type="navigate", path=f"/trips/{active_trip.id}/approvals"),
        f"Razorpay test order created: {checkout.order_id}",
    )


async def _h_get_past_bookings(
    _args: EmptyArgs, session: AsyncSession, _trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    data = await get_past_bookings_context(session, limit=10)
    total = (
        len(data["past_trips"])
        + len(data["booking_proposals"])
        + len(data["catalog_tickets"])
    )
    return (
        data,
        ChitraguptUIAction(type="none"),
        f"Loaded {len(data['past_trips'])} past trips & {len(data['catalog_tickets'])} issued tickets ({total} records)",
    )


async def _h_save_user_memory(
    args: SaveMemoryArgs, session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    row = await upsert_user_memory(
        session,
        memory_type=args.memory_type,
        memory_key=args.memory_key,
        content=args.content,
        trip_id=trip.id if trip else None,
        source="tool",
    )
    return (
        {"id": str(row.id), "memory_key": row.memory_key, "memory_type": row.memory_type, "content": row.content},
        ChitraguptUIAction(type="none"),
        f"Saved memory: {row.memory_key}",
    )


async def _h_recall_user_memories(
    args: RecallMemoryArgs, session: AsyncSession, _trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    items = await recall_relevant_memories(session, query=args.query, limit=args.limit)
    return (
        {"count": len(items), "memories": items},
        ChitraguptUIAction(type="none"),
        f"Recalled {len(items)} relevant user memories",
    )


async def _h_compare_transport_options(
    args: CompareTransportArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    origin = args.origin or (trip.origin if trip else "Pune")
    dest = args.destination or (trip.destination if trip else "Goa")
    all_opts = query_travel_modes(origin=origin, destination=dest, max_budget=args.max_price_inr)
    by_mode: dict[str, list[dict[str, Any]]] = {"FLIGHT": [], "RAIL": [], "BUS": []}
    for item in all_opts:
        m = str(item.get("mode_type", "")).upper()
        if m in by_mode:
            by_mode[m].append(item)
    summary = {
        "origin": origin,
        "destination": dest,
        "cheapest_flight": min(by_mode["FLIGHT"], key=lambda x: x["price_inr"], default=None),
        "cheapest_train": min(by_mode["RAIL"], key=lambda x: x["price_inr"], default=None),
        "cheapest_bus": min(by_mode["BUS"], key=lambda x: x["price_inr"], default=None),
        "flights_count": len(by_mode["FLIGHT"]),
        "trains_count": len(by_mode["RAIL"]),
        "buses_count": len(by_mode["BUS"]),
    }
    return (
        summary,
        ChitraguptUIAction(
            type="navigate" if (trip and trip.destination.lower() == dest.lower()) else "none",
            path=f"/trips/{trip.id}/mobility" if (trip and trip.destination.lower() == dest.lower()) else None,
        ),
        f"Compared flights, trains & buses ({origin} → {dest})",
    )


async def _h_compare_hotels(
    args: SearchHotelsArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    city = args.city or (trip.destination if trip else "Goa")
    items = query_hotels(city=city, max_budget=args.max_nightly_inr)
    best_value = max(
        items,
        key=lambda h: (float(h.get("star_rating", 0)) / max(1.0, float(h.get("nightly_inr", 1)) / 1000.0)),
        default=None,
    )
    return (
        {"city": city, "count": len(items), "hotels": items[:8], "best_value": best_value},
        ChitraguptUIAction(
            type="navigate" if (trip and trip.destination.lower() == city.lower()) else "none",
            path=f"/trips/{trip.id}/mobility" if (trip and trip.destination.lower() == city.lower()) else None,
        ),
        f"Compared {len(items)} hotels in {city}",
    )


_CITY_TOP_LANDMARKS: dict[str, list[str]] = {
    "amritsar": ["Golden Temple Harmandir Sahib", "Jallianwala Bagh", "Attari-Wagah Border", "Partition Museum", "Gobindgarh Fort", "Durgiana Temple"],
    "shimla": ["The Ridge & Mall Road", "Jakhoo Temple", "Christ Church", "Kufri", "Viceregal Lodge", "Green Valley"],
    "goa": ["Baga Beach", "Fort Aguada", "Basilica of Bom Jesus", "Calangute Beach", "Dudhsagar Falls", "Chapora Fort"],
    "hyderabad": ["Charminar", "Golconda Fort", "Salar Jung Museum", "Hussain Sagar Lake", "Ramoji Film City", "Birla Mandir"],
    "pune": ["Shaniwar Wada", "Aga Khan Palace", "Sinhagad Fort", "Dagdusheth Halwai Ganpati", "Osho Teerth Park", "Lal Mahal"],
    "jaipur": ["Amber Fort", "Hawa Mahal", "City Palace", "Jantar Mantar", "Nahargarh Fort", "Jal Mahal"],
    "udaipur": ["City Palace", "Lake Pichola", "Jag Mandir", "Saheliyon-ki-Bari", "Sajjangarh Monsoon Palace", "Fateh Sagar Lake"],
    "delhi": ["Red Fort", "Qutub Minar", "India Gate", "Humayun's Tomb", "Lotus Temple", "Akshardham"],
    "mumbai": ["Gateway of India", "Marine Drive", "Elephanta Caves", "Siddhivinayak Temple", "Chhatrapati Shivaji Terminus", "Juhu Beach"],
    "bengaluru": ["Lalbagh Botanical Garden", "Cubbon Park", "Bangalore Palace", "ISKCON Temple", "Vidhana Soudha", "Nandi Hills"],
    "chennai": ["Marina Beach", "Kapaleeshwarar Temple", "Fort St. George", "San Thome Basilica", "Dakshinachitra", "Elliot's Beach"],
    "kolkata": ["Victoria Memorial", "Howrah Bridge", "Dakshineswar Kali Temple", "Indian Museum", "Marble Palace", "Prinsep Ghat"],
    "kochi": ["Fort Kochi", "Chinese Fishing Nets", "Mattancherry Palace", "Jewish Synagogue", "Marine Drive", "Cherai Beach"],
    "varanasi": ["Kashi Vishwanath Temple", "Dashashwamedh Ghat", "Sarnath", "Assi Ghat", "Manikarnika Ghat", "Ramnagar Fort"],
    "agra": ["Taj Mahal", "Agra Fort", "Fatehpur Sikri", "Mehtab Bagh", "Itimad-ud-Daulah", "Akbar's Tomb"],
    "rishikesh": ["Laxman Jhula", "Triveni Ghat", "Parmarth Niketan", "Beatles Ashram", "Ram Jhula", "Neelkanth Mahadev"],
    "darjeeling": ["Tiger Hill", "Batasia Loop", "Darjeeling Himalayan Railway", "Peace Pagoda", "Padmaja Naidu Zoo", "Happy Valley Tea Estate"],
    "mysuru": ["Mysore Palace", "Chamundi Hill", "Brindavan Gardens", "St. Philomena's Church", "Mysore Zoo", "Karanji Lake"],
    "ahmedabad": ["Sabarmati Ashram", "Adalaj Stepwell", "Kankaria Lake", "Sidi Saiyyed Mosque", "Akshardham", "Riverfront"],
    "jodhpur": ["Mehrangarh Fort", "Umaid Bhawan Palace", "Jaswant Thada", "Mandore Gardens", "Clock Tower Market", "Rao Jodha Desert Rock Park"],
}


def _enrich_plan_draft(
    current: dict[str, Any] | None,
    updates: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Merge partial Plan & Launch inputs, auto-pick catalog options, and compute next wizard step."""
    draft = dict(current or {})
    for key in (
        "origin", "destination", "departure_date", "return_date",
        "travellers", "intercity_mode", "interests", "constraints",
        "transport_strategy", "hotel_strategy",
    ):
        val = updates.get(key)
        if val is not None and val != "":
            if isinstance(val, date):
                draft[key] = val.isoformat()
            elif key in ("origin", "destination"):
                draft[key] = resolve_city_name(str(val))
            elif key == "constraints":
                existing = list(draft.get("constraints") or [])
                merged = list(dict.fromkeys([*existing, *[str(c).strip().lower() for c in val if str(c).strip()]]))
                draft["constraints"] = merged
            elif key == "intercity_mode":
                norm = str(val).strip().upper()
                if norm in ("TRAIN", "RAILWAY", "RAILWAYS", "IRCTC"):
                    norm = "RAIL"
                elif norm in ("CAR", "CAB", "OLA", "TAXI"):
                    norm = "DRIVE"
                elif norm in ("FLIGHTS", "AIR", "PLANE"):
                    norm = "FLIGHT"
                elif norm in ("BUSES", "VOLVO"):
                    norm = "BUS"
                if norm in ("FLIGHT", "RAIL", "BUS", "DRIVE"):
                    draft["intercity_mode"] = norm
            else:
                draft[key] = val

    # Budget allocation: preserve exact individual sub-checkpoints (4a travel, 4b hotel, 4c food, 4d misc)
    has_explicit_split = any(
        updates.get(k) is not None
        for k in ("travel_budget_inr", "hotel_budget_inr", "food_budget_inr", "misc_budget_inr")
    )
    if has_explicit_split:
        for src_k, dst_k in (
            ("travel_budget_inr", "travel_budget"),
            ("hotel_budget_inr", "hotel_budget"),
            ("food_budget_inr", "food_budget"),
            ("misc_budget_inr", "misc_budget"),
        ):
            if updates.get(src_k) is not None:
                draft[dst_k] = int(updates[src_k])
        split_sum = sum(
            int(draft.get(k, 0)) for k in ("travel_budget", "hotel_budget", "food_budget", "misc_budget")
        )
        if updates.get("total_budget_inr"):
            draft["total_budget_inr"] = int(updates["total_budget_inr"])
        elif all(draft.get(k) is not None for k in ("travel_budget", "hotel_budget", "food_budget", "misc_budget")):
            draft["total_budget_inr"] = split_sum
    elif updates.get("total_budget_inr"):
        tot = int(updates["total_budget_inr"])
        draft["total_budget_inr"] = tot
        draft["travel_budget"] = round(tot * 0.40)
        draft["hotel_budget"] = round(tot * 0.33)
        draft["food_budget"] = round(tot * 0.17)
        draft["misc_budget"] = max(0, tot - draft["travel_budget"] - draft["hotel_budget"] - draft["food_budget"])

    # Calculate duration & nights
    duration_days = 0
    nights = 2
    if draft.get("departure_date") and draft.get("return_date"):
        try:
            d1 = date.fromisoformat(str(draft["departure_date"]))
            d2 = date.fromisoformat(str(draft["return_date"]))
            if d2 > d1:
                duration_days = (d2 - d1).days + 1
                nights = max(1, duration_days - 1)
                draft["duration_days"] = duration_days
                draft["nights"] = nights
        except ValueError:
            pass

    # Auto-pick via MCP planner server tools (respecting strategies & constraints)
    origin = draft.get("origin")
    dest = draft.get("destination")
    pax = int(draft.get("travellers") or 2)
    explicit_mode = str(draft.get("intercity_mode")).upper() if draft.get("intercity_mode") else None
    t_strategy = str(draft.get("transport_strategy") or "cost_efficient").lower()
    h_strategy = str(draft.get("hotel_strategy") or "best_rated").lower()
    constraints_set = {str(c).lower() for c in (draft.get("constraints") or [])}
    is_family = bool(constraints_set & {"family_friendly", "middle_class_family", "kids"})
    no_overnight_bus = "no_overnight_bus" in constraints_set
    ac_train = "ac_train" in constraints_set
    pure_veg = "pure_veg" in constraints_set

    if origin and dest:
        if explicit_mode != "DRIVE":
            chosen_t = pick_best_transport(
                origin=origin,
                destination=dest,
                travellers=pax,
                max_total_budget_inr=draft.get("travel_budget"),
                preferred_mode=None if t_strategy == "cost_efficient" and not updates.get("intercity_mode") else explicit_mode,
                strategy=t_strategy if t_strategy in ("cost_efficient", "fastest", "balanced") else "cost_efficient",  # type: ignore[arg-type]
                no_overnight_bus=no_overnight_bus,
                ac_train=ac_train,
            )
            if chosen_t:
                draft["intercity_mode"] = chosen_t["mode"]
                draft["selected_transport"] = chosen_t

        chosen_h = pick_best_hotel(
            city=dest,
            nights=nights,
            max_total_budget_inr=draft.get("hotel_budget"),
            strategy=h_strategy if h_strategy in ("best_rated", "budget_friendly", "balanced") else "best_rated",  # type: ignore[arg-type]
            family_friendly=is_family,
        )
        if chosen_h:
            draft["selected_hotel"] = chosen_h

        picked_food = pick_best_food_cafes(
            city=dest,
            travellers=pax,
            total_food_budget_inr=draft.get("food_budget"),
            duration_days=max(1, duration_days or 3),
            pure_veg=pure_veg,
            limit=3,
        )
        if picked_food:
            draft["selected_food_ids"] = [f["id"] for f in picked_food]
            draft["selected_food_items"] = picked_food

        if updates.get("day_places"):
            pool = list(updates["day_places"])
            total_d = max(1, duration_days or 3)
            dp: dict[str, list[str]] = {}
            idx = 0
            for d in range(1, total_d + 1):
                picks: list[str] = []
                for _ in range(min(3, max(1, len(pool) // total_d))):
                    cand = pool[idx % len(pool)]
                    if cand not in picks:
                        picks.append(cand)
                    idx += 1
                dp[str(d)] = picks
            draft["day_places"] = dp
        elif updates.get("auto_fill_places"):
            draft["day_places"] = build_auto_filled_day_places(dest, max(1, duration_days or 3))

    # Determine missing required fields (never invent dates!)
    missing: list[str] = []
    if not draft.get("origin"):
        missing.append("origin")
    if not draft.get("destination"):
        missing.append("destination")
    if not draft.get("departure_date"):
        missing.append("departure_date")
    if not draft.get("return_date"):
        missing.append("return_date")
    if not draft.get("travellers"):
        missing.append("travellers")
    if not draft.get("travel_budget"):
        missing.append("travel_budget")
    if not draft.get("hotel_budget"):
        missing.append("hotel_budget")
    if not draft.get("food_budget"):
        missing.append("food_budget")
    if draft.get("misc_budget") is None:
        missing.append("misc_budget")

    # Ensure total_budget_inr computed if all 4 sub-budgets exist
    if not draft.get("total_budget_inr") and all(
        draft.get(k) is not None for k in ("travel_budget", "hotel_budget", "food_budget", "misc_budget")
    ):
        draft["total_budget_inr"] = sum(
            int(draft[k]) for k in ("travel_budget", "hotel_budget", "food_budget", "misc_budget")
        )

    next_cp = compute_next_checkpoint(draft)
    draft["next_checkpoint"] = next_cp
    draft["active_checkpoint"] = updates.get("active_checkpoint") or next_cp
    draft["missing_fields"] = missing
    draft["ready_to_launch"] = len(missing) == 0

    # Auto-compute wizard step from active checkpoint
    if updates.get("active_checkpoint") in CHECKPOINT_TO_STEP:
        draft["step"] = CHECKPOINT_TO_STEP[str(updates["active_checkpoint"])]
    elif updates.get("step") is not None and not (int(updates["step"]) == 0 and draft.get("origin") and draft.get("destination") and "departure_date" in missing):
        draft["step"] = int(updates["step"])
    else:
        draft["step"] = CHECKPOINT_TO_STEP.get(next_cp, 5)

    draft["_rev"] = int(time.time() * 1000)
    return draft, missing


async def _h_update_plan_draft(
    args: UpdatePlanDraftArgs,
    session: AsyncSession,
    _trip: Trip | None,
    _rt: WorkflowRuntime | None,
    cg_session: ChitraguptSession,
):
    updates = args.model_dump(exclude_none=True)
    draft, missing = _enrich_plan_draft(cg_session.plan_draft_json, updates)
    cg_session.plan_draft_json = draft
    flag_modified(cg_session, "plan_draft_json")
    await session.flush()

    origin = draft.get("origin") or "Pune"
    dest = draft.get("destination") or "Hyderabad"
    path = f"/plan?origin={origin}&destination={dest}"
    step_labels = ["Cities", "Dates", "Travellers", "Budget & Mode", "Places", "Review"]
    step_name = step_labels[min(5, max(0, int(draft.get("step", 0))))]
    already_launched = bool(cg_session.trip_id or draft.get("launched_trip_id"))
    return (
        {
            "plan_draft": draft,
            "missing_fields": missing,
            "ready_to_launch": len(missing) == 0,
            "active_wizard_step": step_name,
        },
        ChitraguptUIAction(
            type="none" if already_launched else "update_plan_draft",
            path=None if already_launched else path,
            plan_draft=None if already_launched else draft,
        ),
        f"Updated Plan & Launch (Step: {step_name}; missing: {', '.join(missing) or 'none'})",
    )


async def _h_launch_plan_and_orchestrate(
    args: LaunchPlanArgs,
    session: AsyncSession,
    _trip: Trip | None,
    runtime: WorkflowRuntime | None,
    cg_session: ChitraguptSession,
):
    updates = args.model_dump(exclude_none=True)
    draft, missing = _enrich_plan_draft(cg_session.plan_draft_json, updates)
    cg_session.plan_draft_json = draft
    flag_modified(cg_session, "plan_draft_json")
    await session.flush()

    if missing:
        origin = draft.get("origin") or "Pune"
        dest = draft.get("destination") or "Hyderabad"
        return (
            {
                "launched": False,
                "missing_fields": missing,
                "plan_draft": draft,
                "message": f"Cannot launch yet — ask the user for: {', '.join(missing)}. Never invent missing dates.",
            },
            ChitraguptUIAction(
                type="update_plan_draft",
                path=f"/plan?origin={origin}&destination={dest}",
                plan_draft=draft,
            ),
            f"Waiting for missing details: {', '.join(missing)}",
        )

    if runtime is None:
        raise RuntimeError("Workflow runtime unavailable.")

    dep = date.fromisoformat(str(draft["departure_date"]))
    ret = date.fromisoformat(str(draft["return_date"]))
    if ret <= dep:
        raise ValueError("Return date must be after departure date.")

    origin = str(draft["origin"])
    dest = str(draft["destination"])
    pax = int(draft["travellers"])
    tot_budget = float(draft["total_budget_inr"])
    interests = list(draft.get("interests") or ["Heritage", "Culture", "Food"])

    # 1. Start authoritative LangGraph + OR-Tools CP-SAT workflow
    req = TravelRequest(
        origin=origin,
        destination=dest,
        departure_date=dep,
        return_date=ret,
        travellers=pax,
        budget=tot_budget,
        currency="INR",
        interests=interests,
        travel_mode="DRIVE",
    )
    workflow_id = await runtime.start_workflow(req)
    run = await session.get(WorkflowRun, workflow_id)
    if run is None:
        raise RuntimeError("Workflow started but record could not be loaded.")
    created_trip = await session.get(Trip, run.trip_id)
    if created_trip is None:
        raise RuntimeError("Trip record missing after workflow start.")
    access_token = secrets.token_urlsafe(32)
    created_trip.access_token_hash = _hash_token(access_token)
    cg_session.trip_id = created_trip.id
    await session.flush()

    # 2. Run AutoGen multi-agent specialists in PARALLEL (destination research + budget analysis)
    sel_t = draft.get("selected_transport") or {}
    sel_h = draft.get("selected_hotel") or {}
    t_amt = int(sel_t.get("priceInr") or 0)
    h_amt = int(sel_h.get("totalStayInr") or 0)
    pkg_total = max(1, t_amt + h_amt) if (t_amt + h_amt) > 0 else max(1, int(tot_budget * 0.65))
    flat_landmarks = [
        AttractionSummary(name=p, category="landmark", source="curated_catalog")
        for plist in (draft.get("day_places") or {}).values()
        for p in (plist or [])
    ][:8]

    async def _run_one_specialist(kind: str) -> tuple[str, dict[str, Any]]:
        try:
            ctx: Any = (
                DestinationResearchContext(
                    trip_id=created_trip.id,
                    destination=dest,
                    interests=interests,
                    attractions=flat_landmarks,
                )
                if kind == "destination_research"
                else BudgetAnalysisContext(
                    trip_id=created_trip.id,
                    travellers=pax,
                    budget=tot_budget,
                    currency="INR",
                    budget_fit="within_budget" if pkg_total <= tot_budget else "over_budget",
                    estimated_total=float(pkg_total),
                    costs=[
                        CostSummary(category="transport", amount_paise=max(0, t_amt) * 100, provenance="quoted"),
                        CostSummary(category="hotel", amount_paise=max(0, h_amt) * 100, provenance="quoted"),
                    ],
                )
            )
            s_req = SpecialistRequest(
                trip_id=created_trip.id,
                specialist=kind,  # type: ignore[arg-type]
                user_question=f"Analyze {origin} to {dest} trip ({pax} pax, budget ₹{int(tot_budget):,}, constraints: {', '.join(draft.get('constraints') or []) or 'standard'})",
                context=ctx,
                timeout_seconds=25.0,
            )
            s_res = await run_bounded_specialist(s_req)
            return kind, (s_res.model_dump(mode="json") if hasattr(s_res, "model_dump") else {"status": "completed"})
        except Exception as exc:  # noqa: BLE001
            return kind, {"status": "degraded", "note": str(exc)[:120]}

    pairs = await asyncio.gather(
        _run_one_specialist("destination_research"),
        _run_one_specialist("budget_analysis"),
    )
    agent_reports = dict(pairs)

    # 3. Create authoritative Booking Proposal for the combined chosen travel + stay package
    proposal = await create_booking_proposal(
        session,
        trip_id=created_trip.id,
        req=BookingProposalCreateRequest(
            candidate_ref=f"pkg-{sel_t.get('id', 'mode')}-{sel_h.get('id', 'hotel')}"[:120],
            candidate_category="hotel",
            provider_id="chitragupt_package",
            proposal_payload={
                "summary": f"{origin} → {dest} ({dep.isoformat()} to {ret.isoformat()}, {pax} pax): {sel_t.get('title', draft.get('intercity_mode'))} + {sel_h.get('name', 'Hotel')}",
                "itinerary_version": max(1, run.itinerary_version),
                "content_hash": run.content_hash or "",
                "selected_transport": sel_t,
                "selected_hotel": sel_h,
            },
            currency="INR",
            total_payable_paise=pkg_total * 100,
        ),
    )

    draft["launched_trip_id"] = str(created_trip.id)
    draft["proposal_id"] = str(proposal.id)
    cg_session.plan_draft_json = draft
    flag_modified(cg_session, "plan_draft_json")
    await session.flush()

    return (
        {
            "launched": True,
            "trip_id": str(created_trip.id),
            "workflow_id": str(workflow_id),
            "workflow_status": run.status,
            "origin": origin,
            "destination": dest,
            "departure_date": dep.isoformat(),
            "return_date": ret.isoformat(),
            "travellers": pax,
            "total_budget_inr": tot_budget,
            "selected_transport": sel_t,
            "selected_hotel": sel_h,
            "day_places": draft.get("day_places", {}),
            "proposal_id": str(proposal.id),
            "package_total_inr": pkg_total,
            "agents_executed": ["langgraph_workflow", "ortools_cpsat", "autogen_destination_research", "autogen_budget_analysis", "booking_proposal_agent"],
            "agent_reports": agent_reports,
            "hitl_next_step": "Ask user to explicitly confirm Stage 1 (approve_itinerary), Stage 2 (authorize_booking), and Stage 3 (initiate_payment).",
        },
        ChitraguptUIAction(
            type="bind_trip",
            path=f"/trips/{created_trip.id}/itinerary",
            trip_id=str(created_trip.id),
            trip_access_token=access_token,
            plan_draft=draft,
            query_keys=["trip", "trip-itinerary"],
        ),
        f"Orchestrated full {origin} → {dest} trip ({pax} pax, ₹{pkg_total:,} proposal ready)",
    )


async def _h_select_discover_cities(
    args: SelectDiscoverCitiesArgs,
    session: AsyncSession,
    _trip: Trip | None,
    _rt: WorkflowRuntime | None,
    cg_session: ChitraguptSession,
):
    orig = resolve_city_name(args.origin) or args.origin
    dest = resolve_city_name(args.destination) or args.destination
    draft, missing = _enrich_plan_draft(
        cg_session.plan_draft_json,
        {"origin": orig, "destination": dest},
    )
    cg_session.plan_draft_json = draft
    flag_modified(cg_session, "plan_draft_json")
    await session.flush()

    return (
        {
            "origin": orig,
            "destination": dest,
            "auto_launch": args.auto_launch,
            "next_checkpoint": draft["next_checkpoint"],
            "missing_fields": missing,
            "plan_draft": draft,
            "prompt_next": "Ask the user what dates they are planning for.",
        },
        ChitraguptUIAction(
            type="select_discover_cities",
            origin=orig,
            destination=dest,
            auto_launch=args.auto_launch,
            path=f"/plan?origin={orig}&destination={dest}",
            plan_draft=draft,
        ),
        f"Selected {orig} → {dest} on Discover OS and launched Plan & Launch",
    )


async def _h_auto_fill_places(
    args: AutoFillPlacesArgs,
    session: AsyncSession,
    _trip: Trip | None,
    _rt: WorkflowRuntime | None,
    cg_session: ChitraguptSession,
):
    draft = dict(cg_session.plan_draft_json or {})
    dest = resolve_city_name(args.destination or draft.get("destination")) or "Hyderabad"
    days = int(draft.get("duration_days") or 3)
    dp = build_auto_filled_day_places(dest, days)
    updates: dict[str, Any] = {
        "destination": dest,
        "auto_fill_places": True,
        "active_checkpoint": "review" if args.advance_to_review else "places",
    }
    draft, missing = _enrich_plan_draft(draft, updates)
    draft["day_places"] = dp
    if args.advance_to_review:
        draft["step"] = 5
        draft["active_checkpoint"] = "review"
    cg_session.plan_draft_json = draft
    flag_modified(cg_session, "plan_draft_json")
    await session.flush()

    return (
        {
            "destination": dest,
            "day_places": dp,
            "step": draft["step"],
            "active_checkpoint": draft["active_checkpoint"],
            "missing_fields": missing,
            "plan_draft": draft,
        },
        ChitraguptUIAction(
            type="trigger_auto_fill_places",
            plan_draft=draft,
        ),
        f"AI auto-filled best {dest} places across {days} days",
    )


async def _h_download_plan(
    _args: EmptyArgs,
    _session: AsyncSession,
    _trip: Trip | None,
    _rt: WorkflowRuntime | None,
    cg_session: ChitraguptSession,
):
    draft = dict(cg_session.plan_draft_json or {})
    return (
        {"downloading": True, "route": f"{draft.get('origin', '')} -> {draft.get('destination', '')}"},
        ChitraguptUIAction(type="download_plan", plan_draft=draft),
        "Triggered Plan & Launch JSON download",
    )


async def _h_jump_to_checkpoint(
    args: JumpToCheckpointArgs,
    session: AsyncSession,
    _trip: Trip | None,
    _rt: WorkflowRuntime | None,
    cg_session: ChitraguptSession,
):
    cp = args.checkpoint.strip().lower()
    if cp not in CHECKPOINT_TO_STEP:
        cp = "dates"
    draft, missing = _enrich_plan_draft(cg_session.plan_draft_json, {"active_checkpoint": cp})
    cg_session.plan_draft_json = draft
    flag_modified(cg_session, "plan_draft_json")
    await session.flush()

    orig = draft.get("origin") or "Pune"
    dest = draft.get("destination") or "Hyderabad"
    return (
        {"active_checkpoint": cp, "step": draft["step"], "missing_fields": missing, "plan_draft": draft},
        ChitraguptUIAction(
            type="update_plan_draft",
            path=f"/plan?origin={orig}&destination={dest}",
            plan_draft=draft,
        ),
        f"Opened checkpoint: {cp.replace('_', ' ')}",
    )


def _build_ola_url(pickup_name: str, drop_name: str, category: str = "economy_sedan", when: str = "now") -> str:
    params = urlencode(
        {
            "utm_source": "travel_genie",
            "pickup_name": pickup_name,
            "drop_name": drop_name,
            "category": category or "economy_sedan",
            "when": when if when in ("now", "later") else "now",
            "dsw": "yes",
        }
    )
    return f"https://book.olacabs.com/?{params}"


def _confirm_ola_ride(args: dict[str, Any], trip: Trip | None) -> tuple[str, dict[str, Any]]:
    city_fallback = trip.destination if trip else "current location"
    pickup = args.get("pickup_name") or f"Hotel, {city_fallback}"
    drop = args.get("drop_name") or "selected destination"
    cat = args.get("category") or "economy_sedan"
    return (
        f"Ready to book an **Ola {cat.replace('_', ' ')}** from **{pickup}** to **{drop}** right now. Please confirm to open Ola booking!",
        {"stage": "ola_ride_confirmation", "pickup_name": pickup, "drop_name": drop, "category": cat, "when": args.get("when", "now")},
    )


async def _h_ask_ola_destination(
    _args: EmptyArgs,
    _session: AsyncSession,
    trip: Trip | None,
    _rt: WorkflowRuntime | None,
    _sess: ChitraguptSession,
):
    path = f"/trips/{trip.id}/mobility" if trip else "/"
    return (
        {
            "needs_destination": True,
            "message": "Where would you like to go in Ola? Tell me your destination (and pickup if different), and I'll fill it right into the Ola booking card!",
        },
        ChitraguptUIAction(
            type="set_ola_ride",
            path=path,
            ola_ride={
                "pickup_name": f"Hotel, {trip.destination}" if trip else "Current Location",
                "drop_name": "",
                "category": "economy_sedan",
                "when": "now",
                "confirmed": False,
                "focus": True,
            },
        ),
        "Opened Ola card — asking for destination",
    )


async def _h_prepare_ola_ride(
    args: PrepareOlaRideArgs,
    _session: AsyncSession,
    trip: Trip | None,
    _rt: WorkflowRuntime | None,
    _sess: ChitraguptSession,
):
    pickup = args.pickup_name or (f"Hotel, {trip.destination}" if trip else "Current Location")
    url = _build_ola_url(pickup, args.drop_name, args.category, args.when)
    ride = {
        "pickup_name": pickup,
        "drop_name": args.drop_name,
        "category": args.category,
        "when": args.when,
        "booking_url": url,
        "confirmed": True,
        "focus": True,
    }
    return (
        {
            "pickup_name": pickup,
            "drop_name": args.drop_name,
            "category": args.category,
            "when": args.when,
            "booking_url": url,
            "status": "ride_ready_confirmed",
        },
        ChitraguptUIAction(
            type="open_ola_url",
            path=f"/trips/{trip.id}/mobility" if trip else None,
            ola_ride=ride,
        ),
        f"Confirmed Ola {args.category} ride: {pickup} → {args.drop_name}",
    )


async def _h_search_world_knowledge(
    args: WorldKnowledgeArgs,
    _session: AsyncSession,
    trip: Trip | None,
    _rt: WorkflowRuntime | None,
    _sess: ChitraguptSession,
):
    trip_hint = f" (Active trip context: {trip.origin} to {trip.destination}, {trip.departure_date.isoformat()})" if trip else ""
    answer, provider_used, web_ctx = await ask_unified_brain(
        question=args.query,
        system_instruction=(
            "You are GENIE — CHITRAGUPT, a knowledgeable real-time Travel & World OS assistant. "
            f"Give a concise, accurate, factual answer.{trip_hint}"
        ),
        use_web_search=True,
    )
    return (
        {
            "query": args.query,
            "answer": answer,
            "brain_provider": provider_used,
            "web_source": web_ctx.get("source", "llm"),
            "snippets_count": len(web_ctx.get("snippets") or []),
        },
        ChitraguptUIAction(type="none"),
        f"Answered via {provider_used} + {web_ctx.get('source', 'llm')}",
    )


async def _h_get_route_insights(
    args: RouteInsightsArgs,
    session: AsyncSession,
    trip: Trip | None,
    _rt: WorkflowRuntime | None,
    _sess: ChitraguptSession,
):
    ri = await extract_trip_route_insights(session, trip)
    if args.day and ri.get("visits"):
        ri["filtered_day"] = args.day
        ri["day_visits"] = [v for v in ri["visits"] if v.get("day") == args.day]
    return (
        ri,
        ChitraguptUIAction(
            type="navigate" if trip else "none",
            path=f"/trips/{trip.id}/routes" if trip else None,
            day=args.day,
        ),
        f"Loaded route insights ({ri.get('visits_count', 0)} stops, {ri.get('total_route_distance_km', 0)} km)",
    )


async def _h_focus_itinerary_view(
    args: FocusItineraryArgs,
    _session: AsyncSession,
    trip: Trip | None,
    _rt: WorkflowRuntime | None,
    _sess: ChitraguptSession,
):
    if args.place_name:
        action = ChitraguptUIAction(
            type="highlight_place",
            path=f"/trips/{trip.id}/itinerary" if trip else None,
            day=args.day,
            place_id=args.place_name,
        )
        msg = f"Focused stop {args.place_name}"
    else:
        action = ChitraguptUIAction(
            type="highlight_day",
            path=f"/trips/{trip.id}/itinerary" if trip else None,
            day=args.day or 1,
        )
        msg = f"Opened Day {args.day or 1} itinerary"
    return ({"day": args.day, "place_name": args.place_name}, action, msg)


async def _h_navigate(
    args: NavigateArgs, _session: AsyncSession, trip: Trip | None, _rt: WorkflowRuntime | None, _sess: ChitraguptSession
):
    page = args.page.strip().lower().lstrip("/")
    if page in ("home", "discover", "landing"):
        path = "/"
    elif page in ("plan", "wizard", "launch"):
        path = "/plan"
    elif trip and page in ("itinerary", "mobility", "routes", "assistant", "approvals"):
        path = f"/trips/{trip.id}/{page}"
    else:
        path = "/"
    return (
        {"navigated_to": path, "day": args.day},
        ChitraguptUIAction(type="navigate", path=path, day=args.day),
        f"Opened {path}",
    )


def _confirm_itinerary(args: dict[str, Any], trip: Trip | None) -> tuple[str, dict[str, Any]]:
    label = f"{trip.origin} → {trip.destination}" if trip else "current trip"
    return (
        f"Please confirm that you approve the finalized itinerary for {label}.",
        {"stage": "1_itinerary_approval", "trip": label, "feedback": args.get("feedback", "")},
    )


def _confirm_booking(args: dict[str, Any], trip: Trip | None) -> tuple[str, dict[str, Any]]:
    return (
        "Please explicitly confirm that you authorize this booking proposal. No money is charged in this step.",
        {"stage": "2_booking_authorization", "proposal_id": args.get("proposal_id"), "trip": trip.destination if trip else ""},
    )


def _confirm_payment(args: dict[str, Any], trip: Trip | None) -> tuple[str, dict[str, Any]]:
    amt = args.get("amount_inr", 0)
    return (
        f"Please explicitly confirm payment of ₹{amt:,} via Razorpay Test Checkout.",
        {"stage": "3_payment_authorization", "amount_inr": amt, "proposal_id": args.get("proposal_id"), "trip": trip.destination if trip else ""},
    )


TOOL_REGISTRY: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in [
        ToolSpec(
            name="create_trip",
            description="Create a new domestic India trip and launch the LangGraph + OR-Tools optimization workflow. Requires exact origin, destination, departure_date (YYYY-MM-DD), return_date (YYYY-MM-DD), travellers, and budget in INR.",
            args_model=CreateTripArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=True,
            handler=_h_create_trip,
        ),
        ToolSpec(
            name="get_trip_status",
            description="Fetch the current active trip's details, budget, dates, and workflow/approval status.",
            args_model=TripIdArgs,
            requires_trip=True,
            requires_confirmation=False,
            blocking=False,
            handler=_h_get_trip_status,
        ),
        ToolSpec(
            name="search_destinations",
            description="Search supported Indian destinations (20 cities) by name or state.",
            args_model=SearchDestinationsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_destinations,
        ),
        ToolSpec(
            name="search_attractions",
            description="Discover top attractions for a destination city using configured Places/catalog provider.",
            args_model=SearchAttractionsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_attractions,
        ),
        ToolSpec(
            name="search_restaurants",
            description="Find cafes and restaurants for a destination filtered by budget, cuisine, or vegetarian preference.",
            args_model=SearchRestaurantsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_restaurants,
        ),
        ToolSpec(
            name="search_flights",
            description="Search flights across Indian airlines and SerpApi between origin and destination.",
            args_model=SearchTransportArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_flights,
        ),
        ToolSpec(
            name="search_trains",
            description="Search IRCTC railway options across Sleeper, 3A, 2A, and Vande Bharat classes.",
            args_model=SearchTransportArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_trains,
        ),
        ToolSpec(
            name="search_buses",
            description="Search intercity bus options across Seater, AC Sleeper, EV, and Volvo Multi-Axle classes.",
            args_model=SearchTransportArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_buses,
        ),
        ToolSpec(
            name="search_cabs",
            description="Prepare an Ola Cab deep link between pickup and drop locations.",
            args_model=SearchCabsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_cabs,
        ),
        ToolSpec(
            name="calculate_routes",
            description="Calculate real distance and duration between two latitude/longitude points.",
            args_model=CalculateRoutesArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_calculate_routes,
        ),
        ToolSpec(
            name="search_hotels",
            description="Search staying hotels for a city across budget, standard, premium, and luxury tiers.",
            args_model=SearchHotelsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_hotels,
        ),
        ToolSpec(
            name="get_itinerary",
            description="Retrieve the active trip's optimized day-by-day itinerary and navigate to it.",
            args_model=TripIdArgs,
            requires_trip=True,
            requires_confirmation=False,
            blocking=False,
            handler=_h_get_itinerary,
        ),
        ToolSpec(
            name="recalculate_budget",
            description="Calculate the complete trip cost breakdown and compare against the user's budget.",
            args_model=TripIdArgs,
            requires_trip=True,
            requires_confirmation=False,
            blocking=False,
            handler=_h_recalculate_budget,
        ),
        ToolSpec(
            name="modify_itinerary",
            description="Propose a modification to the active trip itinerary (add/remove/move stop or lower budget).",
            args_model=ModifyItineraryArgs,
            requires_trip=True,
            requires_confirmation=False,
            blocking=True,
            handler=_h_modify_itinerary,
        ),
        ToolSpec(
            name="run_specialist_analysis",
            description="Invoke the bounded AutoGen specialist agent for destination_research, itinerary_analysis, or budget_analysis.",
            args_model=SpecialistAnalysisArgs,
            requires_trip=True,
            requires_confirmation=False,
            blocking=False,
            handler=_h_run_specialist_analysis,
        ),
        ToolSpec(
            name="prepare_booking_proposal",
            description="Stage 1 of booking: create a non-binding booking proposal for review before authorization or payment.",
            args_model=PrepareBookingProposalArgs,
            requires_trip=True,
            requires_confirmation=False,
            blocking=True,
            handler=_h_prepare_booking_proposal,
        ),
        ToolSpec(
            name="get_booking_status",
            description="Check current booking proposals, payment statuses, and issued PNR/hotel confirmation codes.",
            args_model=TripIdArgs,
            requires_trip=True,
            requires_confirmation=False,
            blocking=False,
            handler=_h_get_booking_status,
        ),
        ToolSpec(
            name="approve_itinerary",
            description="Stage 1 HITL gate: approve the finalized itinerary. Always requires explicit user click confirmation.",
            args_model=ApproveItineraryArgs,
            requires_trip=True,
            requires_confirmation=True,
            blocking=True,
            handler=_h_approve_itinerary,
            confirmation_builder=_confirm_itinerary,
        ),
        ToolSpec(
            name="authorize_booking",
            description="Stage 2 HITL gate: authorize a booking proposal. Always requires explicit user click confirmation.",
            args_model=AuthorizeBookingArgs,
            requires_trip=True,
            requires_confirmation=True,
            blocking=True,
            handler=_h_authorize_booking,
            confirmation_builder=_confirm_booking,
        ),
        ToolSpec(
            name="initiate_payment",
            description="Stage 3 HITL gate: initiate Razorpay Test-Mode payment for an authorized booking proposal. Always requires explicit user click confirmation.",
            args_model=InitiatePaymentArgs,
            requires_trip=True,
            requires_confirmation=True,
            blocking=True,
            handler=_h_initiate_payment,
            confirmation_builder=_confirm_payment,
        ),
        ToolSpec(
            name="get_past_bookings",
            description="Retrieve the user's past trips, booking proposals, and issued PNR/hotel vouchers from PostgreSQL memory.",
            args_model=EmptyArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_get_past_bookings,
        ),
        ToolSpec(
            name="save_user_memory",
            description="Save a durable user preference, budget habit, food habit, or travel fact to Chitragupt's semantic memory.",
            args_model=SaveMemoryArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_save_user_memory,
        ),
        ToolSpec(
            name="recall_user_memories",
            description="Semantically recall stored user preferences, past habits, dislikes, and facts.",
            args_model=RecallMemoryArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_recall_user_memories,
        ),
        ToolSpec(
            name="compare_transport_options",
            description="Compare flights, IRCTC trains, and buses side-by-side sorted by price and duration.",
            args_model=CompareTransportArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_compare_transport_options,
        ),
        ToolSpec(
            name="compare_hotels",
            description="Compare hotels across budget, standard, premium, and luxury tiers and identify best value.",
            args_model=SearchHotelsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_compare_hotels,
        ),
        ToolSpec(
            name="navigate_page",
            description="Navigate the Travel-Genie UI to home, plan, itinerary, mobility, routes, assistant, or approvals.",
            args_model=NavigateArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_navigate,
        ),
        ToolSpec(
            name="update_plan_draft",
            description=(
                "Populate and advance the live Plan & Launch wizard (/plan) step by step with whatever details the user provided "
                "(origin, destination, departure_date, return_date, travellers, budgets, intercity_mode, interests, day_places). "
                "NEVER invent missing dates! Call this immediately when the user asks to plan or book a trip so /plan fills visibly."
            ),
            args_model=UpdatePlanDraftArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_update_plan_draft,
        ),
        ToolSpec(
            name="launch_plan_and_orchestrate",
            description=(
                "Execute complete multi-agent Plan & Launch orchestration: auto-selects budget-fitting transport/hotel/places, "
                "launches LangGraph + OR-Tools CP-SAT workflow, runs AutoGen destination_research & budget_analysis specialists, "
                "and prepares the booking proposal (pausing cleanly before HITL authorization/payment). Requires exact dates from user."
            ),
            args_model=LaunchPlanArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_launch_plan_and_orchestrate,
        ),
        ToolSpec(
            name="select_discover_cities",
            description=(
                "Select Origin and Destination cities visibly on Discover OS (/) and automatically click Launch Trip OS "
                "to enter Plan & Launch at the Dates checkpoint with zero page refresh."
            ),
            args_model=SelectDiscoverCitiesArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_select_discover_cities,
        ),
        ToolSpec(
            name="auto_fill_places",
            description=(
                "Trigger AI Auto-Fill Places inside Plan & Launch Step 5 to populate the best sightseeing places day-wise "
                "across all planned days, then optionally advance to Review."
            ),
            args_model=AutoFillPlacesArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_auto_fill_places,
        ),
        ToolSpec(
            name="download_plan",
            description="Download the current Plan & Launch itinerary plan as a JSON file directly on the user's browser.",
            args_model=EmptyArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_download_plan,
        ),
        ToolSpec(
            name="jump_to_checkpoint",
            description=(
                "Jump directly to a specific Plan & Launch checkpoint so the user can edit it without losing other details: "
                "cities, dates, travellers, travel_budget, hotel_budget, food_budget, misc_budget, places, or review."
            ),
            args_model=JumpToCheckpointArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_jump_to_checkpoint,
        ),
        ToolSpec(
            name="ask_ola_destination",
            description="Open the Mobility & Hotels Ola Cab card and ask the user for their destination when they say 'book ola' without naming a drop location.",
            args_model=EmptyArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_ask_ola_destination,
        ),
        ToolSpec(
            name="prepare_ola_ride",
            description=(
                "Set pickup/drop/category in the Ola Cab card and request explicit HITL approval BEFORE confirming/opening the Ola ride. "
                "Always requires user confirmation click."
            ),
            args_model=PrepareOlaRideArgs,
            requires_trip=False,
            requires_confirmation=True,
            blocking=True,
            handler=_h_prepare_ola_ride,
            confirmation_builder=_confirm_ola_ride,
        ),
        ToolSpec(
            name="search_world_knowledge",
            description="Answer any real-time outside-world question (weather, visas, festivals, news, history, trivia, travel advice) via live SerpApi + Gemini/Groq/Ollama.",
            args_model=WorldKnowledgeArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_search_world_knowledge,
        ),
        ToolSpec(
            name="get_route_insights",
            description="Retrieve complete live route insights, leg-by-leg distances, driving times, and schedule summary for the active trip and open Route Planner & Insights.",
            args_model=RouteInsightsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_get_route_insights,
        ),
        ToolSpec(
            name="focus_itinerary_view",
            description="Switch the live Day-by-Day Itinerary page to a specific day (1..N) or highlight a specific attraction stop on the map & detail card.",
            args_model=FocusItineraryArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_focus_itinerary_view,
        ),
    ]
}


from app.services.chitragupt_platform_tools import get_platform_tool_defs


def _register_platform_tools() -> None:
    for td in get_platform_tool_defs():
        TOOL_REGISTRY[td["name"]] = ToolSpec(**td)


_register_platform_tools()


def get_gemini_tool_declarations() -> list[dict[str, Any]]:
    return [spec.gemini_declaration() for spec in TOOL_REGISTRY.values()]


async def execute_chitragupt_tool(
    *,
    session: AsyncSession,
    cg_session: ChitraguptSession,
    tool_call_id: str,
    tool_name: str,
    raw_arguments: dict[str, Any],
    trip: Trip | None,
    runtime: WorkflowRuntime | None,
    idempotency_key: str | None = None,
    confirmed_audit: ChitraguptToolAuditLog | None = None,
) -> ChitraguptToolExecuteResponse:
    started = time.perf_counter()
    spec = TOOL_REGISTRY.get(tool_name)
    if spec is None:
        audit = ChitraguptToolAuditLog(
            id=uuid4(),
            session_id=cg_session.id,
            trip_id=trip.id if trip else None,
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            idempotency_key=idempotency_key,
            arguments_json=_sanitize_args(raw_arguments),
            requires_confirmation=False,
            confirmation_status="not_required",
            execution_status="blocked",
            error_code="unknown_tool",
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        session.add(audit)
        await session.flush()
        return ChitraguptToolExecuteResponse(
            audit_id=audit.id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="blocked",
            error=f"Tool '{tool_name}' is not in the authorized Chitragupt registry.",
        )

    # Strict Pydantic argument validation
    try:
        validated = spec.args_model.model_validate(raw_arguments or {})
    except ValidationError as exc:
        audit = ChitraguptToolAuditLog(
            id=uuid4(),
            session_id=cg_session.id,
            trip_id=trip.id if trip else None,
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            idempotency_key=idempotency_key,
            arguments_json=_sanitize_args(raw_arguments),
            requires_confirmation=spec.requires_confirmation,
            confirmation_status="not_required",
            execution_status="failed",
            error_code="invalid_arguments",
            result_summary=str(exc)[:300],
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        session.add(audit)
        await session.flush()
        return ChitraguptToolExecuteResponse(
            audit_id=audit.id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="failed",
            error=f"Invalid tool arguments: {exc.errors()[0]['msg'] if exc.errors() else str(exc)}",
        )

    if spec.requires_trip and trip is None:
        audit = ChitraguptToolAuditLog(
            id=uuid4(),
            session_id=cg_session.id,
            trip_id=None,
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            idempotency_key=idempotency_key,
            arguments_json=_sanitize_args(raw_arguments),
            requires_confirmation=spec.requires_confirmation,
            confirmation_status="not_required",
            execution_status="blocked",
            error_code="trip_required",
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        session.add(audit)
        await session.flush()
        return ChitraguptToolExecuteResponse(
            audit_id=audit.id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="blocked",
            error="An active trip is required for this operation.",
        )

    # HITL Confirmation Gate: never execute sensitive financial/booking actions without explicit click!
    if spec.requires_confirmation and confirmed_audit is None:
        audit_id = uuid4()
        canonical = json.dumps(raw_arguments or {}, sort_keys=True, default=str)
        args_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
        raw_token = _sign_confirmation_token(cg_session.id, audit_id, tool_name, args_hash)
        prompt, summary = (
            spec.confirmation_builder(raw_arguments or {}, trip)
            if spec.confirmation_builder
            else (f"Please explicitly confirm executing {tool_name}.", raw_arguments or {})
        )
        audit = ChitraguptToolAuditLog(
            id=audit_id,
            session_id=cg_session.id,
            trip_id=trip.id if trip else None,
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            idempotency_key=idempotency_key,
            arguments_json=_sanitize_args(raw_arguments or {}),
            requires_confirmation=True,
            confirmation_status="pending",
            confirmation_token_hash=_hash_token(raw_token),
            execution_status="pending",
            result_summary=prompt,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        session.add(audit)
        await session.flush()
        return ChitraguptToolExecuteResponse(
            audit_id=audit.id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="awaiting_confirmation",
            requires_confirmation=True,
            confirmation_prompt=prompt,
            confirmation_summary=summary,
            confirmation_token=raw_token,
            ui_action=(
                ChitraguptUIAction(
                    type="set_ola_ride",
                    path=f"/trips/{trip.id}/mobility" if trip else None,
                    ola_ride={
                        "pickup_name": raw_arguments.get("pickup_name") or (f"Hotel, {trip.destination}" if trip else "Current Location"),
                        "drop_name": raw_arguments.get("drop_name") or "",
                        "category": raw_arguments.get("category") or "economy_sedan",
                        "when": raw_arguments.get("when") or "now",
                        "booking_url": _build_ola_url(
                            raw_arguments.get("pickup_name") or (f"Hotel, {trip.destination}" if trip else "Current Location"),
                            raw_arguments.get("drop_name") or "",
                            raw_arguments.get("category") or "economy_sedan",
                            raw_arguments.get("when") or "now",
                        ),
                        "confirmed": False,
                        "focus": True,
                    },
                )
                if tool_name == "prepare_ola_ride"
                else ChitraguptUIAction(type="open_confirmation")
            ),
            result={"message": prompt, "requires_user_click": True},
        )

    # Execute authorized backend handler
    audit = confirmed_audit or ChitraguptToolAuditLog(
        id=uuid4(),
        session_id=cg_session.id,
        trip_id=trip.id if trip else None,
        tool_name=tool_name,
        tool_call_id=tool_call_id,
        idempotency_key=idempotency_key,
        arguments_json=_sanitize_args(raw_arguments or {}),
        requires_confirmation=spec.requires_confirmation,
        confirmation_status="confirmed" if confirmed_audit else "not_required",
        execution_status="pending",
    )
    if confirmed_audit is None:
        session.add(audit)
    try:
        result, ui_action, summary_text = await spec.handler(validated, session, trip, runtime, cg_session)
        audit.execution_status = "succeeded"
        audit.result_summary = summary_text
        audit.duration_ms = int((time.perf_counter() - started) * 1000)
        if confirmed_audit:
            audit.confirmation_status = "confirmed"
            audit.confirmation_token_hash = None  # single-use token consumed
        await record_behavior_event(
            session,
            event_type="tool_call",
            session_id=cg_session.id,
            trip_id=trip.id if trip else None,
            payload={"tool_name": tool_name, "status": "succeeded", "summary": summary_text},
        )
        await session.flush()
        return ChitraguptToolExecuteResponse(
            audit_id=audit.id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="succeeded",
            requires_confirmation=spec.requires_confirmation,
            ui_action=ui_action,
            result=result,
        )
    except (ValueError, BookingError, DecisionError, PendingModificationError) as exc:
        audit.execution_status = "failed"
        audit.error_code = getattr(exc, "code", "tool_error")
        audit.result_summary = str(exc)[:300]
        audit.duration_ms = int((time.perf_counter() - started) * 1000)
        await session.flush()
        return ChitraguptToolExecuteResponse(
            audit_id=audit.id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="failed",
            error=str(exc),
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("chitragupt_tool_execution_error", extra={"tool": tool_name})
        audit.execution_status = "failed"
        audit.error_code = "internal_error"
        audit.result_summary = str(exc)[:300]
        audit.duration_ms = int((time.perf_counter() - started) * 1000)
        await session.flush()
        return ChitraguptToolExecuteResponse(
            audit_id=audit.id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="failed",
            error="The requested travel operation encountered a temporary issue. Please try again.",
        )
