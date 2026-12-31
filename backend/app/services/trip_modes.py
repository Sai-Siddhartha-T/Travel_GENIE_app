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

from app.agents.langchain_tools import get_langchain_planning_tools
from app.agents.specialists import (
    AttractionSummary,
    DestinationResearchContext,
    SpecialistRequest,
    run_bounded_specialist,
)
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
from app.schemas.attraction import Attraction
from app.schemas.optimization import AvailableDay, OptimizationRequest, Selection
from app.schemas.planning import (
    DestinationStopInput,
    MultiDestinationTripCreateRequest,
    UpdateDestinationsRequest,
    WithinCityTripCreateRequest,
)
from app.schemas.route import Point, Route
from app.schemas.travel import TravelRequest
from app.services.optimization import optimize_itinerary
from app.services.trip_events import publish_trip_event
from app.tools.attraction_server import get_attraction_provider, get_routes_provider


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
                key=lambda x, c=cur: haversine_km(c["latitude"], c["longitude"], x["latitude"], x["longitude"]),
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
        stable_visit_id = f"{dest.id}:{stop['place_id']}:d{day_number}:i{i}"
        visits.append(
            {
                "visit_id": stable_visit_id,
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


def _selection_priority(is_pin: bool, category: str, interest_low: set[str]) -> int:
    if is_pin:
        return 10
    if category.casefold() in interest_low:
        return 6
    return 3


def _slot_label_for_hour(hour: int) -> str:
    if hour < 12:
        return "Morning"
    if hour < 16:
        return "Afternoon"
    return "Evening"


def _prepare_ortools_pool(
    dest: DestinationSpec,
    *,
    pinned_names: list[str],
    candidate_stops: list[dict[str, Any]] | None,
    interests: list[str],
    stay_days: int,
) -> list[dict[str, Any]]:
    pool = list(candidate_stops) if candidate_stops else get_landmarks_for_destination(dest.id)
    interest_low = {i.casefold() for i in interests}
    pinned_set = {p.strip().casefold() for p in pinned_names if p.strip()}
    known_low = {str(o["name"]).casefold() for o in pool}
    for pname in pinned_names:
        clean = pname.strip()
        if not clean or clean.casefold() in known_low:
            continue
        pool.insert(
            0,
            {
                "place_id": f"pinned-{dest.id}-{abs(hash(clean)) % 99999}",
                "name": clean,
                "category": "Pinned",
                "latitude": dest.latitude,
                "longitude": dest.longitude,
                "rating": 5.0,
                "opening_hours_status": "not_verified",
                "source": "user_provided",
                "visit_duration_minutes": 75,
                "city": dest.name,
                "destination_id": dest.id,
            },
        )
        known_low.add(clean.casefold())
    if not pool:
        return []
    pool.sort(
        key=lambda x: (
            0 if str(x["name"]).casefold() in pinned_set else 1,
            0 if str(x.get("category") or "").casefold() in interest_low else 1,
            -float(x.get("rating") or 4.0),
        )
    )
    return pool[: min(len(pool), max(6, stay_days * 3))]


def _build_ortools_selections(
    dest: DestinationSpec,
    selected_pool: list[dict[str, Any]],
    *,
    starting_day_number: int,
    interests: list[str],
    pinned_names: list[str],
) -> tuple[list[Selection], list[str], dict[str, dict[str, Any]]]:
    interest_low = {i.casefold() for i in interests}
    pinned_set = {p.strip().casefold() for p in pinned_names if p.strip()}
    selections: list[Selection] = []
    seen_ids: set[str] = set()
    mandated_ids: list[str] = []
    stop_meta: dict[str, dict[str, Any]] = {}
    for raw in selected_pool:
        pid = f"{raw['place_id']}-seg{starting_day_number}"
        if pid in seen_ids:
            continue
        seen_ids.add(pid)
        is_pin = str(raw["name"]).casefold() in pinned_set
        dur = max(30, min(180, int(raw.get("visit_duration_minutes") or 75)))
        category = str(raw.get("category") or "Sightseeing")
        attr = Attraction(
            place_id=pid,
            name=str(raw["name"]),
            latitude=float(raw["latitude"]),
            longitude=float(raw["longitude"]),
            category=category,
            opening_hours_status="not_verified",
            source=str(raw.get("source") or "curated_city_catalog"),
            visit_duration_minutes=dur,
            city=dest.name,
            country="IN",
            rating=float(raw["rating"]) if raw.get("rating") is not None else None,
        )
        selections.append(
            Selection(
                attraction=attr,
                confirmed_country="IN",
                visit_minutes=dur,
                admission_paise=0,
                priority=_selection_priority(is_pin, category, interest_low),
                pinned_day=1 if is_pin else None,
            )
        )
        stop_meta[pid] = {**raw, "is_pinned": is_pin}
        if is_pin:
            mandated_ids.append(pid)
    return selections, mandated_ids, stop_meta


def _build_pairwise_routes(
    selections: list[Selection],
    *,
    travel_mode: str,
    live_routes: dict[tuple[str, str], Route] | None,
    now: datetime,
) -> list[Route]:
    routes_in: list[Route] = []
    for a in selections:
        for b in selections:
            if a.attraction.place_id == b.attraction.place_id:
                continue
            key = (a.attraction.name.casefold(), b.attraction.name.casefold())
            if live_routes and key in live_routes:
                routes_in.append(live_routes[key])
                continue
            km = max(0.4, haversine_km(a.attraction.latitude, a.attraction.longitude, b.attraction.latitude, b.attraction.longitude) * 1.25)
            secs = max(300.0, (km / 24.0) * 3600.0)
            routes_in.append(
                Route(
                    origin=Point(latitude=a.attraction.latitude, longitude=a.attraction.longitude),
                    destination=Point(latitude=b.attraction.latitude, longitude=b.attraction.longitude),
                    travel_mode=travel_mode,  # type: ignore[arg-type]
                    distance_meters=int(round(km * 1000)),
                    duration_seconds=round(secs, 1),
                    route_status="available",
                    source="haversine_city_estimate",
                    retrieved_at=now,
                )
            )
    return routes_in


def _serialize_day_visits(
    dest: DestinationSpec,
    d_obj: Any,
    g_day: int,
    stop_meta: dict[str, dict[str, Any]],
    solver_optimality: str,
) -> list[dict[str, Any]]:
    visits: list[dict[str, Any]] = []
    for v_idx, sv in enumerate(d_obj.visits):
        meta = stop_meta.get(sv.place_id, {})
        base_pid = str(meta.get("place_id", sv.place_id))
        visits.append(
            {
                "visit_id": f"{dest.id}:{base_pid}:d{g_day}:i{v_idx}",
                "day": g_day,
                "slot": _slot_label_for_hour(sv.arrival.hour),
                "place_id": sv.place_id,
                "base_place_id": base_pid,
                "name": sv.name,
                "category": str(meta.get("category") or "Sightseeing"),
                "destination_id": dest.id,
                "destination_name": dest.name,
                "latitude": float(meta.get("latitude") or dest.latitude),
                "longitude": float(meta.get("longitude") or dest.longitude),
                "arrival": sv.arrival.isoformat(),
                "departure": sv.departure.isoformat(),
                "start_time": sv.arrival.strftime("%H:%M"),
                "end_time": sv.departure.strftime("%H:%M"),
                "visit_minutes": int(sv.visit_minutes),
                "duration_minutes": int(sv.visit_minutes),
                "estimated_cost": "0",
                "opening_hours_status": str(meta.get("opening_hours_status") or "not_verified"),
                "source": str(meta.get("source") or "curated_city_catalog"),
                "is_pinned": bool(meta.get("is_pinned")),
                "status": "NOT_STARTED",
                "optimizer": f"ortools_cpsat:{solver_optimality}",
            }
        )
    return visits


def _serialize_day_legs(d_obj: Any, g_day: int) -> list[dict[str, Any]]:
    legs: list[dict[str, Any]] = []
    for l_idx, leg in enumerate(d_obj.legs):
        if l_idx + 1 >= len(d_obj.visits):
            continue
        orig_sv = d_obj.visits[l_idx]
        dest_sv = d_obj.visits[l_idx + 1]
        legs.append(
            {
                "day": g_day,
                "origin_place_id": orig_sv.place_id,
                "destination_place_id": dest_sv.place_id,
                "origin": {"latitude": leg.origin.latitude, "longitude": leg.origin.longitude},
                "destination": {"latitude": leg.destination.latitude, "longitude": leg.destination.longitude},
                "distance_meters": int(leg.distance_meters or 0),
                "distance_km": round(float(leg.distance_meters or 0) / 1000.0, 2),
                "duration_seconds": int(round(float(leg.duration_seconds or 0))),
                "duration_min": max(5, int(round(float(leg.duration_seconds or 0) / 60.0))),
                "travel_mode": leg.travel_mode,
                "route_status": leg.route_status,
                "source": leg.source,
                "geometry": leg.geometry,
            }
        )
    return legs


def _serialize_ortools_result(
    dest: DestinationSpec,
    res: Any,
    *,
    starting_day_number: int,
    stop_meta: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    out_visits: list[dict[str, Any]] = []
    out_routes: list[dict[str, Any]] = []
    for d_obj in res.days:
        g_day = starting_day_number + d_obj.day_number - 1
        out_visits.extend(_serialize_day_visits(dest, d_obj, g_day, stop_meta, res.solver_optimality))
        out_routes.extend(_serialize_day_legs(d_obj, g_day))
    return out_visits, out_routes


def _fallback_nearest_neighbor(
    dest: DestinationSpec,
    *,
    start_date: date,
    stay_days: int,
    starting_day_number: int,
    interests: list[str],
    pinned_names: list[str],
    travel_mode: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    fb_visits: list[dict[str, Any]] = []
    fb_routes: list[dict[str, Any]] = []
    for d in range(stay_days):
        dv, dr = _build_local_day_schedule(
            dest,
            day_number=starting_day_number + d,
            day_date=start_date + timedelta(days=d),
            interests=interests,
            pinned_names=pinned_names if d == 0 else [],
            start_idx=d * 3,
            travel_mode=travel_mode,
        )
        fb_visits.extend(dv)
        fb_routes.extend(dr)
    return fb_visits, fb_routes, "nearest_neighbor_fallback"


def _optimize_with_ortools(
    dest: DestinationSpec,
    *,
    start_date: date,
    stay_days: int,
    starting_day_number: int,
    interests: list[str],
    pinned_names: list[str],
    budget_inr: float,
    travellers: int,
    travel_mode: str = "DRIVE",
    candidate_stops: list[dict[str, Any]] | None = None,
    live_routes: dict[tuple[str, str], Route] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    """Run the existing deterministic OR-Tools CP-SAT solver for a destination segment."""
    selected_pool = _prepare_ortools_pool(
        dest, pinned_names=pinned_names, candidate_stops=candidate_stops,
        interests=interests, stay_days=stay_days,
    )
    if not selected_pool:
        return [], [], "no_candidates"

    t_mode = travel_mode if travel_mode in ("DRIVE", "WALK", "BICYCLE", "TWO_WHEELER", "TRANSIT") else "DRIVE"
    selections, mandated_ids, stop_meta = _build_ortools_selections(
        dest, selected_pool, starting_day_number=starting_day_number,
        interests=interests, pinned_names=pinned_names,
    )
    routes_in = _build_pairwise_routes(
        selections, travel_mode=t_mode, live_routes=live_routes, now=_utcnow(),
    )
    end_date = start_date + timedelta(days=max(0, stay_days - 1))
    try:
        opt_req = OptimizationRequest(
            trip=TravelRequest(
                origin=dest.name,
                destination=dest.name,
                departure_date=start_date,
                return_date=end_date,
                travellers=max(1, travellers),
                interests=list(interests),
                budget=max(1000.0, float(budget_inr)),
                currency="INR",
                travel_mode=t_mode,  # type: ignore[arg-type]
            ),
            selected=selections,
            days=[AvailableDay(date=start_date + timedelta(days=i), start=540, end=1200) for i in range(stay_days)],
            routes=routes_in,
            travel_mode=t_mode,  # type: ignore[arg-type]
            max_daily_travel_minutes=240,
            default_visit_minutes=75,
            allow_exclusions=True,
            mandated_place_ids=mandated_ids,
            transition_buffer_minutes=20,
            return_to_hotel_on_checkout=False,
        )
        res = optimize_itinerary(opt_req)
        if res.solver_optimality in ("optimal", "feasible") and any(d.visits for d in res.days):
            out_visits, out_routes = _serialize_ortools_result(
                dest, res, starting_day_number=starting_day_number, stop_meta=stop_meta,
            )
            return out_visits, out_routes, f"ortools_cpsat:{res.solver_optimality}"
    except Exception:
        pass

    return _fallback_nearest_neighbor(
        dest, start_date=start_date, stay_days=stay_days, starting_day_number=starting_day_number,
        interests=interests, pinned_names=pinned_names, travel_mode=travel_mode,
    )


async def _fetch_live_attraction_stops(
    dest: DestinationSpec,
    interests: list[str],
) -> tuple[list[dict[str, Any]], str]:
    if settings.attraction_provider in ("mock", ""):
        return get_landmarks_for_destination(dest.id), "curated_city_catalog"
    try:
        prov = get_attraction_provider()
        res = await prov.search(dest.name, list(interests) or ["Heritage"], None, None, None)
        stops = [
            {
                "place_id": a.place_id,
                "name": a.name,
                "category": a.category,
                "latitude": a.latitude,
                "longitude": a.longitude,
                "rating": a.rating,
                "opening_hours_status": a.opening_hours_status,
                "source": a.source,
                "visit_duration_minutes": a.visit_duration_minutes or 75,
                "city": dest.name,
                "destination_id": dest.id,
            }
            for a in (getattr(res, "attractions", []) or [])[:12]
        ]
        if stops:
            return stops, stops[0]["source"]
    except Exception:
        pass
    return get_landmarks_for_destination(dest.id), "curated_city_catalog"


async def _fetch_live_route_matrix(
    stops: list[dict[str, Any]],
    travel_mode: str,
) -> dict[tuple[str, str], Route]:
    has_ors = settings.routes_provider == "ors" or bool(
        settings.ors_api_key and settings.ors_api_key.get_secret_value().strip() and settings.routes_provider != "mock"
    )
    if not has_ors or len(stops) < 2:
        return {}
    try:
        from app.schemas.route import MatrixInput
        pts = [Point(latitude=float(s["latitude"]), longitude=float(s["longitude"])) for s in stops[:6]]
        rprov = get_routes_provider()
        t_mode = travel_mode if travel_mode in ("DRIVE", "WALK", "BICYCLE") else "DRIVE"
        mat = await rprov.matrix(MatrixInput(origins=pts, destinations=pts, travel_mode=t_mode))  # type: ignore[arg-type]
        return {
            (str(stops[i]["name"]).casefold(), str(stops[j]["name"]).casefold()): rt
            for i, row in enumerate(mat.rows)
            for j, rt in enumerate(row)
            if i != j and rt.route_status == "available"
        }
    except Exception:
        return {}


async def _discover_live_attractions_and_routes(
    dest: DestinationSpec,
    *,
    interests: list[str],
    travel_mode: str = "DRIVE",
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], Route], str]:
    """Use configured live .env providers (SerpAPI/Google Places & ORS) with safe curated fallback."""
    if settings.environment.strip().lower() == "test":
        return get_landmarks_for_destination(dest.id), {}, "curated_city_catalog"
    stops, discovery_source = await _fetch_live_attraction_stops(dest, interests)
    live_routes = await _fetch_live_route_matrix(stops, travel_mode)
    return stops, live_routes, discovery_source


async def _run_destination_specialist_safe(
    trip_id: UUID,
    dest_name: str,
    interests: list[str],
    visits: list[dict[str, Any]],
) -> dict[str, Any]:
    """Invoke bounded AutoGen DestinationResearch specialist safely."""
    try:
        summaries = [
            AttractionSummary(
                name=str(v.get("name")),
                category=str(v.get("category") or "Sightseeing"),
                source=str(v.get("source") or "curated_city_catalog"),
            )
            for v in visits[:8]
        ]
        sreq = SpecialistRequest(
            trip_id=trip_id,
            specialist="destination_research",
            user_question=f"Summarize highlights and pacing tips for {dest_name} ({', '.join(interests[:3]) or 'general'}).",
            context=DestinationResearchContext(
                trip_id=trip_id,
                destination=dest_name,
                interests=list(interests),
                attractions=summaries,
            ),
            timeout_seconds=12.0,
        )
        res = await run_bounded_specialist(sreq)
        return res.model_dump(mode="json") if hasattr(res, "model_dump") else {"status": "completed"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "degraded", "note": str(exc)[:120]}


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


def _parse_visit_start_time(raw_time: Any) -> time | None:
    if not raw_time:
        return None
    try:
        parts = str(raw_time).split(":")
        return time(int(parts[0]), int(parts[1]))
    except Exception:
        return None


async def _upsert_trip_progress_row(
    session: AsyncSession,
    trip: Trip,
    *,
    version: int,
    initial_dest_id: str | None,
) -> None:
    prog = await session.scalar(select(TripProgress).where(TripProgress.trip_id == trip.id))
    if prog is None:
        session.add(
            TripProgress(
                trip_id=trip.id,
                status="NOT_STARTED",
                current_day=1,
                current_destination_id=initial_dest_id,
                current_version=version,
                last_approved_version=trip.last_approved_version,
            )
        )
        return
    prog.current_version = version
    if initial_dest_id:
        prog.current_destination_id = initial_dest_id
    prog.updated_at = _utcnow()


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
        session.add(
            PlannedVisit(
                workflow_id=run.workflow_id,
                version=version,
                day=int(v["day"]),
                place_id=str(v["place_id"])[:128],
                start_time=_parse_visit_start_time(v.get("start_time")),
                duration_minutes=int(v.get("duration_minutes") or 60),
                estimated_cost=Decimal(str(v.get("estimated_cost") or 0)),
            )
        )
        session.add(
            ActivityProgress(
                trip_id=trip.id,
                itinerary_version=version,
                day=int(v["day"]),
                visit_id=str(v["visit_id"])[:128] if v.get("visit_id") else None,
                place_id=str(v["place_id"])[:128],
                place_name=str(v.get("name") or v["place_id"])[:255],
                status=str(v.get("status") or "NOT_STARTED"),
                is_pinned=bool(v.get("is_pinned")),
            )
        )

    await _upsert_trip_progress_row(session, trip, version=version, initial_dest_id=initial_dest_id)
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
    candidate_stops, live_routes, discovery_source = await _discover_live_attractions_and_routes(
        spec,
        interests=req.interests,
        travel_mode=req.local_transport_preference or "DRIVE",
    )
    # Invoke LangChain-Core StructuredTool validation on canonical destination
    lc_tools = {t.name: t for t in get_langchain_planning_tools()}
    lc_lookup = lc_tools["lookup_indian_destination"].invoke({"query": spec.name})
    visits, routes, optimizer_status = _optimize_with_ortools(
        spec,
        start_date=req.departure_date,
        stay_days=total_days,
        starting_day_number=1,
        interests=req.interests,
        pinned_names=req.pinned_places,
        budget_inr=req.budget,
        travellers=req.travellers,
        travel_mode=req.local_transport_preference or "DRIVE",
        candidate_stops=candidate_stops,
        live_routes=live_routes,
    )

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
    publish_trip_event(trip.id, "trip_planning_started", {"mode": "within_city", "destination": spec.name})
    publish_trip_event(
        trip.id,
        "destination_search_completed",
        {"destination": spec.name, "candidates": len(candidate_stops), "source": discovery_source},
    )
    publish_trip_event(
        trip.id,
        "itinerary_generation_progress",
        {"stage": "schedule_optimized", "optimizer": optimizer_status, "stops": len(visits)},
    )
    specialist_summary = (
        await _run_destination_specialist_safe(trip.id, spec.name, req.interests, visits)
        if settings.environment.strip().lower() != "test"
        else {"status": "skipped_in_test"}
    )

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
        "discovery_source": discovery_source,
        "optimizer_status": optimizer_status,
        "langchain_lookup_verified": bool(lc_lookup.get("found")),
        "specialist_summary": specialist_summary,
        "warnings": [] if optimizer_status.startswith("ortools_cpsat") else ["Used fallback route ordering because schedule constraints were tight."],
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
    publish_trip_event(trip.id, "itinerary_version_updated", {"version": 1, "mode": "within_city"})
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


def _intercity_verification_label(unknown_legs: int, has_live_leg: bool) -> str:
    if unknown_legs > 0:
        return "unknown"
    if has_live_leg:
        return "live_quote"
    return "catalog_estimate"


def _compute_multi_city_budget_ledger(
    dest_items: list[dict[str, Any]],
    legs: list[dict[str, Any]],
    total_budget: float,
) -> dict[str, Any]:
    """Compute honest budget summary & ledger with nights=max(0, stay_days-1) and unknown fares=None."""
    known_leg_fares = [int(leg["total_fare_inr"]) for leg in legs if leg.get("total_fare_inr") is not None]
    unknown_legs = len(legs) - len(known_leg_fares)
    intercity_total: int | None = sum(known_leg_fares) if (unknown_legs == 0 and (known_leg_fares or not legs)) else None
    hotel_total = sum(
        int((d.get("hotel") or {}).get("nightly_inr") or 0) * max(0, int(d.get("hotel_nights", max(0, int(d["stay_days"]) - 1))))
        for d in dest_items
    )
    has_live_hotel = any(bool((d.get("hotel") or {}).get("is_live_quote")) for d in dest_items)
    has_live_leg = any(bool(l.get("is_live_quote")) for l in legs)
    allocated_sum = round(sum(float(d["allocated_budget_inr"]) for d in dest_items), 2)
    remaining_for_rest = max(0.0, total_budget - (hotel_total + sum(known_leg_fares)))
    local_transport_est = round(remaining_for_rest * 0.20, 2)
    food_est = round(remaining_for_rest * 0.40, 2)
    attractions_est = round(remaining_for_rest * 0.20, 2)
    contingency_est = round(max(0.0, remaining_for_rest - local_transport_est - food_est - attractions_est), 2)

    return {
        "total_budget_inr": round(total_budget, 2),
        "allocated_sum_inr": allocated_sum,
        "estimated_intercity_inr": intercity_total,
        "known_intercity_subtotal_inr": sum(known_leg_fares),
        "unknown_fare_legs_count": unknown_legs,
        "estimated_hotel_inr": hotel_total,
        "budget_completeness": "partial" if unknown_legs > 0 else "complete",
        "budget_ledger": [
            {"category": "hotels", "amount_inr": hotel_total, "verification": "live_quote" if has_live_hotel else "catalog_estimate"},
            {"category": "intercity_transport", "amount_inr": intercity_total, "verification": _intercity_verification_label(unknown_legs, has_live_leg)},
            {"category": "local_transport", "amount_inr": local_transport_est, "verification": "estimate"},
            {"category": "attractions", "amount_inr": attractions_est, "verification": "estimate"},
            {"category": "food", "amount_inr": food_est, "verification": "estimate"},
            {"category": "contingency", "amount_inr": contingency_est, "verification": "user_defined"},
        ],
    }


def _resolve_and_validate_stops(
    stops: list[DestinationStopInput],
    total_budget: float,
) -> tuple[list[DestinationSpec], float]:
    if len(stops) > settings.max_multi_destinations:
        raise ValueError(f"At most {settings.max_multi_destinations} destinations are allowed per journey.")
    explicit_sum = sum(float(s.allocated_budget) for s in stops if s.allocated_budget is not None)
    if explicit_sum > total_budget + 0.01:
        raise ValueError(
            f"Explicit destination budgets (₹{explicit_sum:,.0f}) exceed total trip budget (₹{total_budget:,.0f})."
        )
    resolved_specs: list[DestinationSpec] = []
    for st in stops:
        sp = resolve_destination(st.destination)
        if sp is None:
            raise ValueError(f"Unsupported destination: {st.destination}")
        resolved_specs.append(sp)
    return resolved_specs, explicit_sum


def _assemble_multi_destination_plan(
    stops: list[DestinationStopInput],
    *,
    start_date: date,
    travellers: int,
    total_budget: float,
    interests: list[str],
    starting_day_number: int = 1,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], date]:
    """Build strictly sequential N-leg plan: Destination N-1 is ALWAYS origin of Destination N."""
    resolved_specs, explicit_sum = _resolve_and_validate_stops(stops, total_budget)
    total_days = sum(max(1, int(s.stay_days)) for s in stops)
    unallocated_days = sum(max(1, int(s.stay_days)) for s in stops if s.allocated_budget is None)
    per_day_budget = max(0.0, total_budget - explicit_sum) / max(1, unallocated_days) if unallocated_days > 0 else 0.0

    cursor_date = start_date
    dest_items: list[dict[str, Any]] = []
    legs: list[dict[str, Any]] = []
    visits: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []
    global_day = starting_day_number

    for idx, (st, sp) in enumerate(zip(stops, resolved_specs)):
        stay_days = max(1, int(st.stay_days))
        hotel_nights = max(0, stay_days - 1)
        arr_date = cursor_date
        dep_date = arr_date + timedelta(days=stay_days - 1)
        alloc = round(float(st.allocated_budget) if st.allocated_budget is not None else per_day_budget * stay_days, 2)

        leg_in: dict[str, Any] = {}
        from_name: str | None = None
        if idx > 0:
            prev_sp = resolved_specs[idx - 1]
            from_name = prev_sp.name
            leg_in = _safe_catalog_transport(prev_sp, sp, travellers=travellers, preferred_mode=st.transport_mode_in)
            leg_in["sequence_order"] = idx
            leg_in["travel_date"] = arr_date.isoformat()
            legs.append(leg_in)

        max_nightly = max(1000, int((alloc * 0.4) / max(1, hotel_nights or 1)))
        hotel_info = _safe_catalog_hotel(sp, max_nightly_inr=max_nightly)
        dv, dr, seg_opt = _optimize_with_ortools(
            sp, start_date=arr_date, stay_days=stay_days, starting_day_number=global_day,
            interests=interests, pinned_names=st.pinned_places, budget_inr=alloc, travellers=travellers,
        )
        visits.extend(dv)
        routes.extend(dr)
        global_day += stay_days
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
                "check_in_date": arr_date.isoformat(),
                "check_out_date": dep_date.isoformat(),
                "stay_days": stay_days,
                "hotel_nights": hotel_nights,
                "allocated_budget_inr": alloc,
                "transport_from_name": from_name,
                "transport_mode_in": leg_in.get("selected_mode") if leg_in else None,
                "transport_in": leg_in,
                "hotel": hotel_info,
                "food_highlights": _safe_food_picks(sp),
                "local_stops": [v["name"] for v in dv],
                "optimizer_status": seg_opt,
                "check_in_out_note": f"Check-in ~14:00 on {arr_date.isoformat()} • Check-out ~11:00 on {dep_date.isoformat()} ({hotel_nights} night(s))",
                "transfer_buffer_minutes": 90 if idx > 0 else 0,
            }
        )
        cursor_date = dep_date + timedelta(days=1)

    return dest_items, legs, visits, routes, start_date + timedelta(days=max(0, total_days - 1))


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
    publish_trip_event(
        trip.id,
        "trip_planning_started",
        {"mode": "multi_destination", "route": " -> ".join(d["destination_name"] for d in dest_items)},
    )
    lc_tools = {t.name: t for t in get_langchain_planning_tools()}
    lc_journey = lc_tools["validate_sequential_journey"].invoke(
        {"destinations": [d["destination_name"] for d in dest_items]}
    )
    publish_trip_event(
        trip.id,
        "destination_search_completed",
        {"destinations_count": len(dest_items), "legs_count": len(legs), "valid": bool(lc_journey.get("valid"))},
    )
    publish_trip_event(
        trip.id,
        "itinerary_generation_progress",
        {"stage": "multi_city_optimized", "stops": len(visits)},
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

    budget_summary = _compute_multi_city_budget_ledger(dest_items, legs, req.total_budget)
    route_sources = {str(r.get("source") or "haversine_city_estimate") for r in routes}

    proposal = {
        "trip_mode": "multi_destination",
        "origin": first_dest["destination_name"],
        "destination": last_dest["destination_name"],
        "route_label": " → ".join(d["destination_name"] for d in dest_items),
        "destinations": dest_items,
        "intercity_legs": legs,
        "visits": visits,
        "routes": routes,
        "route_provenance": sorted(route_sources) if route_sources else ["none"],
        "hotel": first_dest["hotel"],
        "total_days": total_days,
        "budget_summary": budget_summary,
        "warnings": (
            [f"{budget_summary['unknown_fare_legs_count']} intercity leg(s) lack verified fares — total intercity cost is marked unknown."]
            if budget_summary["unknown_fare_legs_count"] > 0
            else []
        ),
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
    publish_trip_event(trip.id, "itinerary_version_updated", {"version": 1, "mode": "multi_destination"})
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


async def _collect_pinned_by_destination(
    session: AsyncSession,
    trip_id: UUID,
    run: WorkflowRun,
) -> dict[str, list[str]]:
    cur_ver = max(1, int(run.itinerary_version or 1))
    pinned_rows = (
        await session.scalars(
            select(ActivityProgress).where(
                ActivityProgress.trip_id == trip_id,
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
    dest_lookup = {
        str(v.get("place_id")): str(v.get("destination_id") or "")
        for v in (((cur_iv.proposal or {}).get("visits") or []) if cur_iv else [])
    }
    pinned_by_dest: dict[str, list[str]] = {}
    for p in pinned_rows:
        did = dest_lookup.get(p.place_id, "")
        if did:
            pinned_by_dest.setdefault(did, []).append(p.place_name)
    return pinned_by_dest


def _merge_pinned_into_stops(
    req_stops: list[DestinationStopInput],
    pinned_by_dest: dict[str, list[str]],
) -> list[DestinationStopInput]:
    merged_stops: list[DestinationStopInput] = []
    for st in req_stops:
        sp = resolve_destination(st.destination)
        merged_pins = list(st.pinned_places)
        if sp and sp.id in pinned_by_dest:
            merged_pins.extend(nm for nm in pinned_by_dest[sp.id] if nm not in merged_pins)
        merged_stops.append(st.model_copy(update={"pinned_places": merged_pins}))
    return merged_stops


def _build_trip_destination_rows(trip_id: UUID, dest_items: list[dict[str, Any]]) -> list[TripDestination]:
    return [
        TripDestination(
            id=uuid4(),
            trip_id=trip_id,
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


async def update_multi_destination_stops(
    session: AsyncSession,
    trip: Trip,
    req: UpdateDestinationsRequest,
) -> dict[str, Any]:
    """Add/remove/reorder/change durations & recalculate all sequential legs & budgets."""
    run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))
    if run is None:
        raise ValueError("Trip workflow not found")

    pinned_by_dest = await _collect_pinned_by_destination(session, trip.id, run) if req.preserve_pinned else {}
    stops = _merge_pinned_into_stops(req.destinations, pinned_by_dest)

    start_dt = req.start_date or trip.departure_date
    total_budget = float(req.total_budget) if req.total_budget is not None else float(trip.budget)
    dest_items, legs, visits, routes, end_date = _assemble_multi_destination_plan(
        stops, start_date=start_dt, travellers=trip.travellers,
        total_budget=total_budget, interests=list(trip.interests or []),
    )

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
    upd_budget_summary = _compute_multi_city_budget_ledger(dest_items, legs, total_budget)
    upd_route_sources = {str(r.get("source") or "haversine_city_estimate") for r in routes}
    proposal = {
        "trip_mode": trip.trip_mode,
        "origin": trip.origin,
        "destination": trip.destination,
        "route_label": " → ".join(d["destination_name"] for d in dest_items),
        "destinations": dest_items,
        "intercity_legs": legs,
        "visits": visits,
        "routes": routes,
        "route_provenance": sorted(upd_route_sources) if upd_route_sources else ["none"],
        "hotel": dest_items[0]["hotel"],
        "total_days": total_days,
        "budget_summary": upd_budget_summary,
        "warnings": (
            [f"{upd_budget_summary['unknown_fare_legs_count']} intercity leg(s) lack verified fares — total intercity cost is marked unknown."]
            if upd_budget_summary["unknown_fare_legs_count"] > 0
            else []
        ),
    }
    digest = await _persist_proposal_and_progress(
        session, trip=trip, run=run, version=new_version, proposal=proposal,
        initial_dest_id=dest_items[0]["destination_id"],
        dest_rows=_build_trip_destination_rows(trip.id, dest_items),
    )
    publish_trip_event(trip.id, "itinerary_version_updated", {"version": new_version, "route_label": proposal["route_label"]})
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
