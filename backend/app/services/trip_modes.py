"""Unified Planning Modes Service: Within-City & Multi-Destination Sequential Journeys.

Reuses the centralized 50-destination registry, catalog DB, OR-Tools/schedule helpers,
immutable ItineraryVersion storage, and SSE event broadcaster.
Never fabricates live fares, availability, or opening hours.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
import secrets
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.data.destinations import (
    DestinationSpec,
    estimate_leg_transport,
    get_landmarks_for_destination,
    haversine_km,
    resolve_destination,
)
from app.db.catalog_db import query_food_cafes, query_hotels, query_travel_modes
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.planned_visit import PlannedVisit
from app.db.models.trip import Trip
from app.db.models.trip_extensions import ActivityProgress, TripDestination, TripProgress
from app.db.models.user import User
from app.db.models.workflow_registry import WorkflowRegistry
from app.db.models.workflow_run import WorkflowRun
from app.schemas.planning import (
    DestinationStopInput,
    MultiDestinationTripCreateRequest,
    UpdateDestinationsRequest,
    WithinCityTripCreateRequest,
)
from app.services.trip_events import publish_trip_event


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _content_hash(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _safe_catalog_hotel(dest: DestinationSpec, max_nightly_inr: int | None = None) -> dict[str, Any]:
    try:
        hotels = query_hotels(city=dest.name, max_budget=max_nightly_inr)
        if hotels:
            h = hotels[0]
            return {
                "id": h["id"],
                "name": h["hotel_name"],
                "nightly_inr": int(h["nightly_inr"]),
                "rating": float(h["star_rating"]),
                "neighbourhood": h["neighbourhood"],
                "source": "catalog_reference",
                "is_live_quote": False,
            }
    except Exception:
        pass
    return {
        "name": f"Stay in {dest.default_hub_name or dest.name}",
        "nightly_inr": max_nightly_inr or 2500,
        "rating": None,
        "neighbourhood": dest.default_hub_name or dest.name,
        "source": "estimated_placeholder",
        "is_live_quote": False,
    }


def _safe_catalog_transport(
    origin: DestinationSpec,
    dest: DestinationSpec,
    travellers: int,
    preferred_mode: str | None = None,
) -> dict[str, Any]:
    estimate = estimate_leg_transport(origin, dest)
    mode_filter = preferred_mode.upper() if preferred_mode and preferred_mode.upper() in ("FLIGHT", "RAIL", "BUS") else None
    try:
        opts = query_travel_modes(origin=origin.name, destination=dest.name, mode_type=mode_filter)
        if opts:
            chosen = opts[0]
            return {
                **estimate,
                "selected_mode": str(chosen["mode_type"]).upper(),
                "provider_name": chosen["provider_name"],
                "service_code": chosen["service_code"],
                "departure_time": chosen["departure_time"],
                "arrival_time": chosen["arrival_time"],
                "duration_label": chosen["duration_label"],
                "fare_per_person_inr": int(chosen["price_inr"]),
                "total_fare_inr": int(chosen["price_inr"]) * max(1, travellers),
                "source": "catalog_reference",
                "is_live_quote": False,
                "alternatives_count": max(0, len(opts) - 1),
            }
    except Exception:
        pass
    return {
        **estimate,
        "selected_mode": mode_filter or estimate["suggested_mode"],
        "provider_name": "Suggested route",
        "service_code": None,
        "duration_label": f"{estimate['estimated_duration_minutes'] // 60}h {estimate['estimated_duration_minutes'] % 60}m",
        "fare_per_person_inr": None,
        "total_fare_inr": None,
        "alternatives_count": 0,
    }


def _build_local_day_schedule(
    dest: DestinationSpec,
    *,
    day_number: int,
    day_date: date,
    interests: list[str],
    pinned_names: list[str],
    start_idx: int,
    travel_mode: str = "DRIVE",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build morning/afternoon/evening local visits with meal breaks & proximity-sorted hops."""
    landmarks = get_landmarks_for_destination(dest.id)
    interest_low = {i.casefold() for i in interests}

    pinned_set = {p.strip().casefold() for p in pinned_names if p.strip()}
    pinned_first = [lm for lm in landmarks if lm["name"].casefold() in pinned_set]
    others = [lm for lm in landmarks if lm["name"].casefold() not in pinned_set]
    others.sort(key=lambda x: (0 if x["category"].casefold() in interest_low else 1, -float(x["rating"])))

    ordered = pinned_first + others
    # Add any custom user-pinned names not yet in catalog using destination hub coords
    known_low = {o["name"].casefold() for o in ordered}
    for pname in pinned_names:
        if pname.strip() and pname.strip().casefold() not in known_low:
            ordered.insert(
                0,
                {
                    "place_id": f"pinned-{dest.id}-{abs(hash(pname)) % 99999}",
                    "name": pname.strip(),
                    "category": "Pinned",
                    "latitude": dest.latitude,
                    "longitude": dest.longitude,
                    "rating": None,
                    "opening_hours_status": "not_verified",
                    "source": "user_provided",
                    "visit_duration_minutes": 75,
                    "city": dest.name,
                    "destination_id": dest.id,
                },
            )

    if not ordered:
        return [], []

    # Take up to 3 balanced stops per day (morning, afternoon, evening) with meal buffer
    picks: list[dict[str, Any]] = []
    for k in range(min(3, len(ordered))):
        picks.append(ordered[(start_idx + k) % len(ordered)])

    # Sort daily picks geographically from first stop (nearest-neighbor heuristic)
    if len(picks) > 1:
        route_order = [picks[0]]
        remaining = picks[1:]
        while remaining:
            cur = route_order[-1]
            nxt = min(
                remaining,
                key=lambda x: haversine_km(cur["latitude"], cur["longitude"], x["latitude"], x["longitude"]),
            )
            route_order.append(nxt)
            remaining.remove(nxt)
        picks = route_order

    slots = [(9, 30, "Morning"), (13, 30, "Afternoon"), (17, 0, "Evening")]
    visits: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []
    for i, stop in enumerate(picks):
        hh, mm, slot_label = slots[i]
        dur = int(stop.get("visit_duration_minutes") or 75)
        arr = datetime.combine(day_date, time(hh, mm))
        dep = arr + timedelta(minutes=dur)
        visits.append(
            {
                "day": day_number,
                "slot": slot_label,
                "place_id": f"{stop['place_id']}-d{day_number}",
                "base_place_id": stop["place_id"],
                "name": stop["name"],
                "category": stop["category"],
                "destination_id": dest.id,
                "destination_name": dest.name,
                "latitude": stop["latitude"],
                "longitude": stop["longitude"],
                "arrival": arr.isoformat(),
                "departure": dep.isoformat(),
                "start_time": arr.strftime("%H:%M"),
                "end_time": dep.strftime("%H:%M"),
                "visit_minutes": dur,
                "duration_minutes": dur,
                "estimated_cost": "0",
                "opening_hours_status": stop["opening_hours_status"],
                "source": stop["source"],
                "is_pinned": stop["name"].casefold() in pinned_set,
                "status": "NOT_STARTED",
            }
        )
        if i > 0:
            prev = picks[i - 1]
            km = round(haversine_km(prev["latitude"], prev["longitude"], stop["latitude"], stop["longitude"]) * 1.25, 2)
            mins = max(8, int(round(km / 24.0 * 60)))
            routes.append(
                {
                    "day": day_number,
                    "origin_place_id": f"{prev['place_id']}-d{day_number}",
                    "destination_place_id": f"{stop['place_id']}-d{day_number}",
                    "origin": {"latitude": prev["latitude"], "longitude": prev["longitude"]},
                    "destination": {"latitude": stop["latitude"], "longitude": stop["longitude"]},
                    "distance_meters": int(km * 1000),
                    "distance_km": km,
                    "duration_seconds": mins * 60,
                    "duration_min": mins,
                    "travel_mode": travel_mode,
                    "route_status": "available",
                    "source": "haversine_city_estimate",
                }
            )
    return visits, routes


def _safe_food_picks(dest: DestinationSpec) -> list[dict[str, Any]]:
    try:
        spots = query_food_cafes(city=dest.name)
        return [
            {
                "name": f["name"],
                "category": f["category"],
                "rating": float(f["rating"]),
                "avg_cost_for_two_inr": int(f["avg_cost_for_two_inr"]),
                "neighbourhood": f["neighbourhood"],
                "source": "catalog_reference",
            }
            for f in spots[:4]
        ]
    except Exception:
        return []


async def _create_base_trip_shell(
    session: AsyncSession,
    *,
    trip_mode: str,
    origin: str | None,
    destination: str,
    departure_date: date,
    return_date: date,
    travellers: int,
    budget: float,
    currency: str,
    interests: list[str],
) -> tuple[Trip, WorkflowRun, str]:
    workflow_id = uuid4()
    trip_id = uuid4()
    access_token = secrets.token_urlsafe(32)
    email = f"guest-{workflow_id}@travel-genie.local"
    user = User(email=email)
    session.add(user)
    await session.flush()

    session.add(
        WorkflowRegistry(
            workflow_id=workflow_id,
            checkpoint_thread_id=str(workflow_id),
            lifecycle_status="awaiting_review",
            recovery_status="healthy",
            initial_state={
                "trip_mode": trip_mode,
                "origin": origin,
                "destination": destination,
            },
        )
    )
    trip = Trip(
        id=trip_id,
        user_id=user.id,
        workflow_id=workflow_id,
        status="proposal_pending",
        trip_mode=trip_mode,
        origin=origin,
        destination=destination,
        departure_date=departure_date,
        return_date=return_date,
        travellers=travellers,
        interests=list(interests),
        budget=Decimal(str(round(budget, 2))),
        currency=currency,
        access_token_hash=_hash_token(access_token),
        current_itinerary_version=1,
        last_approved_version=None,
    )
    session.add(trip)
    await session.flush()

    run = WorkflowRun(
        workflow_id=workflow_id,
        trip_id=trip_id,
        status="awaiting_review",
        itinerary_version=1,
        approval_status="pending",
    )
    session.add(run)
    await session.flush()
    return trip, run, access_token


async def _persist_proposal_and_progress(
    session: AsyncSession,
    *,
    trip: Trip,
    run: WorkflowRun,
    version: int,
    proposal: dict[str, Any],
    initial_dest_id: str | None,
    dest_rows: list[TripDestination],
) -> str:
    digest = _content_hash(proposal)
    proposal_with_meta = {**proposal, "workflow_id": str(run.workflow_id), "trip_id": str(trip.id), "itinerary_version": version}
    run.itinerary_version = version
    run.content_hash = digest
    run.proposal = proposal_with_meta
    run.updated_at = _utcnow()
    trip.current_itinerary_version = version
    trip.updated_at = _utcnow()

    session.add(
        ItineraryVersion(
            workflow_id=run.workflow_id,
            version=version,
            content_hash=digest,
            proposal=proposal_with_meta,
        )
    )
    for v in proposal_with_meta.get("visits", []):
        st = None
        if v.get("start_time"):
            try:
                parts = str(v["start_time"]).split(":")
                st = time(int(parts[0]), int(parts[1]))
            except Exception:
                st = None
        session.add(
            PlannedVisit(
                workflow_id=run.workflow_id,
                version=version,
                day=int(v["day"]),
                place_id=str(v["place_id"])[:128],
                start_time=st,
                duration_minutes=int(v.get("duration_minutes") or 60),
                estimated_cost=Decimal(str(v.get("estimated_cost") or 0)),
            )
        )
        session.add(
            ActivityProgress(
                trip_id=trip.id,
                itinerary_version=version,
                day=int(v["day"]),
                place_id=str(v["place_id"])[:128],
                place_name=str(v.get("name") or v["place_id"])[:255],
                status=str(v.get("status") or "NOT_STARTED"),
                is_pinned=bool(v.get("is_pinned")),
            )
        )

    prog = await session.scalar(select(TripProgress).where(TripProgress.trip_id == trip.id))
    if prog is None:
        prog = TripProgress(
            trip_id=trip.id,
            status="NOT_STARTED",
            current_day=1,
            current_destination_id=initial_dest_id,
            current_version=version,
            last_approved_version=trip.last_approved_version,
        )
        session.add(prog)
    else:
        prog.current_version = version
        if initial_dest_id:
            prog.current_destination_id = initial_dest_id
        prog.updated_at = _utcnow()

    for dr in dest_rows:
        session.add(dr)
    await session.flush()
    return digest


async def create_within_city_trip(
    session: AsyncSession,
    req: WithinCityTripCreateRequest,
) -> dict[str, Any]:
    """Create a complete single-city itinerary with NO origin and ZERO intercity legs."""
    spec = resolve_destination(req.destination)
    if spec is None:
        raise ValueError(f"Unsupported destination: {req.destination}")

    total_days = max(1, (req.return_date - req.departure_date).days + 1)
    max_nightly = max(1000, int((req.budget * 0.35) / max(1, total_days - 1 or 1)))
    hotel_info = _safe_catalog_hotel(spec, max_nightly_inr=max_nightly)
    food_picks = _safe_food_picks(spec)

    visits: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []
    for d in range(1, total_days + 1):
        d_date = req.departure_date + timedelta(days=d - 1)
        dv, dr = _build_local_day_schedule(
            spec,
            day_number=d,
            day_date=d_date,
            interests=req.interests,
            pinned_names=req.pinned_places if d == 1 else [],
            start_idx=(d - 1) * 3,
            travel_mode=req.local_transport_preference or "DRIVE",
        )
        visits.extend(dv)
        routes.extend(dr)

    trip, run, access_token = await _create_base_trip_shell(
        session,
        trip_mode="within_city",
        origin=None,  # explicit: NO origin required
        destination=spec.name,
        departure_date=req.departure_date,
        return_date=req.return_date,
        travellers=req.travellers,
        budget=req.budget,
        currency=req.currency,
        interests=req.interests,
    )
    await publish_trip_event(trip.id, "trip_planning_started", {"mode": "within_city", "destination": spec.name})

    dest_row = TripDestination(
        id=uuid4(),
        trip_id=trip.id,
        sequence_order=0,
        destination_id=spec.id,
        destination_name=spec.name,
        arrival_date=req.departure_date,
        departure_date=req.return_date,
        stay_days=total_days,
        allocated_budget=Decimal(str(round(req.budget, 2))),
        transport_from_name=None,
        transport_mode_in=None,
        transport_summary_json={},
        hotel_summary_json=hotel_info,
        local_schedule_json=[v["name"] for v in visits],
        status="upcoming",
    )

    proposal = {
        "trip_mode": "within_city",
        "origin": None,
        "destination": spec.name,
        "destination_id": spec.id,
        "planning_radius_km": spec.planning_radius_km,
        "intercity_legs": [],  # NEVER create artificial intercity transport legs!
        "destinations": [
            {
                "sequence_order": 0,
                "destination_id": spec.id,
                "destination_name": spec.name,
                "arrival_date": req.departure_date.isoformat(),
                "departure_date": req.return_date.isoformat(),
                "stay_days": total_days,
                "allocated_budget_inr": round(req.budget, 2),
                "hotel": hotel_info,
                "food_highlights": food_picks,
            }
        ],
        "visits": visits,
        "routes": routes,
        "hotel": hotel_info,
        "food_highlights": food_picks,
        "budget_summary": {
            "total_budget_inr": round(req.budget, 2),
            "estimated_hotel_inr": int(hotel_info.get("nightly_inr") or 0) * max(1, total_days - 1),
            "intercity_transport_inr": 0,
            "local_buffer_inr": max(0, int(req.budget * 0.15)),
        },
        "total_days": total_days,
        "warnings": [],
    }
    digest = await _persist_proposal_and_progress(
        session,
        trip=trip,
        run=run,
        version=1,
        proposal=proposal,
        initial_dest_id=spec.id,
        dest_rows=[dest_row],
    )
    await publish_trip_event(trip.id, "itinerary_version_updated", {"version": 1, "mode": "within_city"})
    return {
        "trip_id": str(trip.id),
        "workflow_id": str(run.workflow_id),
        "trip_access_token": access_token,
        "trip_mode": "within_city",
        "origin": None,
        "destination": spec.name,
        "total_days": total_days,
        "itinerary_version": 1,
        "content_hash": digest,
        "intercity_legs": [],
        "visits_count": len(visits),
        "proposal": proposal,
    }


def _assemble_multi_destination_plan(
    stops: list[DestinationStopInput],
    *,
    start_date: date,
    travellers: int,
    total_budget: float,
    interests: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], date]:
    """Build strictly sequential N-leg plan: Destination N-1 is ALWAYS origin of Destination N."""
    if len(stops) > settings.max_multi_destinations:
        raise ValueError(f"At most {settings.max_multi_destinations} destinations are allowed per journey.")

    resolved_specs: list[DestinationSpec] = []
    for st in stops:
        sp = resolve_destination(st.destination)
        if sp is None:
            raise ValueError(f"Unsupported destination: {st.destination}")
        resolved_specs.append(sp)

    total_days = sum(max(1, int(s.stay_days)) for s in stops)
    per_day_budget = total_budget / max(1, total_days)

    cursor_date = start_date
    dest_items: list[dict[str, Any]] = []
    legs: list[dict[str, Any]] = []
    visits: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []
    global_day = 1

    for idx, (st, sp) in enumerate(zip(stops, resolved_specs)):
        stay_days = max(1, int(st.stay_days))
        arr_date = cursor_date
        dep_date = arr_date + timedelta(days=stay_days - 1)
        alloc = round(float(st.allocated_budget) if st.allocated_budget is not None else per_day_budget * stay_days, 2)

        leg_in: dict[str, Any] = {}
        from_name: str | None = None
        if idx > 0:
            prev_sp = resolved_specs[idx - 1]
            from_name = prev_sp.name
            leg_in = _safe_catalog_transport(
                prev_sp,
                sp,
                travellers=travellers,
                preferred_mode=st.transport_mode_in,
            )
            leg_in["sequence_order"] = idx
            leg_in["travel_date"] = arr_date.isoformat()
            legs.append(leg_in)

        max_nightly = max(1000, int((alloc * 0.4) / max(1, stay_days - 1 or 1)))
        hotel_info = _safe_catalog_hotel(sp, max_nightly_inr=max_nightly)
        food_picks = _safe_food_picks(sp)

        local_names: list[str] = []
        for local_d in range(stay_days):
            cur_date = arr_date + timedelta(days=local_d)
            dv, dr = _build_local_day_schedule(
                sp,
                day_number=global_day,
                day_date=cur_date,
                interests=interests,
                pinned_names=st.pinned_places if local_d == 0 else [],
                start_idx=local_d * 3,
            )
            visits.extend(dv)
            routes.extend(dr)
            local_names.extend([v["name"] for v in dv])
            global_day += 1

        dest_items.append(
            {
                "sequence_order": idx,
                "destination_id": sp.id,
                "destination_name": sp.name,
                "state": sp.state,
                "latitude": sp.latitude,
                "longitude": sp.longitude,
                "arrival_date": arr_date.isoformat(),
                "departure_date": dep_date.isoformat(),
                "stay_days": stay_days,
                "allocated_budget_inr": alloc,
                "transport_from_name": from_name,
                "transport_mode_in": leg_in.get("selected_mode") if leg_in else None,
                "transport_in": leg_in,
                "hotel": hotel_info,
                "food_highlights": food_picks,
                "local_stops": local_names,
            }
        )
        cursor_date = dep_date + timedelta(days=1)

    end_date = start_date + timedelta(days=max(0, total_days - 1))
    return dest_items, legs, visits, routes, end_date


async def create_multi_destination_trip(
    session: AsyncSession,
    req: MultiDestinationTripCreateRequest,
) -> dict[str, Any]:
    """Create a unified sequential multi-destination journey (Destination N-1 -> N)."""
    dest_items, legs, visits, routes, end_date = _assemble_multi_destination_plan(
        req.destinations,
        start_date=req.start_date,
        travellers=req.travellers,
        total_budget=req.total_budget,
        interests=req.interests,
    )
    first_dest = dest_items[0]
    last_dest = dest_items[-1]
    total_days = max(1, (end_date - req.start_date).days + 1)

    trip, run, access_token = await _create_base_trip_shell(
        session,
        trip_mode="multi_destination",
        origin=first_dest["destination_name"],
        destination=last_dest["destination_name"],
        departure_date=req.start_date,
        return_date=end_date,
        travellers=req.travellers,
        budget=req.total_budget,
        currency=req.currency,
        interests=req.interests,
    )
    await publish_trip_event(
        trip.id,
        "trip_planning_started",
        {"mode": "multi_destination", "route": " -> ".join(d["destination_name"] for d in dest_items)},
    )

    dest_rows = [
        TripDestination(
            id=uuid4(),
            trip_id=trip.id,
            sequence_order=d["sequence_order"],
            destination_id=d["destination_id"],
            destination_name=d["destination_name"],
            arrival_date=date.fromisoformat(d["arrival_date"]),
            departure_date=date.fromisoformat(d["departure_date"]),
            stay_days=d["stay_days"],
            allocated_budget=Decimal(str(d["allocated_budget_inr"])),
            transport_from_name=d["transport_from_name"],
            transport_mode_in=d["transport_mode_in"],
            transport_summary_json=d["transport_in"],
            hotel_summary_json=d["hotel"],
            local_schedule_json=d["local_stops"],
            status="upcoming",
        )
        for d in dest_items
    ]

    intercity_cost = sum(int(leg.get("total_fare_inr") or 0) for leg in legs)
    hotel_cost = sum(int((d["hotel"] or {}).get("nightly_inr") or 0) * max(1, d["stay_days"]) for d in dest_items)

    proposal = {
        "trip_mode": "multi_destination",
        "origin": first_dest["destination_name"],
        "destination": last_dest["destination_name"],
        "route_label": " → ".join(d["destination_name"] for d in dest_items),
        "destinations": dest_items,
        "intercity_legs": legs,
        "visits": visits,
        "routes": routes,
        "hotel": first_dest["hotel"],
        "total_days": total_days,
        "budget_summary": {
            "total_budget_inr": round(req.total_budget, 2),
            "allocated_sum_inr": round(sum(d["allocated_budget_inr"] for d in dest_items), 2),
            "estimated_intercity_inr": intercity_cost,
            "estimated_hotel_inr": hotel_cost,
        },
        "warnings": [],
    }
    digest = await _persist_proposal_and_progress(
        session,
        trip=trip,
        run=run,
        version=1,
        proposal=proposal,
        initial_dest_id=first_dest["destination_id"],
        dest_rows=dest_rows,
    )
    await publish_trip_event(trip.id, "itinerary_version_updated", {"version": 1, "mode": "multi_destination"})
    return {
        "trip_id": str(trip.id),
        "workflow_id": str(run.workflow_id),
        "trip_access_token": access_token,
        "trip_mode": "multi_destination",
        "route_label": proposal["route_label"],
        "total_days": total_days,
        "itinerary_version": 1,
        "content_hash": digest,
        "destinations": dest_items,
        "intercity_legs": legs,
        "visits_count": len(visits),
        "proposal": proposal,
    }


async def update_multi_destination_stops(
    session: AsyncSession,
    trip: Trip,
    req: UpdateDestinationsRequest,
) -> dict[str, Any]:
    """Add/remove/reorder/change durations & recalculate all sequential legs & budgets."""
    run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))
    if run is None:
        raise ValueError("Trip workflow not found")

    # Preserve pinned activity names across recalculation when requested
    pinned_by_dest: dict[str, list[str]] = {}
    if req.preserve_pinned:
        cur_ver = max(1, int(run.itinerary_version or 1))
        pinned_rows = (
            await session.scalars(
                select(ActivityProgress).where(
                    ActivityProgress.trip_id == trip.id,
                    ActivityProgress.itinerary_version == cur_ver,
                    ActivityProgress.is_pinned.is_(True),
                )
            )
        ).all()
        cur_iv = await session.scalar(
            select(ItineraryVersion)
            .where(ItineraryVersion.workflow_id == run.workflow_id)
            .order_by(desc(ItineraryVersion.version))
        )
        dest_lookup: dict[str, str] = {}
        for v in ((cur_iv.proposal or {}).get("visits") or []) if cur_iv else []:
            dest_lookup[str(v.get("place_id"))] = str(v.get("destination_id") or "")
        for p in pinned_rows:
            did = dest_lookup.get(p.place_id, "")
            if did:
                pinned_by_dest.setdefault(did, []).append(p.place_name)

    stops: list[DestinationStopInput] = []
    for st in req.destinations:
        sp = resolve_destination(st.destination)
        merged_pins = list(st.pinned_places)
        if sp and sp.id in pinned_by_dest:
            for nm in pinned_by_dest[sp.id]:
                if nm not in merged_pins:
                    merged_pins.append(nm)
        stops.append(st.model_copy(update={"pinned_places": merged_pins}))

    start_dt = req.start_date or trip.departure_date
    total_budget = float(req.total_budget) if req.total_budget is not None else float(trip.budget)
    dest_items, legs, visits, routes, end_date = _assemble_multi_destination_plan(
        stops,
        start_date=start_dt,
        travellers=trip.travellers,
        total_budget=total_budget,
        interests=list(trip.interests or []),
    )

    # Replace trip_destinations rows atomically
    old_rows = (await session.scalars(select(TripDestination).where(TripDestination.trip_id == trip.id))).all()
    for r in old_rows:
        await session.delete(r)
    await session.flush()

    trip.trip_mode = "multi_destination" if len(dest_items) > 1 else "within_city"
    trip.origin = dest_items[0]["destination_name"] if len(dest_items) > 1 else None
    trip.destination = dest_items[-1]["destination_name"]
    trip.departure_date = start_dt
    trip.return_date = end_date
    trip.budget = Decimal(str(round(total_budget, 2)))

    new_version = int(run.itinerary_version or 0) + 1
    total_days = max(1, (end_date - start_dt).days + 1)
    dest_rows = [
        TripDestination(
            id=uuid4(),
            trip_id=trip.id,
            sequence_order=d["sequence_order"],
            destination_id=d["destination_id"],
            destination_name=d["destination_name"],
            arrival_date=date.fromisoformat(d["arrival_date"]),
            departure_date=date.fromisoformat(d["departure_date"]),
            stay_days=d["stay_days"],
            allocated_budget=Decimal(str(d["allocated_budget_inr"])),
            transport_from_name=d["transport_from_name"],
            transport_mode_in=d["transport_mode_in"],
            transport_summary_json=d["transport_in"],
            hotel_summary_json=d["hotel"],
            local_schedule_json=d["local_stops"],
            status="upcoming",
        )
        for d in dest_items
    ]
    proposal = {
        "trip_mode": trip.trip_mode,
        "origin": trip.origin,
        "destination": trip.destination,
        "route_label": " → ".join(d["destination_name"] for d in dest_items),
        "destinations": dest_items,
        "intercity_legs": legs,
        "visits": visits,
        "routes": routes,
        "hotel": dest_items[0]["hotel"],
        "total_days": total_days,
        "budget_summary": {
            "total_budget_inr": round(total_budget, 2),
            "allocated_sum_inr": round(sum(d["allocated_budget_inr"] for d in dest_items), 2),
            "estimated_intercity_inr": sum(int(leg.get("total_fare_inr") or 0) for leg in legs),
            "estimated_hotel_inr": sum(int((d["hotel"] or {}).get("nightly_inr") or 0) * max(1, d["stay_days"]) for d in dest_items),
        },
        "warnings": [],
    }
    digest = await _persist_proposal_and_progress(
        session,
        trip=trip,
        run=run,
        version=new_version,
        proposal=proposal,
        initial_dest_id=dest_items[0]["destination_id"],
        dest_rows=dest_rows,
    )
    await publish_trip_event(trip.id, "itinerary_version_updated", {"version": new_version, "route_label": proposal["route_label"]})
    return {
        "trip_id": str(trip.id),
        "itinerary_version": new_version,
        "content_hash": digest,
        "route_label": proposal["route_label"],
        "total_days": total_days,
        "destinations": dest_items,
        "intercity_legs": legs,
        "visits_count": len(visits),
        "proposal": proposal,
    }
