"""Modular Chitragupt Tools for Within-City, Multi-Destination, Progress & Live Replanning.

Kept in its own module so ``chitragupt_tools.py`` stays clean and readable.
All tools call the authoritative ``trip_modes`` & ``trip_replanning`` services
directly — zero duplicate planning logic, zero automatic booking cancellations.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.destinations import resolve_destination
from app.db.models.chitragupt import ChitraguptSession
from app.db.models.trip import Trip
from app.db.models.trip_extensions import TripDestination
from app.schemas.chitragupt import ChitraguptUIAction
from app.schemas.planning import (
    ActivityProgressUpdateRequest,
    DestinationStopInput,
    MultiDestinationTripCreateRequest,
    ReplanPreviewRequest,
    UpdateDestinationsRequest,
    WithinCityTripCreateRequest,
)
from app.services.trip_modes import (
    create_multi_destination_trip,
    create_within_city_trip,
    update_multi_destination_stops,
)

_ACTIVE_TRIP_REQUIRED = "Active trip required"
from app.services.trip_replanning import (
    diff_itinerary_versions,
    get_trip_progress_snapshot,
    preview_trip_replan,
    restore_itinerary_version,
    update_activity_progress,
)


class WithinCityArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str = Field(min_length=2, max_length=120)
    departure_date: date | None = None
    return_date: date | None = None
    days: int = Field(default=3, ge=1, le=21)
    travellers: int = Field(default=2, ge=1, le=50)
    budget: float = Field(default=15000, gt=0)
    interests: list[str] = Field(default_factory=lambda: ["Heritage", "Food", "Culture"])
    pinned_places: list[str] = Field(default_factory=list)


class MultiDestArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destinations: list[str] = Field(min_length=2, max_length=15)
    stay_days: list[int] | None = None
    start_date: date | None = None
    travellers: int = Field(default=2, ge=1, le=50)
    total_budget: float = Field(default=35000, gt=0)
    interests: list[str] = Field(default_factory=lambda: ["Heritage", "Nature", "Food"])


class AddDestArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str = Field(min_length=2, max_length=120)
    stay_days: int = Field(default=2, ge=1, le=14)
    after_destination: str | None = None


class RemoveDestArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str = Field(min_length=2, max_length=120)
    extend_destination: str | None = None
    extra_days: int = Field(default=0, ge=0, le=10)


class ReorderDestArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destinations_order: list[str] = Field(min_length=1, max_length=15)


class UpdateDurationArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str = Field(min_length=2, max_length=120)
    stay_days: int = Field(ge=1, le=14)


class EmptyPlatformArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ActivityStatusArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    place_id: str | None = None
    place_name: str | None = None
    day: int = Field(default=1, ge=1, le=60)


class ReplanDaysArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    instruction: str = Field(min_length=2, max_length=500)
    remaining_budget_inr: float | None = Field(default=None, gt=0)
    extend_or_shorten_days: int | None = Field(default=None, ge=-14, le=14)


class ReplanOneDayArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    day: int = Field(ge=1, le=60)
    instruction: str = Field(min_length=2, max_length=500)
    remaining_budget_inr: float | None = Field(default=None, gt=0)


class ReplanDestsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    instruction: str = Field(min_length=2, max_length=500)
    skip_destination: str | None = None
    new_destination: str | None = None
    remaining_budget_inr: float | None = Field(default=None, gt=0)


class CompareVersionsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    from_version: int = Field(default=1, ge=1)
    to_version: int | None = Field(default=None, ge=1)


class RestoreVersionArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    version: int = Field(ge=1)
    reason: str = Field(default="Restored via Chitragupt", max_length=300)


async def _h_create_within_city(args: WithinCityArgs, session: AsyncSession, _trip: Trip | None, _rt: Any, sess: ChitraguptSession):
    dep = args.departure_date or (date.today() + timedelta(days=7))
    ret = args.return_date or (dep + timedelta(days=max(0, args.days - 1)))
    res = await create_within_city_trip(
        session,
        WithinCityTripCreateRequest(
            destination=args.destination,
            departure_date=dep,
            return_date=ret,
            travellers=args.travellers,
            budget=args.budget,
            interests=args.interests,
            pinned_places=args.pinned_places,
        ),
    )
    sess.trip_id = UUID(res["trip_id"])
    return (
        {k: v for k, v in res.items() if k != "proposal"},
        ChitraguptUIAction(
            type="bind_trip",
            trip_id=res["trip_id"],
            trip_access_token=res["trip_access_token"],
            path=f"/trips/{res['trip_id']}/itinerary",
            query_keys=["trip", "trip-itinerary", "trip-progress"],
        ),
        f"Created {res['total_days']}-day Explore One City plan in {res['destination']}",
    )


async def _h_create_multi_dest(args: MultiDestArgs, session: AsyncSession, _trip: Trip | None, _rt: Any, sess: ChitraguptSession):
    start_dt = args.start_date or (date.today() + timedelta(days=10))
    stops = [
        DestinationStopInput(
            destination=name,
            stay_days=(args.stay_days[i] if args.stay_days and i < len(args.stay_days) else 2),
        )
        for i, name in enumerate(args.destinations)
    ]
    res = await create_multi_destination_trip(
        session,
        MultiDestinationTripCreateRequest(
            destinations=stops,
            start_date=start_dt,
            travellers=args.travellers,
            total_budget=args.total_budget,
            interests=args.interests,
        ),
    )
    sess.trip_id = UUID(res["trip_id"])
    return (
        {k: v for k, v in res.items() if k != "proposal"},
        ChitraguptUIAction(
            type="bind_trip",
            trip_id=res["trip_id"],
            trip_access_token=res["trip_access_token"],
            path=f"/trips/{res['trip_id']}/itinerary",
            query_keys=["trip", "trip-itinerary", "trip-progress"],
        ),
        f"Created multi-city journey {res['route_label']} ({res['total_days']} days)",
    )


async def _load_trip_dests(session: AsyncSession, trip: Trip) -> list[DestinationStopInput]:
    rows = (
        await session.scalars(
            select(TripDestination).where(TripDestination.trip_id == trip.id).order_by(TripDestination.sequence_order)
        )
    ).all()
    if rows:
        return [
            DestinationStopInput(
                destination=r.destination_name,
                stay_days=r.stay_days,
                transport_mode_in=r.transport_mode_in,
            )
            for r in rows
        ]
    return [DestinationStopInput(destination=trip.destination, stay_days=max(1, (trip.return_date - trip.departure_date).days + 1))]


async def _h_add_dest(args: AddDestArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    stops = await _load_trip_dests(session, trip)
    new_stop = DestinationStopInput(destination=args.destination, stay_days=args.stay_days)
    if args.after_destination:
        idx = next((i + 1 for i, s in enumerate(stops) if args.after_destination.casefold() in s.destination.casefold()), len(stops))
        stops.insert(idx, new_stop)
    else:
        stops.append(new_stop)
    res = await update_multi_destination_stops(session, trip, UpdateDestinationsRequest(destinations=stops))
    return (
        {"route_label": res["route_label"], "itinerary_version": res["itinerary_version"], "legs_count": len(res["intercity_legs"])},
        ChitraguptUIAction(type="invalidate_queries", path=f"/trips/{trip.id}/itinerary", query_keys=["trip", "trip-itinerary", "trip-progress"]),
        f"Added {args.destination} -> {res['route_label']}",
    )


async def _h_remove_dest(args: RemoveDestArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    stops = await _load_trip_dests(session, trip)
    target_low = args.destination.casefold()
    kept = [s for s in stops if target_low not in s.destination.casefold()]
    if not kept:
        raise ValueError("Cannot remove the only destination in a trip")
    if args.extend_destination and args.extra_days > 0:
        kept = [
            s.model_copy(update={"stay_days": s.stay_days + args.extra_days})
            if args.extend_destination.casefold() in s.destination.casefold()
            else s
            for s in kept
        ]
    res = await update_multi_destination_stops(session, trip, UpdateDestinationsRequest(destinations=kept))
    return (
        {"route_label": res["route_label"], "itinerary_version": res["itinerary_version"]},
        ChitraguptUIAction(type="invalidate_queries", path=f"/trips/{trip.id}/itinerary", query_keys=["trip", "trip-itinerary", "trip-progress"]),
        f"Removed {args.destination} -> {res['route_label']}",
    )


async def _h_reorder_dests(args: ReorderDestArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    cur_stops = await _load_trip_dests(session, trip)
    by_name = {s.destination.casefold(): s for s in cur_stops}
    ordered: list[DestinationStopInput] = []
    for raw in args.destinations_order:
        sp = resolve_destination(raw)
        key = (sp.name if sp else raw).casefold()
        ordered.append(by_name.get(key) or DestinationStopInput(destination=sp.name if sp else raw, stay_days=2))
    res = await update_multi_destination_stops(session, trip, UpdateDestinationsRequest(destinations=ordered))
    return (
        {"route_label": res["route_label"], "itinerary_version": res["itinerary_version"]},
        ChitraguptUIAction(type="invalidate_queries", path=f"/trips/{trip.id}/itinerary", query_keys=["trip", "trip-itinerary", "trip-progress"]),
        f"Reordered journey -> {res['route_label']}",
    )


async def _h_update_duration(args: UpdateDurationArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    stops = await _load_trip_dests(session, trip)
    updated = [
        s.model_copy(update={"stay_days": args.stay_days})
        if args.destination.casefold() in s.destination.casefold()
        else s
        for s in stops
    ]
    res = await update_multi_destination_stops(session, trip, UpdateDestinationsRequest(destinations=updated))
    return (
        {"route_label": res["route_label"], "total_days": res["total_days"], "itinerary_version": res["itinerary_version"]},
        ChitraguptUIAction(type="invalidate_queries", path=f"/trips/{trip.id}/itinerary", query_keys=["trip", "trip-itinerary", "trip-progress"]),
        f"Updated {args.destination} stay to {args.stay_days} day(s)",
    )


async def _h_get_active_trip(_args: EmptyPlatformArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        latest = await session.scalar(select(Trip).order_by(desc(Trip.created_at)).limit(1))
        if latest is None:
            return ({"has_active_trip": False}, ChitraguptUIAction(type="none"), "No active trip found")
        trip = latest
    return (
        {
            "has_active_trip": True,
            "trip_id": str(trip.id),
            "trip_mode": trip.trip_mode,
            "origin": trip.origin,
            "destination": trip.destination,
            "departure_date": trip.departure_date.isoformat(),
            "return_date": trip.return_date.isoformat(),
            "budget_inr": float(trip.budget),
            "current_version": trip.current_itinerary_version,
        },
        ChitraguptUIAction(type="none"),
        f"Active trip: {trip.destination} ({trip.trip_mode})",
    )


async def _h_get_progress(_args: EmptyPlatformArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    snap = await get_trip_progress_snapshot(session, trip)
    return (
        snap,
        ChitraguptUIAction(type="none"),
        f"Progress: Day {snap['current_day']} of {snap['total_days']} ({snap['counts']['completed']} done)",
    )


async def _h_mark_completed(args: ActivityStatusArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    pid = args.place_id or args.place_name or f"day-{args.day}-stop"
    snap = await update_activity_progress(
        session,
        trip,
        pid,
        ActivityProgressUpdateRequest(status="COMPLETED", day=args.day, place_name=args.place_name or pid),
    )
    return (
        {"status": "COMPLETED", "day": args.day, "counts": snap["counts"]},
        ChitraguptUIAction(type="invalidate_queries", query_keys=["trip-progress", "trip-itinerary"]),
        f"Marked {args.place_name or pid} done on Day {args.day}",
    )


async def _h_mark_skipped(args: ActivityStatusArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    pid = args.place_id or args.place_name or f"day-{args.day}-stop"
    snap = await update_activity_progress(
        session,
        trip,
        pid,
        ActivityProgressUpdateRequest(status="SKIPPED", day=args.day, place_name=args.place_name or pid),
    )
    return (
        {"status": "SKIPPED", "day": args.day, "counts": snap["counts"]},
        ChitraguptUIAction(type="invalidate_queries", query_keys=["trip-progress", "trip-itinerary"]),
        f"Skipped {args.place_name or pid} on Day {args.day}",
    )


async def _h_replan_remaining(args: ReplanDaysArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    delta = args.extend_or_shorten_days or 0
    if delta > 0:
        scope = "extend_trip"
    elif delta < 0:
        scope = "shorten_trip"
    else:
        scope = "remaining_days"
    res = await preview_trip_replan(
        session,
        trip,
        ReplanPreviewRequest(
            scope=scope,
            instruction=args.instruction,
            remaining_budget_inr=args.remaining_budget_inr,
            extend_or_shorten_days=args.extend_or_shorten_days,
        ),
    )
    return (
        {k: v for k, v in res.items() if k != "proposed_proposal"},
        ChitraguptUIAction(type="invalidate_queries", path=f"/trips/{trip.id}/itinerary", query_keys=["trip-progress", "trip-itinerary"]),
        f"Prepared remaining-days update ({res['diff_summary']['added_count']} added, {res['diff_summary']['removed_count']} removed)",
    )


async def _h_replan_day(args: ReplanOneDayArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    res = await preview_trip_replan(
        session,
        trip,
        ReplanPreviewRequest(
            scope="selected_day",
            target_day=args.day,
            instruction=args.instruction,
            remaining_budget_inr=args.remaining_budget_inr,
        ),
    )
    return (
        {k: v for k, v in res.items() if k != "proposed_proposal"},
        ChitraguptUIAction(type="highlight_day", day=args.day, path=f"/trips/{trip.id}/itinerary", query_keys=["trip-progress"]),
        f"Prepared Day {args.day} update preview (waiting for your approval)",
    )


async def _h_replan_dests(args: ReplanDestsArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    res = await preview_trip_replan(
        session,
        trip,
        ReplanPreviewRequest(
            scope="remaining_destinations",
            instruction=args.instruction,
            skip_destination=args.skip_destination,
            new_destination=args.new_destination,
            remaining_budget_inr=args.remaining_budget_inr,
        ),
    )
    return (
        {k: v for k, v in res.items() if k != "proposed_proposal"},
        ChitraguptUIAction(type="invalidate_queries", path=f"/trips/{trip.id}/itinerary", query_keys=["trip-progress"]),
        f"Prepared destination change preview ({len(res['booking_conflicts'])} booking warning(s))",
    )


async def _h_compare_versions(args: CompareVersionsArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    to_v = args.to_version or max(1, int(trip.current_itinerary_version or 1))
    from_v = min(args.from_version, max(1, to_v - 1)) if to_v > 1 else args.from_version
    diff = await diff_itinerary_versions(session, trip, from_version=from_v, to_version=to_v)
    return (diff, ChitraguptUIAction(type="none"), f"Compared plan v{from_v} vs v{to_v}")


async def _h_restore_version(args: RestoreVersionArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    res = await restore_itinerary_version(session, trip, target_version=args.version, reason=args.reason)
    return (
        res,
        ChitraguptUIAction(type="invalidate_queries", path=f"/trips/{trip.id}/itinerary", query_keys=["trip", "trip-itinerary", "trip-progress"]),
        f"Restored earlier plan v{args.version} as v{res['new_version']}",
    )


async def _h_calc_remaining_budget(_args: EmptyPlatformArgs, session: AsyncSession, trip: Trip | None, _rt: Any, _sess: ChitraguptSession):
    if trip is None:
        raise ValueError(_ACTIVE_TRIP_REQUIRED)
    snap = await get_trip_progress_snapshot(session, trip)
    total = float(trip.budget)
    days = max(1, int(snap["total_days"]))
    rem_days = max(0, days - max(0, int(snap["current_day"]) - 1))
    est_remaining = round(total * (rem_days / days), 2)
    return (
        {
            "total_budget_inr": total,
            "total_days": days,
            "current_day": snap["current_day"],
            "remaining_days": rem_days,
            "estimated_remaining_budget_inr": est_remaining,
        },
        ChitraguptUIAction(type="none"),
        f"Estimated remaining budget: ₹{int(est_remaining):,} across {rem_days} day(s)",
    )


def get_platform_tool_defs() -> list[dict[str, Any]]:
    """Return specs compatible with chitragupt_tools.ToolSpec registration."""
    return [
        {"name": "create_within_city_trip", "description": "Create a single-city sightseeing trip with NO origin city and zero intercity legs.", "args_model": WithinCityArgs, "requires_trip": False, "requires_confirmation": False, "blocking": False, "handler": _h_create_within_city},
        {"name": "generate_city_itinerary", "description": "Generate a day-wise local itinerary inside one Indian destination (50 destinations supported).", "args_model": WithinCityArgs, "requires_trip": False, "requires_confirmation": False, "blocking": False, "handler": _h_create_within_city},
        {"name": "create_multi_destination_trip", "description": "Create one unified sequential multi-city journey (Destination N-1 connects to N).", "args_model": MultiDestArgs, "requires_trip": False, "requires_confirmation": False, "blocking": False, "handler": _h_create_multi_dest},
        {"name": "add_destination_to_trip", "description": "Add a destination to the active multi-city journey and recalculate affected legs & budgets.", "args_model": AddDestArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_add_dest},
        {"name": "remove_destination_from_trip", "description": "Remove a destination from the active journey (optionally extending another stop) and recalculate legs.", "args_model": RemoveDestArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_remove_dest},
        {"name": "reorder_trip_destinations", "description": "Reorder destinations in the active multi-city trip and recalculate consecutive legs.", "args_model": ReorderDestArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_reorder_dests},
        {"name": "update_destination_duration", "description": "Change the number of days spent in a destination and recalculate schedules & dates.", "args_model": UpdateDurationArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_update_duration},
        {"name": "get_active_trip", "description": "Retrieve the active trip details including planning mode and version.", "args_model": EmptyPlatformArgs, "requires_trip": False, "requires_confirmation": False, "blocking": False, "handler": _h_get_active_trip},
        {"name": "get_trip_progress", "description": "Retrieve day-by-day and activity progress for the active trip.", "args_model": EmptyPlatformArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_get_progress},
        {"name": "mark_activity_completed", "description": "Manually mark a stop as completed for the active trip.", "args_model": ActivityStatusArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_mark_completed},
        {"name": "mark_activity_skipped", "description": "Manually mark a stop as skipped for the active trip.", "args_model": ActivityStatusArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_mark_skipped},
        {"name": "replan_remaining_days", "description": "Preview an updated plan for all remaining days (or extend/shorten trip), preserving completed/in-progress/booked stops.", "args_model": ReplanDaysArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_replan_remaining},
        {"name": "replan_selected_day", "description": "Preview an updated plan for one specific future day without altering other days.", "args_model": ReplanOneDayArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_replan_day},
        {"name": "replan_remaining_destinations", "description": "Preview skipping or replacing a remaining destination in a multi-city trip with booking conflict warnings.", "args_model": ReplanDestsArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_replan_dests},
        {"name": "compare_itinerary_versions", "description": "Compare two saved itinerary versions (added, removed, rescheduled stops & budget delta).", "args_model": CompareVersionsArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_compare_versions},
        {"name": "restore_itinerary_version", "description": "Restore an earlier approved plan version as a new auditable version.", "args_model": RestoreVersionArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_restore_version},
        {"name": "calculate_remaining_trip_budget", "description": "Calculate remaining budget across upcoming days of the active trip.", "args_model": EmptyPlatformArgs, "requires_trip": True, "requires_confirmation": False, "blocking": False, "handler": _h_calc_remaining_budget},
    ]
