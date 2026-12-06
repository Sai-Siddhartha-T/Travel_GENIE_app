"""Persistence and HITL selection helpers for hotel/restaurant candidates (Milestone 7.6)."""

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.trip_candidate import TripHospitalityCandidate
from app.db.models.workflow_run import WorkflowRun
from app.schemas.hospitality import HotelCandidate, RestaurantCandidate
from app.schemas.modification import ItineraryModification
from app.schemas.travel import HotelOrigin
from app.schemas.workflow import DecisionRequest
from app.services.decisions import DecisionError, record_decision


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def upsert_hospitality_candidates(
    session: AsyncSession,
    *,
    trip_id: UUID,
    workflow_id: UUID,
    candidate_type: Literal["hotel", "restaurant"],
    candidates: list[HotelCandidate | RestaurantCandidate],
    status: str = "discovered",
) -> list[TripHospitalityCandidate]:
    """Persist or update hotel/restaurant candidates with provenance."""
    now = _utcnow()
    saved: list[TripHospitalityCandidate] = []
    for cand in candidates:
        ext_id = cand.hotel_id if isinstance(cand, HotelCandidate) else cand.place_id
        existing = await session.scalar(
            select(TripHospitalityCandidate).where(
                TripHospitalityCandidate.trip_id == trip_id,
                TripHospitalityCandidate.candidate_type == candidate_type,
                TripHospitalityCandidate.external_id == ext_id,
            )
        )
        payload = cand.model_dump(mode="json")
        prov = {
            "source": cand.source,
            "retrieved_at": cand.retrieved_at.isoformat(),
        }
        if existing is not None:
            existing.name = cand.name
            existing.payload = payload
            existing.provenance = prov
            if existing.status not in ("selected",):
                existing.status = status
            existing.updated_at = now
            saved.append(existing)
        else:
            row = TripHospitalityCandidate(
                id=uuid4(),
                trip_id=trip_id,
                workflow_id=workflow_id,
                candidate_type=candidate_type,
                external_id=ext_id,
                name=cand.name,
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


async def list_hospitality_candidates(
    session: AsyncSession,
    trip_id: UUID,
    *,
    candidate_type: Literal["hotel", "restaurant"] | None = None,
) -> list[TripHospitalityCandidate]:
    stmt = select(TripHospitalityCandidate).where(
        TripHospitalityCandidate.trip_id == trip_id
    )
    if candidate_type is not None:
        stmt = stmt.where(TripHospitalityCandidate.candidate_type == candidate_type)
    stmt = stmt.order_by(TripHospitalityCandidate.updated_at.desc())
    return list((await session.scalars(stmt)).all())


async def select_hotel_candidate_for_trip(
    session: AsyncSession,
    *,
    trip_id: UUID,
    candidate_id: UUID,
) -> tuple[TripHospitalityCandidate, dict]:
    """Select a persisted hotel candidate and apply it via record_decision + CP-SAT."""
    row = await session.scalar(
        select(TripHospitalityCandidate)
        .where(
            TripHospitalityCandidate.id == candidate_id,
            TripHospitalityCandidate.trip_id == trip_id,
            TripHospitalityCandidate.candidate_type == "hotel",
        )
        .with_for_update()
    )
    if row is None:
        raise DecisionError("hotel_candidate_not_found", "Hotel candidate not found", 404)

    run = await session.scalar(
        select(WorkflowRun)
        .where(WorkflowRun.trip_id == trip_id)
        .with_for_update()
    )
    if run is None or not run.content_hash:
        raise DecisionError("invalid_workflow_state", "Workflow has no active proposal", 409)

    cand = HotelCandidate.model_validate(row.payload)
    nightly_paise = None
    if cand.price_paise is not None and cand.price_basis == "per_night":
        nightly_paise = cand.price_paise
    elif (
        cand.price_paise is not None
        and cand.price_basis == "total_stay"
        and cand.check_in_date
        and cand.check_out_date
    ):
        nights = max(1, (cand.check_out_date - cand.check_in_date).days)
        nightly_paise = int(round(cand.price_paise / nights))

    hotel_origin = HotelOrigin(
        name=cand.name,
        hotel_ref=cand.hotel_id,
        latitude=cand.latitude,
        longitude=cand.longitude,
        address=cand.address,
        check_in_date=cand.check_in_date,
        check_out_date=cand.check_out_date,
        provenance="verified_provider" if cand.source == "serpapi_hotels" else "user_provided",
        estimated_nightly_cost_paise=nightly_paise,
        cost_provenance="quoted" if nightly_paise is not None and cand.price_verification == "provider_reported" else "unknown",
    )

    mod = ItineraryModification(operation="set_hotel", hotel=hotel_origin)
    snapshot = await record_decision(
        session,
        run.workflow_id,
        DecisionRequest(
            itinerary_version=run.itinerary_version,
            content_hash=run.content_hash,
            decision="modify",
            feedback=f"Select hotel: {cand.name}",
            modifications=[mod],
            idempotency_key=f"hotel-select-{row.id}-v{run.itinerary_version}",
        ),
        manage_transaction=False,
    )

    # Mark previous selected hotels as 'compared' and this one as 'selected'
    all_hotels = (
        await session.scalars(
            select(TripHospitalityCandidate).where(
                TripHospitalityCandidate.trip_id == trip_id,
                TripHospitalityCandidate.candidate_type == "hotel",
            )
        )
    ).all()
    now = _utcnow()
    for h in all_hotels:
        if h.id == row.id:
            h.status = "selected"
            h.updated_at = now
        elif h.status == "selected":
            h.status = "compared"
            h.updated_at = now
    await session.flush()
    return row, snapshot
