"""Persistence, temporal constraint wiring, budget integration, and HITL selection for transport (Milestone 7.7/7.8)."""

from datetime import datetime, timedelta, timezone
from math import ceil
from typing import Sequence
from uuid import UUID, uuid4

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.human_decision import HumanDecision
from app.db.models.trip import Trip
from app.db.models.trip_transport import TripTransportCandidate
from app.db.models.workflow_run import WorkflowRun
from app.schemas.itinerary import ItineraryProposal
from app.schemas.modification import ItineraryModification
from app.schemas.transport import (
    BusCandidate,
    FlightCandidate,
    TrainCandidate,
    TransportCandidate,
    TransportLegConstraint,
    TransportMode,
    TransportTimeline,
)
from app.schemas.travel import TravelRequest
from app.schemas.workflow import DecisionRequest
from app.services.decisions import DecisionError, record_decision
from app.services.opening_windows import INDIA_TZ
from app.services.transport_transfers import estimate_terminal_transfers

_CANDIDATE_ADAPTER = TypeAdapter(TransportCandidate)
DEFAULT_TRANSPORT_STALE_HOURS = 24


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _to_leg_constraint(
    cand: TransportCandidate,
    *,
    row_id: UUID,
    origin_city: str,
    dest_city: str,
    passengers: int,
) -> TransportLegConstraint:
    if isinstance(cand, FlightCandidate):
        dep_term, arr_term = cand.departure_airport, cand.arrival_airport
    elif isinstance(cand, TrainCandidate):
        dep_term, arr_term = cand.departure_station, cand.arrival_station
    else:
        assert isinstance(cand, BusCandidate)
        dep_term, arr_term = cand.departure_terminal, cand.arrival_terminal
    return TransportLegConstraint(
        selected_candidate_id=row_id,
        mode=cand.mode,
        departure_location=origin_city,
        arrival_location=dest_city,
        departure_time=cand.departure_time,
        arrival_time=cand.arrival_time,
        departure_timezone="Asia/Kolkata",
        arrival_timezone="Asia/Kolkata",
        departure_terminal_name=dep_term,
        arrival_terminal_name=arr_term,
        passengers=passengers,
        fare_paise=cand.fare_paise,
        currency=cand.currency,
        price_verification=cand.price_verification,
        source=cand.source,
        retrieved_at=cand.retrieved_at,
    )


async def upsert_transport_candidates(
    session: AsyncSession,
    *,
    trip_id: UUID,
    workflow_id: UUID,
    candidates: Sequence[TransportCandidate],
    status: str = "discovered",
) -> list[TripTransportCandidate]:
    now = _utcnow()
    saved: list[TripTransportCandidate] = []
    for cand in candidates:
        existing = await session.scalar(
            select(TripTransportCandidate).where(
                TripTransportCandidate.trip_id == trip_id,
                TripTransportCandidate.mode == cand.mode,
                TripTransportCandidate.external_id == cand.candidate_id,
            )
        )
        payload = cand.model_dump(mode="json")
        prov = {
            "provider": cand.provider,
            "source": cand.source,
            "retrieved_at": cand.retrieved_at.isoformat(),
            "price_verification": cand.price_verification,
        }
        if existing is not None:
            existing.payload = payload
            existing.provenance = prov
            if existing.status not in ("selected",):
                existing.status = status
            existing.updated_at = now
            saved.append(existing)
        else:
            row = TripTransportCandidate(
                id=uuid4(),
                trip_id=trip_id,
                workflow_id=workflow_id,
                mode=cand.mode,
                external_id=cand.candidate_id,
                status=status,
                payload=payload,
                provenance=prov,
                created_at=now,
                updated_at=now,
            )
            session.add(row)
            saved.append(row)
    await session.flush()
    return saved


async def list_transport_candidates(
    session: AsyncSession,
    trip_id: UUID,
    *,
    mode: TransportMode | None = None,
) -> list[TripTransportCandidate]:
    stmt = select(TripTransportCandidate).where(
        TripTransportCandidate.trip_id == trip_id
    )
    if mode is not None:
        stmt = stmt.where(TripTransportCandidate.mode == mode)
    stmt = stmt.order_by(TripTransportCandidate.updated_at.desc())
    return list((await session.scalars(stmt)).all())


async def select_transport_candidate_for_trip(
    session: AsyncSession,
    *,
    trip_id: UUID,
    candidate_id: UUID,
    return_candidate_id: UUID | None = None,
    idempotency_key: str | None = None,
) -> dict:
    """Validate, compute terminal transfers, and apply transport via CP-SAT + HITL.

    Never represents a selection as a confirmed ticket or booking.
    """
    row = await session.scalar(
        select(TripTransportCandidate)
        .where(
            TripTransportCandidate.id == candidate_id,
            TripTransportCandidate.trip_id == trip_id,
        )
        .with_for_update()
    )
    if row is None:
        raise DecisionError(
            "transport_candidate_not_found", "Transport candidate not found", 404
        )
    if row.status in ("expired", "rejected"):
        raise DecisionError(
            f"transport_candidate_{row.status}",
            f"Transport candidate is '{row.status}' and cannot be selected.",
            409,
        )

    trip = await session.get(Trip, trip_id)
    if trip is None:
        raise DecisionError("trip_not_found", "Trip not found", 404)

    run = await session.scalar(
        select(WorkflowRun)
        .where(WorkflowRun.trip_id == trip_id)
        .with_for_update()
    )
    if run is None or not run.content_hash:
        raise DecisionError("invalid_workflow_state", "Workflow has no active proposal", 409)

    cand = _CANDIDATE_ADAPTER.validate_python(row.payload)
    if idempotency_key is not None:
        prior_rows = (
            await session.scalars(
                select(HumanDecision).where(HumanDecision.workflow_id == run.workflow_id)
            )
        ).all()
        expected_feedback = f"Select {cand.mode}: {cand.candidate_id}"
        for prior in prior_rows:
            dec_data = prior.decision or {}
            if dec_data.get("idempotency_key") == idempotency_key:
                if dec_data.get("feedback") == expected_feedback:
                    snap = dec_data.get("result_snapshot") or {}
                    prop_out = snap.get("proposal") or {}
                    return {
                        "candidate_id": str(row.id),
                        "external_id": row.external_id,
                        "mode": row.mode,
                        "status": row.status,
                        "itinerary_version": snap.get("itinerary_version", run.itinerary_version),
                        "content_hash": snap.get("content_hash", run.content_hash),
                        "approval_status": snap.get("approval_status", run.approval_status),
                        "is_booking_confirmed": False,
                        "transfer_estimate": row.transfer_estimate,
                        "budget_breakdown": prop_out.get("budget_breakdown"),
                    }
                raise DecisionError(
                    "idempotency_key_conflict",
                    "Idempotency key was already used with a different transport selection",
                    409,
                )

    now = _utcnow()
    if now - cand.retrieved_at > timedelta(hours=DEFAULT_TRANSPORT_STALE_HOURS):
        row.status = "expired"
        row.updated_at = now
        await session.flush()
        raise DecisionError(
            "transport_candidate_expired",
            "Transport candidate data is stale and must be refreshed before selection.",
            409,
        )

    dep_date = cand.departure_time.astimezone(INDIA_TZ).date()
    if not (trip.departure_date <= dep_date <= trip.return_date):
        raise DecisionError(
            "transport_date_conflict",
            f"Transport departure date {dep_date} is outside trip window {trip.departure_date}..{trip.return_date}.",
            422,
        )

    ret_leg: TransportLegConstraint | None = None
    if return_candidate_id is not None:
        ret_row = await session.scalar(
            select(TripTransportCandidate)
            .where(
                TripTransportCandidate.id == return_candidate_id,
                TripTransportCandidate.trip_id == trip_id,
            )
            .with_for_update()
        )
        if ret_row is None:
            raise DecisionError(
                "transport_candidate_not_found", "Return transport candidate not found", 404
            )
        ret_cand = _CANDIDATE_ADAPTER.validate_python(ret_row.payload)
        ret_leg = _to_leg_constraint(
            ret_cand,
            row_id=ret_row.id,
            origin_city=trip.destination,
            dest_city=trip.origin,
            passengers=trip.travellers,
        )

    proposal_obj = (
        ItineraryProposal.model_validate(run.proposal) if run.proposal else None
    )
    hotel = proposal_obj.hotel_origin if proposal_obj else None
    transfer_est = await estimate_terminal_transfers(
        cand,
        destination=trip.destination,
        hotel=hotel,
    )
    transfer_minutes: int | None = None
    if transfer_est.status == "complete" and transfer_est.legs:
        first_dur = transfer_est.legs[0].duration_seconds
        if first_dur is not None:
            transfer_minutes = int(ceil(first_dur / 60.0))

    outbound_leg = _to_leg_constraint(
        cand,
        row_id=row.id,
        origin_city=trip.origin,
        dest_city=trip.destination,
        passengers=trip.travellers,
    )
    dep_buf = 90 if cand.mode == "flight" else 30
    timeline = TransportTimeline(
        outbound=outbound_leg,
        return_leg=ret_leg,
        transfer_duration_minutes=transfer_minutes,
        return_transfer_duration_minutes=transfer_minutes,
        transfer_cost_paise=None,
        transfer_cost_provenance="unknown",
        arrival_buffer_minutes=30,
        departure_buffer_minutes=dep_buf,
    )

    mod = ItineraryModification(operation="set_transport", transport_timeline=timeline)
    eff_key = idempotency_key or f"transport-select-{row.id}-v{run.itinerary_version}"
    snapshot = await record_decision(
        session,
        run.workflow_id,
        DecisionRequest(
            itinerary_version=run.itinerary_version,
            content_hash=run.content_hash,
            decision="modify",
            feedback=f"Select {cand.mode}: {cand.candidate_id}",
            modifications=[mod],
            idempotency_key=eff_key,
        ),
        manage_transaction=False,
    )

    # Mark this candidate selected, previous selected as compared
    all_rows = (
        await session.scalars(
            select(TripTransportCandidate).where(
                TripTransportCandidate.trip_id == trip_id
            )
        )
    ).all()
    for item in all_rows:
        if item.id == row.id or item.id == return_candidate_id:
            item.status = "selected"
            item.transfer_estimate = transfer_est.model_dump(mode="json")
            item.updated_at = now
        elif item.status == "selected":
            item.status = "compared"
            item.updated_at = now

    await session.flush()
    prop_out = snapshot.get("proposal") or {}
    return {
        "candidate_id": str(row.id),
        "external_id": row.external_id,
        "mode": row.mode,
        "status": row.status,
        "itinerary_version": snapshot["itinerary_version"],
        "content_hash": snapshot["content_hash"],
        "approval_status": snapshot["approval_status"],
        "is_booking_confirmed": False,
        "transfer_estimate": transfer_est.model_dump(mode="json"),
        "budget_breakdown": prop_out.get("budget_breakdown"),
    }
