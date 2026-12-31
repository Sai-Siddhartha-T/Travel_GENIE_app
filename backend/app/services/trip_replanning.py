"""Active-Trip Progress Tracking, Versioned Live Replanning & Booking Conflict Protection.

Enforces every mandatory safety invariant:
1. Never infers completion from clock time — manual/permitted updates only.
2. Completed days and activities are immutable historical records.
3. In-progress activities are never cancelled automatically.
4. Confirmed/authorized bookings are hard constraints; conflicting changes raise explicit warnings.
5. Pinned activities are preserved unless explicitly removed.
6. Replanning ALWAYS previews first (awaiting_approval) and commits as a NEW immutable version on the SAME trip.
7. Full version comparison & auditable rollback (restoring creates v+1).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.destinations import resolve_destination
from app.db.models.booking import BookingProposal, BookingRecord
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.planned_visit import PlannedVisit
from app.db.models.trip import Trip
from app.db.models.trip_extensions import (
    ActivityProgress,
    ReplanningChange,
    ReplanningRequest,
    TripDestination,
    TripProgress,
)
from app.db.models.workflow_run import WorkflowRun
from app.schemas.planning import (
    ActivityProgressUpdateRequest,
    DestinationStopInput,
    ReplanPreviewRequest,
    TripProgressUpdateRequest,
)
from app.services.trip_events import publish_trip_event
from app.services.trip_modes import (
    _assemble_multi_destination_plan,
    _build_local_day_schedule,
    _optimize_with_ortools,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _content_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()


async def _get_latest_run_and_version(session: AsyncSession, trip: Trip) -> tuple[WorkflowRun, ItineraryVersion | None]:
    run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))
    if run is None:
        raise ValueError("Trip workflow not found")
    iv = await session.scalar(
        select(ItineraryVersion)
        .where(ItineraryVersion.workflow_id == run.workflow_id)
        .order_by(desc(ItineraryVersion.version))
    )
    return run, iv


async def ensure_trip_progress(session: AsyncSession, trip: Trip, run: WorkflowRun, proposal: dict[str, Any]) -> TripProgress:
    prog = await session.scalar(select(TripProgress).where(TripProgress.trip_id == trip.id))
    if prog is None:
        prog = TripProgress(
            trip_id=trip.id,
            status="NOT_STARTED",
            current_day=1,
            current_destination_id=(proposal.get("destination_id") or (resolve_destination(trip.destination).id if resolve_destination(trip.destination) else None)),
            current_version=int(run.itinerary_version or 0),
            last_approved_version=trip.last_approved_version,
        )
        session.add(prog)
        await session.flush()
    return prog


def _classify_day_status(merged: list[dict[str, Any]], day_num: int, current_day: int) -> str:
    if merged and all(x["status"] in ("COMPLETED", "SKIPPED", "CANCELLED") for x in merged):
        return "COMPLETED"
    if any(x["status"] == "IN_PROGRESS" for x in merged) or day_num == current_day:
        return "IN_PROGRESS"
    return "NOT_STARTED"


def _increment_status_count(counts: dict[str, int], status: str) -> None:
    if status == "COMPLETED":
        counts["completed"] += 1
    elif status == "IN_PROGRESS":
        counts["in_progress"] += 1
    elif status in ("SKIPPED", "CANCELLED"):
        counts["skipped"] += 1
    else:
        counts["upcoming"] += 1


def _build_activity_item(
    trip: Trip,
    day_num: int,
    v: dict[str, Any],
    rec: ActivityProgress | None,
) -> dict[str, Any]:
    pid = str(v.get("place_id") or "")
    st = rec.status if rec else str(v.get("status") or "NOT_STARTED")
    return {
        "day": day_num,
        "place_id": pid,
        "name": str(v.get("name") or pid),
        "category": str(v.get("category") or ""),
        "destination_name": str(v.get("destination_name") or trip.destination),
        "start_time": v.get("start_time"),
        "duration_minutes": v.get("duration_minutes") or v.get("visit_minutes"),
        "status": st,
        "is_pinned": bool(rec.is_pinned) if rec else bool(v.get("is_pinned")),
        "notes": rec.notes if rec else None,
    }


def _build_progress_days(
    trip: Trip,
    visits: list[dict[str, Any]],
    act_map: dict[tuple[int, str], ActivityProgress],
    total_days: int,
    current_day: int,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    days_out: list[dict[str, Any]] = []
    counts = {"completed": 0, "in_progress": 0, "skipped": 0, "upcoming": 0}
    visits_by_day: dict[int, list[dict[str, Any]]] = {}
    for v in visits:
        visits_by_day.setdefault(int(v.get("day") or 1), []).append(v)

    for d in range(1, total_days + 1):
        merged = [
            _build_activity_item(trip, d, v, act_map.get((d, str(v.get("place_id") or ""))))
            for v in visits_by_day.get(d, ())
        ]
        for item in merged:
            _increment_status_count(counts, item["status"])
        days_out.append(
            {
                "day": d,
                "date": (trip.departure_date + timedelta(days=d - 1)).isoformat(),
                "status": _classify_day_status(merged, d, current_day),
                "activities": merged,
            }
        )
    return days_out, counts


def _serialize_destination_rows(dest_rows: list[TripDestination]) -> list[dict[str, Any]]:
    return [
        {
            "sequence_order": dr.sequence_order,
            "destination_id": dr.destination_id,
            "destination_name": dr.destination_name,
            "arrival_date": dr.arrival_date.isoformat(),
            "departure_date": dr.departure_date.isoformat(),
            "stay_days": dr.stay_days,
            "allocated_budget_inr": float(dr.allocated_budget),
            "transport_from_name": dr.transport_from_name,
            "transport_mode_in": dr.transport_mode_in,
            "transport_in": dr.transport_summary_json,
            "hotel": dr.hotel_summary_json,
            "status": dr.status,
        }
        for dr in dest_rows
    ]


async def get_trip_progress_snapshot(session: AsyncSession, trip: Trip) -> dict[str, Any]:
    run, iv = await _get_latest_run_and_version(session, trip)
    proposal = dict(iv.proposal or {}) if iv else dict(run.proposal or {})
    cur_ver = int(iv.version if iv else (run.itinerary_version or 0))
    prog = await ensure_trip_progress(session, trip, run, proposal)

    act_rows = (
        await session.scalars(
            select(ActivityProgress)
            .where(ActivityProgress.trip_id == trip.id, ActivityProgress.itinerary_version == cur_ver)
            .order_by(ActivityProgress.day, ActivityProgress.place_id)
        )
    ).all()
    act_map = {(a.day, a.place_id): a for a in act_rows}
    total_days = max(1, (trip.return_date - trip.departure_date).days + 1)
    days_out, counts = _build_progress_days(trip, list(proposal.get("visits") or []), act_map, total_days, prog.current_day)

    dest_rows = list(
        (
            await session.scalars(
                select(TripDestination).where(TripDestination.trip_id == trip.id).order_by(TripDestination.sequence_order)
            )
        ).all()
    )
    versions = (
        await session.scalars(
            select(ItineraryVersion).where(ItineraryVersion.workflow_id == run.workflow_id).order_by(desc(ItineraryVersion.version))
        )
    ).all()
    replans = (
        await session.scalars(
            select(ReplanningRequest).where(ReplanningRequest.trip_id == trip.id).order_by(desc(ReplanningRequest.created_at)).limit(10)
        )
    ).all()

    return {
        "trip_id": str(trip.id),
        "trip_mode": trip.trip_mode,
        "origin": trip.origin,
        "destination": trip.destination,
        "departure_date": trip.departure_date.isoformat(),
        "return_date": trip.return_date.isoformat(),
        "total_days": total_days,
        "status": prog.status,
        "current_day": prog.current_day,
        "current_destination_id": prog.current_destination_id,
        "current_version": cur_ver,
        "last_approved_version": prog.last_approved_version or trip.last_approved_version,
        "days": days_out,
        "counts": counts,
        "destinations": _serialize_destination_rows(dest_rows),
        "versions": [
            {"version": v.version, "content_hash": v.content_hash[:12], "created_at": v.created_at.isoformat()}
            for v in versions
        ],
        "replanning_history": [
            {
                "id": str(rr.id),
                "scope": rr.scope,
                "target_day": rr.target_day,
                "instruction": rr.instruction,
                "base_version": rr.base_version,
                "proposed_version": rr.proposed_version,
                "status": rr.status,
                "booking_conflicts": rr.booking_conflicts_json,
                "diff_summary": rr.diff_summary_json,
                "created_at": rr.created_at.isoformat(),
            }
            for rr in replans
        ],
    }


async def update_trip_progress(
    session: AsyncSession,
    trip: Trip,
    req: TripProgressUpdateRequest,
) -> dict[str, Any]:
    run, iv = await _get_latest_run_and_version(session, trip)
    proposal = dict(iv.proposal or {}) if iv else {}
    prog = await ensure_trip_progress(session, trip, run, proposal)
    if req.status is not None:
        prog.status = req.status
    if req.current_day is not None:
        prog.current_day = req.current_day
    if req.current_destination_id is not None:
        prog.current_destination_id = req.current_destination_id
    if req.last_known_lat is not None and req.last_known_lng is not None:
        prog.last_known_lat = req.last_known_lat
        prog.last_known_lng = req.last_known_lng
    prog.updated_at = _utcnow()
    await session.flush()
    publish_trip_event(trip.id, "progress_updated", {"status": prog.status, "current_day": prog.current_day})
    return await get_trip_progress_snapshot(session, trip)


def _apply_activity_row_update(
    row: ActivityProgress,
    req: ActivityProgressUpdateRequest,
) -> None:
    row.status = req.status
    if req.place_name:
        row.place_name = req.place_name
    if req.is_pinned is not None:
        row.is_pinned = req.is_pinned
    if req.notes is not None:
        row.notes = req.notes
    if req.status == "COMPLETED":
        row.completed_at = _utcnow()
    row.updated_at = _utcnow()


async def update_activity_progress(
    session: AsyncSession,
    trip: Trip,
    place_id: str,
    req: ActivityProgressUpdateRequest,
) -> dict[str, Any]:
    run, iv = await _get_latest_run_and_version(session, trip)
    cur_ver = max(1, int(iv.version if iv else (run.itinerary_version or 1)))
    proposal = dict(iv.proposal or {}) if iv else {}
    prog = await ensure_trip_progress(session, trip, run, proposal)

    row = await session.scalar(
        select(ActivityProgress).where(
            ActivityProgress.trip_id == trip.id,
            ActivityProgress.itinerary_version == cur_ver,
            ActivityProgress.day == req.day,
            ActivityProgress.place_id == place_id,
        )
    )
    if row is None:
        row = ActivityProgress(
            trip_id=trip.id,
            itinerary_version=cur_ver,
            day=req.day,
            place_id=place_id,
            place_name=req.place_name or place_id,
            status=req.status,
            is_pinned=bool(req.is_pinned),
            notes=req.notes,
            completed_at=_utcnow() if req.status == "COMPLETED" else None,
        )
        session.add(row)
    else:
        _apply_activity_row_update(row, req)

    if req.status in ("COMPLETED", "IN_PROGRESS") and prog.status == "NOT_STARTED":
        prog.status = "IN_PROGRESS"
    if req.status == "COMPLETED" and req.day >= prog.current_day:
        prog.current_day = max(prog.current_day, req.day)
    prog.updated_at = _utcnow()
    await session.flush()
    publish_trip_event(
        trip.id,
        "progress_updated",
        {"day": req.day, "place_id": place_id, "status": req.status, "is_pinned": row.is_pinned},
    )
    return await get_trip_progress_snapshot(session, trip)


def _infer_interests_from_instruction(instruction: str, fallback: list[str]) -> list[str]:
    low = instruction.casefold()
    found: list[str] = []
    mapping = {
        "beach": "beach",
        "food": "food",
        "cafe": "food",
        "restaurant": "food",
        "temple": "temple",
        "spiritual": "spiritual",
        "heritage": "heritage",
        "fort": "heritage",
        "museum": "museum",
        "nature": "nature",
        "mountain": "nature",
        "lake": "lake",
        "garden": "garden",
        "culture": "culture",
    }
    for kw, cat in mapping.items():
        if kw in low and cat not in found:
            found.append(cat)
    return found or list(fallback or ["heritage", "culture"])


def _evaluate_booking_conflict(
    bp: BookingProposal,
    is_confirmed: bool,
    *,
    scope: str,
    skip_destination: str | None,
) -> dict[str, Any] | None:
    payload_txt = json.dumps(bp.proposal_payload or {}).casefold()
    status_label = "confirmed" if is_confirmed else bp.status
    if skip_destination and skip_destination.casefold() in payload_txt:
        return {
            "booking_proposal_id": str(bp.id),
            "category": bp.candidate_category,
            "provider": bp.provider_id,
            "status": status_label,
            "warning": f"Your existing {bp.candidate_category} booking with {bp.provider_id} references {skip_destination}. It will NOT be cancelled automatically.",
            "requires_explicit_authorization": True,
        }
    if scope in ("extend_trip", "shorten_trip") and bp.candidate_category in ("hotel", "flight", "train"):
        return {
            "booking_proposal_id": str(bp.id),
            "category": bp.candidate_category,
            "provider": bp.provider_id,
            "status": status_label,
            "warning": f"Changing trip duration may affect your {bp.candidate_category} booking ({bp.provider_id}). Explicit confirmation required before any booking change.",
            "requires_explicit_authorization": True,
        }
    return None


async def _detect_booking_conflicts(
    session: AsyncSession,
    trip: Trip,
    *,
    scope: str,
    target_day: int | None,
    skip_destination: str | None,
) -> list[dict[str, Any]]:
    _ = target_day
    proposals = (
        await session.scalars(
            select(BookingProposal).where(
                BookingProposal.trip_id == trip.id,
                BookingProposal.status.in_(("authorized", "executing", "confirmed")),
            )
        )
    ).all()
    conflicts: list[dict[str, Any]] = []
    for bp in proposals:
        rec = await session.scalar(select(BookingRecord).where(BookingRecord.booking_proposal_id == bp.id))
        is_confirmed = (rec is not None and rec.booking_status == "confirmed") or bp.status == "confirmed"
        hit = _evaluate_booking_conflict(bp, is_confirmed, scope=scope, skip_destination=skip_destination)
        if hit is not None:
            conflicts.append(hit)
    return conflicts


def _visit_identity_key(v: dict[str, Any]) -> str:
    """Stable identity for diffing & progress migration (visit_id -> dest+day+place -> day+name)."""
    if v.get("visit_id"):
        return f"vid:{v['visit_id']}"
    dest = str(v.get("destination_id") or "").casefold()
    pid = str(v.get("base_place_id") or v.get("place_id") or "").casefold()
    if pid:
        return f"loc:{dest}:{pid}:{int(v.get('day') or 1)}"
    return f"name:{dest}:{int(v.get('day') or 1)}:{str(v.get('name') or '').casefold()}"


def _compute_visits_diff(old_visits: list[dict[str, Any]], new_visits: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    old_by_id = {_visit_identity_key(v): v for v in old_visits}
    new_by_id = {_visit_identity_key(v): v for v in new_visits}

    # Index by (destination_id, base_place_id/name) ONLY for detecting rescheduled moves
    def _place_group(v: dict[str, Any]) -> tuple[str, str]:
        dest = str(v.get("destination_id") or "").casefold()
        label = str(v.get("base_place_id") or v.get("name") or "").casefold()
        return (dest, label)

    old_unmatched = [v for k, v in old_by_id.items() if k not in new_by_id]
    new_unmatched = [v for k, v in new_by_id.items() if k not in old_by_id]

    old_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for v in old_unmatched:
        old_groups.setdefault(_place_group(v), []).append(v)

    added: list[dict[str, Any]] = []
    rescheduled: list[dict[str, Any]] = []
    matched_old_keys: set[str] = set()
    for nv in new_unmatched:
        grp = old_groups.get(_place_group(nv))
        if grp:
            ov = grp.pop(0)
            matched_old_keys.add(_visit_identity_key(ov))
            if int(ov.get("day") or 1) != int(nv.get("day") or 1):
                rescheduled.append(
                    {
                        "visit_id": nv.get("visit_id") or ov.get("visit_id"),
                        "destination_id": nv.get("destination_id"),
                        "name": nv.get("name"),
                        "from_day": ov.get("day"),
                        "to_day": nv.get("day"),
                    }
                )
        else:
            added.append(nv)

    removed = [v for v in old_unmatched if _visit_identity_key(v) not in matched_old_keys]
    return added, removed, rescheduled


def _assign_dest_span(day_map: dict[int, Any], trip_departure: date, dr: TripDestination) -> None:
    sp = resolve_destination(dr.destination_id) or resolve_destination(dr.destination_name)
    if sp is None:
        return
    cur = dr.arrival_date
    while cur <= dr.departure_date:
        d_num = (cur - trip_departure).days + 1
        if d_num >= 1:
            day_map[d_num] = sp
        cur += timedelta(days=1)


def _build_day_destination_map(
    trip: Trip,
    dest_rows: list[TripDestination],
    old_visits: list[dict[str, Any]],
) -> dict[int, Any]:
    """Map each 1-based trip day to its actual DestinationSpec (never default earlier days to final city!)."""
    day_map: dict[int, Any] = {}
    for dr in dest_rows:
        _assign_dest_span(day_map, trip.departure_date, dr)
    for v in old_visits:
        d_num = int(v.get("day") or 1)
        raw_dest = v.get("destination_id") or v.get("destination_name")
        if d_num in day_map or not raw_dest:
            continue
        sp = resolve_destination(str(raw_dest))
        if sp is not None:
            day_map[d_num] = sp
    return day_map


def _collect_locked_days_and_pins(
    old_visits: list[dict[str, Any]],
    act_map: dict[tuple[int, str], ActivityProgress],
) -> tuple[set[int], dict[int, list[str]]]:
    locked_days: set[int] = set()
    pinned_names_by_day: dict[int, list[str]] = {}
    for v in old_visits:
        d = int(v.get("day") or 1)
        rec = act_map.get((d, str(v.get("place_id") or "")))
        st = rec.status if rec else str(v.get("status") or "NOT_STARTED")
        if st in ("COMPLETED", "IN_PROGRESS"):
            locked_days.add(d)
        if rec and rec.is_pinned:
            pinned_names_by_day.setdefault(d, []).append(rec.place_name)
    return locked_days, pinned_names_by_day


def _serialize_locked_dest_row(dr: TripDestination) -> dict[str, Any]:
    return {
        "sequence_order": dr.sequence_order,
        "destination_id": dr.destination_id,
        "destination_name": dr.destination_name,
        "arrival_date": dr.arrival_date.isoformat(),
        "departure_date": dr.departure_date.isoformat(),
        "stay_days": dr.stay_days,
        "hotel_nights": max(0, dr.stay_days - 1),
        "allocated_budget_inr": float(dr.allocated_budget),
        "transport_from_name": dr.transport_from_name,
        "transport_mode_in": dr.transport_mode_in,
        "transport_in": dr.transport_summary_json or {},
        "hotel": dr.hotel_summary_json or {},
        "local_stops": dr.local_schedule_json or [],
        "status": dr.status,
    }


def _partition_destinations(
    dest_rows_all: list[TripDestination],
    trip_departure: date,
    locked_days: set[int],
) -> tuple[list[TripDestination], list[TripDestination], list[str], str | None]:
    locked_dest_rows: list[TripDestination] = []
    future_dest_rows: list[TripDestination] = []
    completed_names: list[str] = []
    current_name: str | None = None
    seen_future = False
    for dr in dest_rows_all:
        dr_days = {
            (dr.arrival_date + timedelta(days=offset) - trip_departure).days + 1
            for offset in range(max(1, dr.stay_days))
        }
        has_locked_day = bool(dr_days & locked_days)
        if not seen_future and (dr.status in ("completed", "active") or has_locked_day):
            locked_dest_rows.append(dr)
            if dr.status == "active" or (has_locked_day and current_name is None):
                current_name = dr.destination_name
            else:
                completed_names.append(dr.destination_name)
        else:
            seen_future = True
            future_dest_rows.append(dr)
    return locked_dest_rows, future_dest_rows, completed_names, current_name


def _build_future_destination_stops(
    future_dest_rows: list[TripDestination],
    req: ReplanPreviewRequest,
) -> list[DestinationStopInput]:
    future_stops: list[DestinationStopInput] = []
    extra_days = 0
    skip_cf = req.skip_destination.casefold() if req.skip_destination else None
    for dr in future_dest_rows:
        if skip_cf and dr.destination_name.casefold() == skip_cf:
            extra_days += dr.stay_days
            continue
        future_stops.append(
            DestinationStopInput(
                destination=dr.destination_name,
                stay_days=dr.stay_days,
                transport_mode_in=dr.transport_mode_in,
            )
        )
    if req.new_destination:
        future_stops.append(DestinationStopInput(destination=req.new_destination, stay_days=max(1, extra_days or 2)))
    elif extra_days and future_stops:
        future_stops[-1] = future_stops[-1].model_copy(update={"stay_days": future_stops[-1].stay_days + extra_days})
    return future_stops


def _locked_day_numbers(rows: list[TripDestination], trip_departure: date) -> set[int]:
    return {
        (dr.arrival_date + timedelta(days=offset) - trip_departure).days + 1
        for dr in rows
        for offset in range(max(1, dr.stay_days))
    }


def _assemble_future_segment(
    trip: Trip,
    future_stops: list[DestinationStopInput],
    locked_rows: list[TripDestination],
    locked_items: list[dict[str, Any]],
    locked_day_nums: set[int],
    new_interests: list[str],
    new_budget: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], date]:
    rem_start_date = locked_rows[-1].departure_date + timedelta(days=1) if locked_rows else trip.departure_date
    rem_start_day = max(locked_day_nums or {0}) + 1 if locked_rows else 1
    locked_spend = sum(float(d["allocated_budget_inr"]) for d in locked_items)
    rem_budget = max(1000.0, new_budget - locked_spend) if locked_rows else new_budget
    f_dests, f_legs, f_visits, f_routes, end_dt = _assemble_multi_destination_plan(
        future_stops, start_date=rem_start_date, travellers=trip.travellers,
        total_budget=rem_budget, interests=new_interests, starting_day_number=rem_start_day,
    )
    for idx_f, fd in enumerate(f_dests):
        fd["sequence_order"] = len(locked_items) + idx_f
    return f_dests, f_legs, f_visits, f_routes, end_dt


def _replan_remaining_destinations_branch(
    trip: Trip,
    req: ReplanPreviewRequest,
    old_proposal: dict[str, Any],
    old_visits: list[dict[str, Any]],
    dest_rows_all: list[TripDestination],
    locked_days: set[int],
    new_interests: list[str],
    new_budget: float,
    new_proposal: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    locked_rows, future_rows, completed_names, current_name = _partition_destinations(
        dest_rows_all, trip.departure_date, locked_days
    )
    locked_day_nums = _locked_day_numbers(locked_rows, trip.departure_date)
    locked_items = [_serialize_locked_dest_row(dr) for dr in locked_rows]
    locked_legs = [dr.transport_summary_json for dr in locked_rows if dr.transport_summary_json]
    locked_visits = [dict(v) for v in old_visits if int(v.get("day") or 1) in locked_day_nums]
    locked_routes = [dict(r) for r in (old_proposal.get("routes") or []) if int(r.get("day") or 0) in locked_day_nums]
    future_stops = _build_future_destination_stops(future_rows, req)
    if not locked_items and not future_stops:
        raise ValueError("Cannot remove every destination from a trip.")

    if future_stops:
        f_dests, f_legs, f_visits, f_routes, end_dt = _assemble_future_segment(
            trip, future_stops, locked_rows, locked_items, locked_day_nums, new_interests, new_budget
        )
        dest_items, legs = locked_items + f_dests, locked_legs + f_legs
        new_visits, new_routes = locked_visits + f_visits, locked_routes + f_routes
        affected_legs, remaining_names = f_legs, [d["destination_name"] for d in f_dests]
    else:
        dest_items, legs, new_visits, new_routes, affected_legs, remaining_names = (
            locked_items, locked_legs, locked_visits, locked_routes, [], [],
        )
        end_dt = locked_rows[-1].departure_date if locked_rows else trip.return_date

    new_proposal["destinations"] = dest_items
    new_proposal["intercity_legs"] = legs
    new_proposal["route_label"] = " → ".join(d["destination_name"] for d in dest_items)
    new_proposal["total_days"] = max(1, (end_dt - trip.departure_date).days + 1)
    new_proposal["destination_state"] = {
        "completed_destinations": completed_names,
        "current_destination": current_name,
        "remaining_destinations": remaining_names,
        "completed_legs_count": len(locked_legs),
        "pending_legs_count": len(affected_legs),
    }
    return new_visits, new_routes, affected_legs


def _copy_visits_with_progress(
    visits: list[dict[str, Any]],
    day_num: int,
    act_map: dict[tuple[int, str], ActivityProgress],
    *,
    only_locked_or_pinned: bool = False,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for v in visits:
        rec = act_map.get((day_num, str(v.get("place_id") or "")))
        if only_locked_or_pinned and not (rec and (rec.status in ("COMPLETED", "IN_PROGRESS") or rec.is_pinned)):
            continue
        v_copy = dict(v)
        if rec:
            v_copy["status"] = rec.status
            v_copy["is_pinned"] = rec.is_pinned
        out.append(v_copy)
    return out


def _compute_replan_total_days(
    scope: str,
    requested_delta: int | None,
    old_total_days: int,
    locked_days: set[int],
) -> int:
    delta = int(requested_delta or 0)
    if scope == "extend_trip" and delta == 0:
        delta = 1
    elif scope == "shorten_trip" and delta == 0:
        delta = -1
    min_locked = max(locked_days) if locked_days else 0
    return max(min_locked, max(1, old_total_days + delta))


def _replan_single_day(
    trip: Trip,
    day_num: int,
    day_dest_spec: Any,
    pins: list[str],
    new_interests: list[str],
    per_day_budget: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    d_date = trip.departure_date + timedelta(days=day_num - 1)
    dv, dr, _ = _optimize_with_ortools(
        day_dest_spec, start_date=d_date, stay_days=1, starting_day_number=day_num,
        interests=new_interests, pinned_names=pins,
        budget_inr=max(1000.0, per_day_budget), travellers=trip.travellers,
    )
    if dv:
        return dv, dr
    return _build_local_day_schedule(
        day_dest_spec, day_number=day_num, day_date=d_date,
        interests=new_interests, pinned_names=pins, start_idx=(day_num * 2 + 1),
    )


def _replan_daywise_branch(
    trip: Trip,
    req: ReplanPreviewRequest,
    old_visits: list[dict[str, Any]],
    old_routes: list[dict[str, Any]],
    old_total_days: int,
    day_dest_map: dict[int, Any],
    act_map: dict[tuple[int, str], ActivityProgress],
    locked_days: set[int],
    pinned_names_by_day: dict[int, list[str]],
    new_interests: list[str],
    new_budget: float,
    new_proposal: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    new_total_days = _compute_replan_total_days(req.scope, req.extend_or_shorten_days, old_total_days, locked_days)
    fallback_dest_spec = resolve_destination(trip.destination)
    visits_by_day: dict[int, list[dict[str, Any]]] = {}
    for v in old_visits:
        visits_by_day.setdefault(int(v.get("day") or 1), []).append(v)

    new_visits: list[dict[str, Any]] = []
    new_routes = list(old_routes)
    per_day_budget = new_budget / max(1, new_total_days)

    for d in range(1, new_total_days + 1):
        d_old = visits_by_day.get(d, [])
        should_lock = d in locked_days or (req.scope == "selected_day" and req.target_day is not None and d != req.target_day)
        if should_lock and d_old:
            new_visits.extend(_copy_visits_with_progress(d_old, d, act_map))
            continue
        day_dest_spec = day_dest_map.get(d) or fallback_dest_spec
        if day_dest_spec is None:
            new_visits.extend(d_old)
            continue
        kept_locked = _copy_visits_with_progress(d_old, d, act_map, only_locked_or_pinned=True)
        pins = [x["name"] for x in kept_locked] + pinned_names_by_day.get(d, [])
        dv, dr = _replan_single_day(trip, d, day_dest_spec, pins, new_interests, per_day_budget)
        new_visits.extend(dv)
        new_routes = [r for r in new_routes if int(r.get("day") or 0) != d] + dr

    new_proposal["total_days"] = new_total_days
    return new_visits, new_routes


def _record_replanning_changes(
    session: AsyncSession,
    replanning_request_id: UUID,
    added: list[dict[str, Any]],
    removed: list[dict[str, Any]],
    rescheduled: list[dict[str, Any]],
) -> None:
    for v in added:
        session.add(
            ReplanningChange(
                replanning_request_id=replanning_request_id,
                change_type="added",
                day=int(v.get("day") or 1),
                destination_id=v.get("destination_id"),
                place_id=v.get("place_id"),
                after_json=v,
            )
        )
    for v in removed:
        session.add(
            ReplanningChange(
                replanning_request_id=replanning_request_id,
                change_type="removed",
                day=int(v.get("day") or 1),
                destination_id=v.get("destination_id"),
                place_id=v.get("place_id"),
                before_json=v,
            )
        )
    for rc in rescheduled:
        session.add(
            ReplanningChange(
                replanning_request_id=replanning_request_id,
                change_type="rescheduled",
                day=int(rc.get("to_day") or 1),
                before_json={"day": rc.get("from_day"), "name": rc.get("name")},
                after_json={"day": rc.get("to_day"), "name": rc.get("name")},
            )
        )


async def _find_existing_replan_preview(
    session: AsyncSession,
    trip_id: UUID,
    idempotency_key: str | None,
) -> dict[str, Any] | None:
    if not idempotency_key:
        return None
    existing = await session.scalar(
        select(ReplanningRequest).where(
            ReplanningRequest.trip_id == trip_id,
            ReplanningRequest.idempotency_key == idempotency_key,
        )
    )
    if existing is None:
        return None
    return {
        "replanning_request_id": str(existing.id),
        "status": existing.status,
        "base_version": existing.base_version,
        "scope": existing.scope,
        "diff_summary": existing.diff_summary_json,
        "booking_conflicts": existing.booking_conflicts_json,
        "proposed_proposal": existing.proposed_proposal_json,
    }


def _build_replan_diff_summary(
    added: list[dict[str, Any]],
    removed: list[dict[str, Any]],
    rescheduled: list[dict[str, Any]],
    affected_legs: list[dict[str, Any]],
    locked_days: set[int],
    old_budget_num: float,
    new_budget: float,
    old_total_days: int,
    new_total_days: int,
) -> dict[str, Any]:
    return {
        "added_count": len(added),
        "removed_count": len(removed),
        "rescheduled_count": len(rescheduled),
        "added": [{"day": v.get("day"), "name": v.get("name"), "category": v.get("category")} for v in added[:12]],
        "removed": [{"day": v.get("day"), "name": v.get("name"), "category": v.get("category")} for v in removed[:12]],
        "rescheduled": rescheduled[:12],
        "affected_legs": affected_legs,
        "locked_days_preserved": sorted(locked_days),
        "budget_before_inr": round(old_budget_num, 2),
        "budget_after_inr": round(new_budget, 2),
        "budget_delta_inr": round(new_budget - old_budget_num, 2),
        "days_before": old_total_days,
        "days_after": new_total_days,
    }


def _compute_replan_visits_and_routes(
    trip: Trip,
    req: ReplanPreviewRequest,
    old_proposal: dict[str, Any],
    old_visits: list[dict[str, Any]],
    old_total_days: int,
    dest_rows_all: list[TripDestination],
    act_map: dict[tuple[int, str], ActivityProgress],
    locked_days: set[int],
    pinned_names_by_day: dict[int, list[str]],
    new_interests: list[str],
    new_budget: float,
    new_proposal: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    if req.scope == "remaining_destinations" and (req.skip_destination or req.new_destination):
        return _replan_remaining_destinations_branch(
            trip, req, old_proposal, old_visits, dest_rows_all, locked_days, new_interests, new_budget, new_proposal
        )
    day_dest_map = _build_day_destination_map(trip, dest_rows_all, old_visits)
    new_visits, new_routes = _replan_daywise_branch(
        trip, req, old_visits, list(old_proposal.get("routes") or []), old_total_days,
        day_dest_map, act_map, locked_days, pinned_names_by_day, new_interests, new_budget, new_proposal,
    )
    return new_visits, new_routes, []


async def preview_trip_replan(
    session: AsyncSession,
    trip: Trip,
    req: ReplanPreviewRequest,
) -> dict[str, Any]:
    """Generate a draft replanned itinerary & diff WITHOUT mutating the active approved plan."""
    publish_trip_event(trip.id, "replanning_started", {"scope": req.scope, "instruction": req.instruction})
    cached = await _find_existing_replan_preview(session, trip.id, req.idempotency_key)
    if cached is not None:
        return cached

    run, iv = await _get_latest_run_and_version(session, trip)
    cur_ver = max(1, int(iv.version if iv else (run.itinerary_version or 1)))
    old_proposal = dict(iv.proposal or {}) if iv else dict(run.proposal or {})
    old_visits = list(old_proposal.get("visits") or [])
    old_total_days = max(1, (trip.return_date - trip.departure_date).days + 1)

    act_rows = (
        await session.scalars(
            select(ActivityProgress).where(
                ActivityProgress.trip_id == trip.id, ActivityProgress.itinerary_version == cur_ver
            )
        )
    ).all()
    act_map = {(a.day, a.place_id): a for a in act_rows}
    locked_days, pinned_names_by_day = _collect_locked_days_and_pins(old_visits, act_map)

    conflicts = await _detect_booking_conflicts(
        session, trip, scope=req.scope, target_day=req.target_day, skip_destination=req.skip_destination
    )
    if conflicts:
        publish_trip_event(trip.id, "booking_conflict_detected", {"count": len(conflicts)})

    new_interests = req.new_interests or _infer_interests_from_instruction(req.instruction, list(trip.interests or []))
    new_budget = float(req.remaining_budget_inr) if req.remaining_budget_inr is not None else float(trip.budget)
    new_proposal = json.loads(json.dumps(old_proposal))
    dest_rows_all = list(
        (
            await session.scalars(
                select(TripDestination).where(TripDestination.trip_id == trip.id).order_by(TripDestination.sequence_order)
            )
        ).all()
    )

    new_visits, new_routes, affected_legs = _compute_replan_visits_and_routes(
        trip, req, old_proposal, old_visits, old_total_days, dest_rows_all,
        act_map, locked_days, pinned_names_by_day, new_interests, new_budget, new_proposal,
    )

    new_proposal["visits"] = new_visits
    new_proposal["routes"] = new_routes
    old_budget_num = float(old_proposal.get("budget_summary", {}).get("total_budget_inr") or trip.budget)
    new_proposal.setdefault("budget_summary", {})["total_budget_inr"] = round(new_budget, 2)

    added, removed, rescheduled = _compute_visits_diff(old_visits, new_visits)
    diff_summary = _build_replan_diff_summary(
        added, removed, rescheduled, affected_legs, locked_days,
        old_budget_num, new_budget, old_total_days, new_proposal["total_days"],
    )

    rr = ReplanningRequest(
        id=uuid4(), trip_id=trip.id, base_version=cur_ver, proposed_version=None,
        scope=req.scope, target_day=req.target_day, instruction=req.instruction,
        constraints_json={
            "remaining_budget_inr": req.remaining_budget_inr,
            "new_interests": new_interests,
            "extend_or_shorten_days": req.extend_or_shorten_days,
            "skip_destination": req.skip_destination,
            "new_destination": req.new_destination,
        },
        proposed_proposal_json=new_proposal, diff_summary_json=diff_summary,
        booking_conflicts_json=conflicts, status="awaiting_approval", idempotency_key=req.idempotency_key,
    )
    session.add(rr)
    await session.flush()
    _record_replanning_changes(session, rr.id, added, removed, rescheduled)
    await session.flush()
    publish_trip_event(
        trip.id, "approval_required",
        {"replanning_request_id": str(rr.id), "added": len(added), "removed": len(removed), "conflicts": len(conflicts)},
    )
    return {
        "replanning_request_id": str(rr.id), "status": rr.status, "base_version": cur_ver,
        "scope": req.scope, "diff_summary": diff_summary, "booking_conflicts": conflicts, "proposed_proposal": new_proposal,
    }


def _parse_start_time_safe(raw_time: Any) -> time | None:
    if not raw_time:
        return None
    try:
        p = str(raw_time).split(":")
        return time(int(p[0]), int(p[1]))
    except Exception:
        return None


def _match_prev_activity(
    v_day: int,
    v_vid: str | None,
    v_name: str,
    v_pid: str,
    prev_by_visit_id: dict[str, ActivityProgress],
    prev_by_day_name: dict[tuple[int, str], ActivityProgress],
    prev_by_day_id: dict[tuple[int, str], ActivityProgress],
) -> ActivityProgress | None:
    if v_vid and v_vid in prev_by_visit_id:
        return prev_by_visit_id[v_vid]
    return prev_by_day_name.get((v_day, v_name.casefold())) or prev_by_day_id.get((v_day, v_pid))


def _carry_forward_visits_and_progress(
    session: AsyncSession,
    trip_id: UUID,
    workflow_id: UUID,
    next_ver: int,
    new_proposal: dict[str, Any],
    prev_acts: list[ActivityProgress],
) -> None:
    prev_by_visit_id = {a.visit_id: a for a in prev_acts if a.visit_id}
    prev_by_day_name = {(a.day, a.place_name.casefold()): a for a in prev_acts}
    prev_by_day_id = {(a.day, a.place_id): a for a in prev_acts}
    for v in new_proposal.get("visits", []):
        v_day = int(v.get("day") or 1)
        v_pid = str(v["place_id"])[:128]
        v_vid = str(v["visit_id"])[:128] if v.get("visit_id") else None
        v_name = str(v.get("name") or v_pid)[:255]
        session.add(
            PlannedVisit(
                workflow_id=workflow_id, version=next_ver, day=v_day, place_id=v_pid,
                start_time=_parse_start_time_safe(v.get("start_time")),
                duration_minutes=int(v.get("duration_minutes") or 60),
                estimated_cost=Decimal(str(v.get("estimated_cost") or 0)),
            )
        )
        old_a = _match_prev_activity(v_day, v_vid, v_name, v_pid, prev_by_visit_id, prev_by_day_name, prev_by_day_id)
        session.add(
            ActivityProgress(
                trip_id=trip_id, itinerary_version=next_ver, day=v_day, visit_id=v_vid,
                place_id=v_pid, place_name=v_name,
                status=old_a.status if old_a else str(v.get("status") or "NOT_STARTED"),
                is_pinned=old_a.is_pinned if old_a else bool(v.get("is_pinned")),
                completed_at=old_a.completed_at if old_a else None,
            )
        )


async def _sync_trip_destinations_from_proposal(
    session: AsyncSession,
    trip: Trip,
    destinations: list[dict[str, Any]],
) -> None:
    old_drs = (await session.scalars(select(TripDestination).where(TripDestination.trip_id == trip.id))).all()
    for odr in old_drs:
        await session.delete(odr)
    await session.flush()
    for d in destinations:
        session.add(
            TripDestination(
                id=uuid4(),
                trip_id=trip.id,
                sequence_order=int(d["sequence_order"]),
                destination_id=str(d["destination_id"]),
                destination_name=str(d["destination_name"]),
                arrival_date=date.fromisoformat(d["arrival_date"]),
                departure_date=date.fromisoformat(d["departure_date"]),
                stay_days=int(d["stay_days"]),
                allocated_budget=Decimal(str(d.get("allocated_budget_inr") or 0)),
                transport_from_name=d.get("transport_from_name"),
                transport_mode_in=d.get("transport_mode_in"),
                transport_summary_json=d.get("transport_in") or {},
                hotel_summary_json=d.get("hotel") or {},
                local_schedule_json=d.get("local_stops") or [],
                status=str(d.get("status") or "upcoming"),
            )
        )
    trip.destination = str(destinations[-1]["destination_name"])


async def approve_trip_replan(
    session: AsyncSession,
    trip: Trip,
    request_id: UUID,
) -> dict[str, Any]:
    """Commit an approved replanning preview as a NEW immutable itinerary version on the SAME trip.

    Finding 4 (P1): Locks Trip, WorkflowRun & ReplanningRequest and rejects stale
    previews whose ``base_version != current_version`` with ValueError (-> HTTP 409).
    """
    locked_trip = await session.get(Trip, trip.id, with_for_update=True)
    assert locked_trip is not None
    rr = await session.get(ReplanningRequest, request_id, with_for_update=True)
    if rr is None or rr.trip_id != locked_trip.id:
        raise ValueError("Replanning request not found")
    if rr.status != "awaiting_approval":
        raise ValueError(f"Replanning request is already {rr.status}")

    run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == locked_trip.id).with_for_update())
    if run is None:
        raise ValueError("Trip workflow not found")
    iv = await session.scalar(
        select(ItineraryVersion).where(ItineraryVersion.workflow_id == run.workflow_id).order_by(desc(ItineraryVersion.version))
    )
    cur_ver = max(int(iv.version if iv else 0), int(run.itinerary_version or 0))
    if int(rr.base_version) != cur_ver:
        raise ValueError(
            f"Stale replan preview: based on version {rr.base_version}, but current itinerary is version {cur_ver}. Please generate a fresh preview."
        )

    next_ver = cur_ver + 1
    new_proposal = dict(rr.proposed_proposal_json or {})
    new_proposal.update({"itinerary_version": next_ver, "workflow_id": str(run.workflow_id), "trip_id": str(trip.id)})
    digest = _content_hash(new_proposal)

    session.add(ItineraryVersion(workflow_id=run.workflow_id, version=next_ver, content_hash=digest, proposal=new_proposal))
    prev_acts = list(
        (
            await session.scalars(
                select(ActivityProgress).where(
                    ActivityProgress.trip_id == trip.id, ActivityProgress.itinerary_version == rr.base_version
                )
            )
        ).all()
    )
    _carry_forward_visits_and_progress(session, trip.id, run.workflow_id, next_ver, new_proposal, prev_acts)

    new_total_days = int(new_proposal.get("total_days") or ((trip.return_date - trip.departure_date).days + 1))
    trip.return_date = trip.departure_date + timedelta(days=max(0, new_total_days - 1))
    trip.current_itinerary_version = next_ver
    trip.last_approved_version = next_ver
    new_b = (new_proposal.get("budget_summary") or {}).get("total_budget_inr")
    if new_b:
        trip.budget = Decimal(str(round(float(new_b), 2)))

    if rr.scope == "remaining_destinations" and new_proposal.get("destinations"):
        await _sync_trip_destinations_from_proposal(session, trip, new_proposal["destinations"])

    run.itinerary_version = next_ver
    run.content_hash = digest
    run.proposal = new_proposal
    run.final_itinerary = new_proposal
    run.updated_at = _utcnow()

    prog = await ensure_trip_progress(session, trip, run, new_proposal)
    prog.current_version = next_ver
    prog.last_approved_version = next_ver
    prog.updated_at = _utcnow()

    rr.status = "approved"
    rr.proposed_version = next_ver
    rr.resolved_at = _utcnow()
    await session.flush()
    publish_trip_event(trip.id, "replanning_completed", {"version": next_ver, "scope": rr.scope})
    publish_trip_event(trip.id, "itinerary_version_updated", {"version": next_ver})
    return {
        "replanning_request_id": str(rr.id),
        "status": "approved",
        "itinerary_version": next_ver,
        "content_hash": digest,
        "trip_id": str(trip.id),
        "diff_summary": rr.diff_summary_json,
    }


async def reject_trip_replan(session: AsyncSession, trip: Trip, request_id: UUID) -> dict[str, Any]:
    rr = await session.get(ReplanningRequest, request_id, with_for_update=True)
    if rr is None or rr.trip_id != trip.id:
        raise ValueError("Replanning request not found")
    rr.status = "rejected"
    rr.resolved_at = _utcnow()
    await session.flush()
    return {"replanning_request_id": str(rr.id), "status": "rejected"}


async def diff_itinerary_versions(
    session: AsyncSession,
    trip: Trip,
    *,
    from_version: int,
    to_version: int,
) -> dict[str, Any]:
    run, _ = await _get_latest_run_and_version(session, trip)
    v_from = await session.get(ItineraryVersion, (run.workflow_id, from_version))
    v_to = await session.get(ItineraryVersion, (run.workflow_id, to_version))
    if v_from is None or v_to is None:
        raise ValueError(f"One or both versions ({from_version}, {to_version}) were not found.")
    added, removed, rescheduled = _compute_visits_diff(
        list((v_from.proposal or {}).get("visits") or []),
        list((v_to.proposal or {}).get("visits") or []),
    )
    b1 = float(((v_from.proposal or {}).get("budget_summary") or {}).get("total_budget_inr") or trip.budget)
    b2 = float(((v_to.proposal or {}).get("budget_summary") or {}).get("total_budget_inr") or trip.budget)
    return {
        "trip_id": str(trip.id),
        "from_version": from_version,
        "to_version": to_version,
        "added": [{"day": x.get("day"), "name": x.get("name"), "category": x.get("category")} for x in added],
        "removed": [{"day": x.get("day"), "name": x.get("name"), "category": x.get("category")} for x in removed],
        "rescheduled": rescheduled,
        "budget_from_inr": round(b1, 2),
        "budget_to_inr": round(b2, 2),
        "budget_delta_inr": round(b2 - b1, 2),
    }


async def restore_itinerary_version(
    session: AsyncSession,
    trip: Trip,
    *,
    target_version: int,
    reason: str = "Restored earlier approved plan",
) -> dict[str, Any]:
    """Auditable rollback: clones target_version into a brand-new immutable version v+1."""
    run, latest = await _get_latest_run_and_version(session, trip)
    target = await session.get(ItineraryVersion, (run.workflow_id, target_version))
    if target is None:
        raise ValueError(f"Version {target_version} not found")

    next_ver = max(int(latest.version if latest else 0), int(run.itinerary_version or 0)) + 1
    restored = json.loads(json.dumps(target.proposal or {}))
    restored["itinerary_version"] = next_ver
    restored["restored_from_version"] = target_version
    digest = _content_hash(restored)

    session.add(
        ItineraryVersion(
            workflow_id=run.workflow_id,
            version=next_ver,
            content_hash=digest,
            proposal=restored,
        )
    )
    for v in restored.get("visits", []):
        session.add(
            ActivityProgress(
                trip_id=trip.id,
                itinerary_version=next_ver,
                day=int(v.get("day") or 1),
                place_id=str(v["place_id"])[:128],
                place_name=str(v.get("name") or v["place_id"])[:255],
                status="NOT_STARTED",
                is_pinned=bool(v.get("is_pinned")),
            )
        )
    session.add(
        ReplanningRequest(
            id=uuid4(),
            trip_id=trip.id,
            base_version=int(latest.version if latest else target_version),
            proposed_version=next_ver,
            scope="restore_version",
            instruction=reason,
            proposed_proposal_json=restored,
            diff_summary_json={"restored_from_version": target_version},
            booking_conflicts_json=[],
            status="approved",
            resolved_at=_utcnow(),
        )
    )
    trip.current_itinerary_version = next_ver
    trip.last_approved_version = next_ver
    run.itinerary_version = next_ver
    run.content_hash = digest
    run.proposal = restored
    run.updated_at = _utcnow()
    prog = await ensure_trip_progress(session, trip, run, restored)
    prog.current_version = next_ver
    prog.last_approved_version = next_ver
    prog.updated_at = _utcnow()
    await session.flush()
    publish_trip_event(trip.id, "itinerary_version_updated", {"version": next_ver, "restored_from": target_version})
    return {
        "trip_id": str(trip.id),
        "restored_from_version": target_version,
        "new_version": next_ver,
        "content_hash": digest,
    }
