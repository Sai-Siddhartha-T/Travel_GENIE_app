"""API routes for trips, workflows, itineraries and HITL decisions."""

from datetime import date
import hashlib
import hmac
import logging
import os
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.db.engine import async_session_factory
from app.db.health import check_database
from app.db.models.human_decision import HumanDecision
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.trip import Trip
from app.db.models.workflow_run import WorkflowRun
from app.schemas.workflow import (
    DecisionRequest,
    DecisionResponse,
    HealthResponse,
    ItineraryResponse,
    ItineraryVersionSummary,
    ReadyResponse,
    TripCreateRequest,
    TripCreateResponse,
    TripResponse,
    WorkflowSummary,
)
from app.schemas.conversation import (
    ConversationMessageCreateRequest,
    ConversationMessageCreateResponse,
    ConversationResponse,
    PendingModificationConfirmRequest,
    PendingModificationOut,
)
from app.services.conversation import get_conversation_history, submit_user_message
from app.tools.transport_providers import get_flight_provider
from app.workflows.conversation_graph import run_conversation_turn
from app.services.decisions import DecisionError, record_decision
from app.services.pending_modifications import (
    PendingModificationError,
    cancel_pending_modification,
    confirm_and_execute_pending_modification,
    list_pending_modifications_for_trip,
    serialize_pending_modification,
)
from app.schemas.hospitality import (
    HotelSearchCriteria,
    RankedHotel,
    RankedRestaurant,
    RestaurantSearchCriteria,
    TripHospitalityCandidateOut,
)
from app.schemas.transport import (
    TransportMode,
    TransportSearchCriteria,
    TransportSearchResponse,
    TripTransportCandidateOut,
)
from app.db.models.booking import BookingProposal, PaymentAttempt, RefundRecord
from app.core.config import settings
from app.providers.razorpay import RazorpayClient, RazorpayError, load_razorpay_config
from app.schemas.booking import (
    BookingAuthorizationOut,
    BookingAuthorizationRequest,
    BookingProposalCreateRequest,
    BookingProposalOut,
    BookingRevokeRequest,
    BookingStatusSummaryOut,
    PaymentAttemptOut,
    RazorpayCheckoutConfigOut,
    RazorpayCheckoutVerifyRequest,
    RazorpayOrderCreateRequest,
    RazorpayRefundRequest,
    ReconciliationResult,
    RefundRecordOut,
    WebhookIngestResponse,
)
from app.services.booking_foundation import (
    BookingError,
    authorize_booking_proposal,
    create_booking_proposal,
    get_booking_status_summary,
    revoke_booking_proposal,
)
from app.services.booking_webhooks import ingest_provider_webhook
from app.services.razorpay_payments import (
    create_razorpay_order_for_proposal,
    reconcile_razorpay_payment,
    reconcile_razorpay_refund,
    request_razorpay_refund,
    verify_razorpay_checkout_completion,
)
from app.schemas.route import Point
from app.schemas.travel import TravelRequest
from app.services.hotel_intelligence import discover_hotels, rank_hotels
from app.services.hospitality_store import (
    list_hospitality_candidates,
    select_hotel_candidate_for_trip,
    upsert_hospitality_candidates,
)
from app.services.restaurant_intelligence import discover_restaurants, rank_restaurants
from app.services.transport_intelligence import search_intercity_transport
from app.services.transport_store import (
    list_transport_candidates,
    select_transport_candidate_for_trip,
    upsert_transport_candidates,
)
from app.tools.providers import ProviderError
from app.services.validation import (
    DomesticTravelError,
    TripConstraintError,
    validate_trip_constraints,
)
from app.workflows.runtime import WorkflowRuntime

router = APIRouter()
logger = logging.getLogger("travel_genie.readiness")

ACCESS_TOKEN_HEADER = "X-Trip-Access-Token"


def _hash_access_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _require_trip_access(request: Request, trip: Trip) -> None:
    """Enforce the guest ownership boundary for a trip and its workflow."""
    if trip.access_token_hash is None:
        raise AppError(
            "trip_access_not_configured",
            "Trip access token is not configured for this trip",
            403,
        )
    supplied = request.headers.get(ACCESS_TOKEN_HEADER)
    if not supplied:
        raise AppError(
            "missing_access_token",
            f"{ACCESS_TOKEN_HEADER} header is required",
            401,
        )
    if not hmac.compare_digest(trip.access_token_hash, _hash_access_token(supplied)):
        raise AppError("invalid_access_token", "Trip access token is invalid", 403)


async def get_session():
    async with async_session_factory() as session:
        yield session


def get_runtime(request: Request) -> WorkflowRuntime:
    runtime = getattr(request.app.state, "workflow_runtime", None)
    if runtime is None:
        raise AppError("runtime_unavailable", "Workflow runtime is not initialized", 503)
    return runtime


async def _get_trip(session: AsyncSession, trip_id: UUID) -> Trip:
    trip = await session.get(Trip, trip_id)
    if trip is None:
        raise AppError("trip_not_found", "Trip not found", 404)
    return trip


async def _get_run_for_trip(session: AsyncSession, trip: Trip) -> WorkflowRun:
    run = await session.scalar(
        select(WorkflowRun).where(WorkflowRun.trip_id == trip.id)
    )
    if run is None:
        raise AppError("workflow_not_found", "Workflow not found for this trip", 404)
    if run.workflow_id != trip.workflow_id:
        raise AppError(
            "workflow_trip_mismatch",
            "Workflow is not bound to its authoritative trip",
            500,
        )
    return run


def _workflow_summary(run: WorkflowRun, snapshot: dict) -> WorkflowSummary:
    return WorkflowSummary(
        workflow_id=run.workflow_id,
        trip_id=run.trip_id,
        status=run.status,
        workflow_status=run.status,
        approval_status=run.approval_status,
        itinerary_version=run.itinerary_version,
        content_hash=run.content_hash,
        proposal=run.proposal,
        final_itinerary=run.final_itinerary,
        human_feedback=list(run.human_feedback),
        interrupted=bool(snapshot.get("interrupted")),
        next_nodes=[str(node) for node in snapshot.get("next", [])],
    )


@router.post("/api/trips", response_model=TripCreateResponse, status_code=202)
async def create_trip(
    payload: TripCreateRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> TripCreateResponse:
    try:
        validate_trip_constraints(payload)
    except (DomesticTravelError, TripConstraintError) as exc:
        raise AppError("invalid_trip_request", str(exc), 422) from exc

    access_token = secrets.token_urlsafe(32)
    access_token_hash = _hash_access_token(access_token)
    workflow_id = await runtime.start_workflow(
        payload, access_token_hash=access_token_hash
    )
    run = await session.get(WorkflowRun, workflow_id)
    if run is None:
        raise AppError(
            "workflow_not_created",
            "Workflow did not reach the persistence boundary",
            500,
        )
    trip = await session.get(Trip, run.trip_id)
    if trip is None:
        raise AppError("trip_not_created", "Trip was not created", 500)
    return TripCreateResponse(
        trip_id=trip.id,
        workflow_id=run.workflow_id,
        status=trip.status,
        workflow_status=run.status,
        approval_status=run.approval_status,
        itinerary_version=run.itinerary_version,
        content_hash=run.content_hash,
        proposal=run.proposal,
        access_token=access_token,
    )


@router.get("/api/trips/{trip_id}", response_model=TripResponse)
async def get_trip(
    trip_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> TripResponse:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    run = await _get_run_for_trip(session, trip)
    snapshot = await runtime.snapshot(run.workflow_id)
    return TripResponse(
        trip_id=trip.id,
        workflow_id=run.workflow_id,
        status=trip.status,
        trip_mode=getattr(trip, "trip_mode", "city_to_city"),
        origin=trip.origin,
        destination=trip.destination,
        departure_date=trip.departure_date,
        return_date=trip.return_date,
        travellers=trip.travellers,
        budget=trip.budget,
        currency=trip.currency,
        workflow=_workflow_summary(run, snapshot),
    )


@router.get("/api/trips/{trip_id}/workflow", response_model=WorkflowSummary)
async def get_trip_workflow(
    trip_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> WorkflowSummary:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    run = await _get_run_for_trip(session, trip)
    snapshot = await runtime.snapshot(run.workflow_id)
    return _workflow_summary(run, snapshot)


@router.get("/api/trips/{trip_id}/itinerary", response_model=ItineraryResponse)
async def get_trip_itinerary(
    trip_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> ItineraryResponse:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    run = await _get_run_for_trip(session, trip)
    rows = (
        await session.scalars(
            select(ItineraryVersion)
            .where(ItineraryVersion.workflow_id == run.workflow_id)
            .order_by(ItineraryVersion.version)
        )
    ).all()
    return ItineraryResponse(
        workflow_id=run.workflow_id,
        current_version=run.itinerary_version,
        content_hash=run.content_hash,
        proposal=run.proposal,
        versions=[
            ItineraryVersionSummary(
                version=row.version,
                content_hash=row.content_hash,
                proposal=row.proposal,
            )
            for row in rows
        ],
    )


@router.post(
    "/api/workflows/{workflow_id}/decisions",
    response_model=DecisionResponse,
)
async def submit_decision(
    workflow_id: UUID,
    payload: DecisionRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> DecisionResponse:
    run = await session.get(WorkflowRun, workflow_id)
    if run is None:
        raise AppError("workflow_not_found", "Workflow not found", 404)
    trip = await session.get(Trip, run.trip_id)
    if trip is None:
        raise AppError(
            "workflow_trip_mismatch",
            "Workflow is not bound to its authoritative trip",
            500,
        )
    _require_trip_access(request, trip)

    # The authorization reads above autobegin a transaction. Close it before
    # record_decision opens its own atomic unit of work.
    await session.rollback()

    try:
        recorded_snapshot = await record_decision(session, workflow_id, payload)
    except DecisionError as exc:
        raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc

    existing_dec = await session.get(
        HumanDecision, (workflow_id, payload.itinerary_version)
    )
    is_already_resumed = (
        existing_dec is not None and existing_dec.resume_status == "resumed"
    )
    await session.rollback()
    if is_already_resumed:
        return DecisionResponse(
            workflow_id=workflow_id,
            status=recorded_snapshot["status"],
            workflow_status=recorded_snapshot["status"],
            approval_status=recorded_snapshot["approval_status"],
            itinerary_version=recorded_snapshot["itinerary_version"],
            content_hash=recorded_snapshot["content_hash"],
            interrupted=True,
            resume_status="resumed",
        )

    resume_status = "resumed"
    try:
        await runtime.resume(workflow_id, payload.model_dump(mode="json"))
    except Exception:  # noqa: BLE001 - decision is durable; resume is outbox work
        logger.exception(
            "decision_resume_pending",
            extra={
                "request_id": getattr(request.state, "request_id", None),
                "workflow_id": str(workflow_id),
                "itinerary_version": payload.itinerary_version,
            },
        )
        resume_status = "pending"
        response.status_code = 202

    run = await session.get(WorkflowRun, workflow_id)
    if run is None:
        raise AppError("workflow_not_found", "Workflow not found", 404)
    await session.refresh(run)
    decision = await session.get(
        HumanDecision, (workflow_id, payload.itinerary_version)
    )
    if decision is not None and decision.resume_status in ("pending", "error"):
        resume_status = decision.resume_status
        response.status_code = 202
    snapshot = await runtime.snapshot(workflow_id)
    return DecisionResponse(
        workflow_id=run.workflow_id,
        status=run.status,
        workflow_status=run.status,
        approval_status=run.approval_status,
        itinerary_version=run.itinerary_version,
        content_hash=run.content_hash,
        interrupted=bool(snapshot.get("interrupted")),
        resume_status=resume_status,
    )


@router.get("/api/trips/{trip_id}/conversation", response_model=ConversationResponse)
async def get_trip_conversation(
    trip_id: UUID,
    request: Request,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
) -> ConversationResponse:
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    return await get_conversation_history(session, trip_id, limit=limit, offset=offset)


@router.post(
    "/api/trips/{trip_id}/conversation/messages",
    response_model=ConversationMessageCreateResponse,
    status_code=202,
)
async def post_trip_conversation_message(
    trip_id: UUID,
    payload: ConversationMessageCreateRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> ConversationMessageCreateResponse:
    workflow_id_to_resume: UUID | None = None
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        res = await submit_user_message(session, trip_id, payload)
        if res.status == "accepted":
            final_status, assistant_id = await run_conversation_turn(
                session,
                trip_id,
                res.conversation_id,
                res.message_id,
                payload.content,
            )
            res.status = final_status  # type: ignore[assignment]
            res.assistant_message_id = assistant_id
            run = await session.scalar(
                select(WorkflowRun).where(WorkflowRun.trip_id == trip_id)
            )
            if run is not None and run.status == "decision_pending_resume":
                workflow_id_to_resume = run.workflow_id

    if workflow_id_to_resume is not None:
        latest_dec = await session.scalar(
            select(HumanDecision)
            .where(HumanDecision.workflow_id == workflow_id_to_resume)
            .order_by(HumanDecision.itinerary_version.desc())
            .limit(1)
        )
        if latest_dec is not None:
            resume_payload = {
                k: v
                for k, v in (latest_dec.decision or {}).items()
                if k not in ("request_hash", "result_snapshot")
            }
            try:
                await runtime.resume(workflow_id_to_resume, resume_payload)
            except Exception:  # noqa: BLE001 - decision is durable; resume is outbox work
                logger.exception(
                    "chat_modification_resume_pending",
                    extra={"workflow_id": str(workflow_id_to_resume)},
                )
    return res


@router.get(
    "/api/trips/{trip_id}/conversation/modifications",
    response_model=list[PendingModificationOut],
)
async def get_trip_pending_modifications(
    trip_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> list[PendingModificationOut]:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    rows = await list_pending_modifications_for_trip(session, trip_id)
    return [PendingModificationOut.model_validate(serialize_pending_modification(r)) for r in rows]


@router.post(
    "/api/trips/{trip_id}/conversation/modifications/{proposal_id}/confirm",
    response_model=PendingModificationOut,
)
async def confirm_trip_pending_modification(
    trip_id: UUID,
    proposal_id: UUID,
    request: Request,
    payload: PendingModificationConfirmRequest | None = None,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> PendingModificationOut:
    await session.rollback()
    workflow_id_to_resume: UUID | None = None
    pending_err: PendingModificationError | None = None
    res: dict = {}
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        try:
            res = await confirm_and_execute_pending_modification(
                session,
                proposal_id,
                trip_id=trip_id,
                expected_version=payload.itinerary_version if payload else None,
                expected_hash=payload.content_hash if payload else None,
                raise_on_failure=True,
            )
        except PendingModificationError as exc:
            pending_err = exc
        if pending_err is None and not res.get("idempotent_replay"):
            run = await session.scalar(
                select(WorkflowRun).where(WorkflowRun.trip_id == trip_id)
            )
            if run is not None and run.status == "decision_pending_resume":
                workflow_id_to_resume = run.workflow_id

    if pending_err is not None:
        raise AppError(
            pending_err.code,
            pending_err.message,
            pending_err.status_code,
            pending_err.details,
        ) from pending_err

    if workflow_id_to_resume is not None:
        latest_dec = await session.scalar(
            select(HumanDecision)
            .where(HumanDecision.workflow_id == workflow_id_to_resume)
            .order_by(HumanDecision.itinerary_version.desc())
            .limit(1)
        )
        if latest_dec is not None:
            resume_payload = {
                k: v
                for k, v in (latest_dec.decision or {}).items()
                if k not in ("request_hash", "result_snapshot")
            }
            try:
                await runtime.resume(workflow_id_to_resume, resume_payload)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "pending_modification_resume_pending",
                    extra={"workflow_id": str(workflow_id_to_resume)},
                )
    return PendingModificationOut.model_validate(
        {k: v for k, v in res.items() if k not in ("idempotent_replay", "snapshot")}
    )


@router.post(
    "/api/trips/{trip_id}/conversation/modifications/{proposal_id}/cancel",
    response_model=PendingModificationOut,
)
async def cancel_trip_pending_modification(
    trip_id: UUID,
    proposal_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> PendingModificationOut:
    await session.rollback()
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        try:
            pm = await cancel_pending_modification(
                session, proposal_id, trip_id=trip_id
            )
        except PendingModificationError as exc:
            raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc
        return PendingModificationOut.model_validate(serialize_pending_modification(pm))


@router.post(
    "/api/trips/{trip_id}/hotels/discover",
    response_model=list[RankedHotel],
)
async def discover_trip_hotels(
    trip_id: UUID,
    criteria: HotelSearchCriteria,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> list[RankedHotel]:
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        run = await _get_run_for_trip(session, trip)
        travel_req = TravelRequest(
            origin=trip.origin or trip.destination,
            destination=trip.destination,
            departure_date=trip.departure_date,
            return_date=trip.return_date,
            travellers=trip.travellers,
            interests=trip.interests,
            budget=float(trip.budget),
            currency=trip.currency,
        )
        anchor_points: list[Point] = []
        if isinstance(run.proposal, dict):
            for v in run.proposal.get("visits") or []:
                if isinstance(v, dict) and v.get("latitude") is not None and v.get("longitude") is not None:
                    if not criteria.near_place_id or v.get("place_id") == criteria.near_place_id:
                        anchor_points.append(Point(latitude=v["latitude"], longitude=v["longitude"]))
        try:
            candidates = await discover_hotels(criteria, trip=travel_req)
        except (ProviderError, ValueError) as exc:
            raise AppError("hotel_discovery_failed", str(exc), 502) from exc
        ranked = rank_hotels(
            candidates, trip=travel_req, anchor_points=anchor_points, criteria=criteria
        )
        if candidates:
            await upsert_hospitality_candidates(
                session,
                trip_id=trip_id,
                workflow_id=run.workflow_id,
                candidate_type="hotel",
                candidates=candidates,
                status="recommended" if ranked else "discovered",
            )
        return ranked


@router.post(
    "/api/trips/{trip_id}/hotels/{candidate_id}/select",
    response_model=DecisionResponse,
)
async def select_trip_hotel(
    trip_id: UUID,
    candidate_id: UUID,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> DecisionResponse:
    await session.rollback()
    workflow_id_to_resume: UUID | None = None
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        try:
            _, snapshot = await select_hotel_candidate_for_trip(
                session, trip_id=trip_id, candidate_id=candidate_id
            )
        except DecisionError as exc:
            raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc
        workflow_id_to_resume = UUID(snapshot["workflow_id"])

    resume_status = "resumed"
    latest_dec = await session.scalar(
        select(HumanDecision)
        .where(HumanDecision.workflow_id == workflow_id_to_resume)
        .order_by(HumanDecision.itinerary_version.desc())
        .limit(1)
    )
    if latest_dec is not None:
        resume_payload = {
            k: v
            for k, v in (latest_dec.decision or {}).items()
            if k not in ("request_hash", "result_snapshot")
        }
        try:
            await runtime.resume(workflow_id_to_resume, resume_payload)
        except Exception:  # noqa: BLE001
            resume_status = "pending"
            response.status_code = 202

    run = await session.get(WorkflowRun, workflow_id_to_resume)
    assert run is not None
    await session.refresh(run)
    return DecisionResponse(
        workflow_id=run.workflow_id,
        status=run.status,
        workflow_status=run.status,
        approval_status=run.approval_status,
        itinerary_version=run.itinerary_version,
        content_hash=run.content_hash,
        interrupted=True,
        resume_status=resume_status,
    )


@router.post(
    "/api/trips/{trip_id}/restaurants/discover",
    response_model=list[RankedRestaurant],
)
async def discover_trip_restaurants(
    trip_id: UUID,
    criteria: RestaurantSearchCriteria,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> list[RankedRestaurant]:
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        run = await _get_run_for_trip(session, trip)
        travel_req = TravelRequest(
            origin=trip.origin or trip.destination,
            destination=trip.destination,
            departure_date=trip.departure_date,
            return_date=trip.return_date,
            travellers=trip.travellers,
            interests=trip.interests,
            budget=float(trip.budget),
            currency=trip.currency,
        )
        anchor_points: list[Point] = []
        day_date = None
        if isinstance(run.proposal, dict):
            for v in run.proposal.get("visits") or []:
                if not isinstance(v, dict):
                    continue
                if criteria.near_place_id and v.get("place_id") != criteria.near_place_id:
                    continue
                if criteria.day is not None and v.get("day") != criteria.day:
                    continue
                if v.get("latitude") is not None and v.get("longitude") is not None:
                    anchor_points.append(Point(latitude=v["latitude"], longitude=v["longitude"]))
                    if day_date is None and v.get("date"):
                        day_date = v["date"]
        center = anchor_points[0] if anchor_points else None
        try:
            candidates = await discover_restaurants(
                criteria, trip=travel_req, center=center
            )
        except (ProviderError, ValueError) as exc:
            raise AppError("restaurant_discovery_failed", str(exc), 502) from exc
        ranked = rank_restaurants(
            candidates, anchor_points=anchor_points, criteria=criteria
        )
        if candidates:
            await upsert_hospitality_candidates(
                session,
                trip_id=trip_id,
                workflow_id=run.workflow_id,
                candidate_type="restaurant",
                candidates=candidates,
                status="recommended" if ranked else "discovered",
            )
        return ranked


@router.get(
    "/api/trips/{trip_id}/hospitality/candidates",
    response_model=list[TripHospitalityCandidateOut],
)
async def get_trip_hospitality_candidates(
    trip_id: UUID,
    request: Request,
    candidate_type: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[TripHospitalityCandidateOut]:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    rows = await list_hospitality_candidates(
        session,
        trip_id,
        candidate_type=candidate_type,  # type: ignore[arg-type]
    )
    return [
        TripHospitalityCandidateOut(
            id=r.id,
            trip_id=r.trip_id,
            workflow_id=r.workflow_id,
            candidate_type=r.candidate_type,  # type: ignore[arg-type]
            external_id=r.external_id,
            name=r.name,
            status=r.status,  # type: ignore[arg-type]
            payload=r.payload,
            provenance=r.provenance,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.post(
    "/api/trips/{trip_id}/transport/search",
    response_model=TransportSearchResponse,
)
async def search_trip_transport(
    trip_id: UUID,
    criteria: TransportSearchCriteria,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> TransportSearchResponse:
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        run = await _get_run_for_trip(session, trip)
        travel_req = TravelRequest(
            origin=trip.origin or trip.destination,
            destination=trip.destination,
            departure_date=trip.departure_date,
            return_date=trip.return_date,
            travellers=trip.travellers,
            interests=trip.interests,
            budget=float(trip.budget),
            currency=trip.currency,
        )
        res = await search_intercity_transport(criteria, trip=travel_req)
        cands = [opt.candidate for opt in res.ranked_options]
        if cands:
            await upsert_transport_candidates(
                session,
                trip_id=trip_id,
                workflow_id=run.workflow_id,
                candidates=cands,
                status="recommended",
            )
        return res


@router.get("/api/flights/search")
async def search_india_flights(
    origin: str,
    destination: str,
    travel_date: date,
    passengers: int = 1,
) -> dict:
    """Search live SerpApi Google Flights for any route across India."""
    provider = get_flight_provider()
    try:
        flights = await provider.search_flights(
            origin=origin,
            destination=destination,
            travel_date=travel_date,
            passengers=max(1, min(passengers, 9)),
        )
        return {
            "origin": origin,
            "destination": destination,
            "travel_date": travel_date.isoformat(),
            "flights": [f.model_dump(mode="json") for f in flights],
        }
    except Exception as exc:
        return {
            "origin": origin,
            "destination": destination,
            "travel_date": travel_date.isoformat(),
            "flights": [],
            "error": str(exc),
        }


@router.post(
    "/api/trips/{trip_id}/transport/{candidate_id}/select",
)
async def select_trip_transport(
    trip_id: UUID,
    candidate_id: UUID,
    request: Request,
    return_candidate_id: UUID | None = None,
    idempotency_key: str | None = None,
    session: AsyncSession = Depends(get_session),
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> dict:
    await session.rollback()
    workflow_id_to_resume: UUID | None = None
    result: dict = {}
    async with session.begin():
        trip = await _get_trip(session, trip_id)
        _require_trip_access(request, trip)
        try:
            result = await select_transport_candidate_for_trip(
                session,
                trip_id=trip_id,
                candidate_id=candidate_id,
                return_candidate_id=return_candidate_id,
                idempotency_key=idempotency_key,
            )
        except DecisionError as exc:
            raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc
        run = await session.scalar(
            select(WorkflowRun).where(WorkflowRun.trip_id == trip_id)
        )
        if run is not None and run.status == "decision_pending_resume":
            workflow_id_to_resume = run.workflow_id

    if workflow_id_to_resume is not None:
        latest_dec = await session.scalar(
            select(HumanDecision)
            .where(HumanDecision.workflow_id == workflow_id_to_resume)
            .order_by(HumanDecision.itinerary_version.desc())
            .limit(1)
        )
        if latest_dec is not None:
            resume_payload = {
                k: v
                for k, v in (latest_dec.decision or {}).items()
                if k not in ("request_hash", "result_snapshot")
            }
            try:
                await runtime.resume(workflow_id_to_resume, resume_payload)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "transport_select_resume_pending",
                    extra={"workflow_id": str(workflow_id_to_resume)},
                )
    return result


@router.get(
    "/api/trips/{trip_id}/transport/candidates",
    response_model=list[TripTransportCandidateOut],
)
async def get_trip_transport_candidates(
    trip_id: UUID,
    request: Request,
    mode: TransportMode | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[TripTransportCandidateOut]:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    rows = await list_transport_candidates(session, trip_id, mode=mode)
    return [
        TripTransportCandidateOut(
            id=r.id,
            trip_id=r.trip_id,
            workflow_id=r.workflow_id,
            mode=r.mode,  # type: ignore[arg-type]
            external_id=r.external_id,
            status=r.status,  # type: ignore[arg-type]
            payload=r.payload,
            transfer_estimate=r.transfer_estimate,
            provenance=r.provenance,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.post(
    "/api/trips/{trip_id}/booking/proposals",
    response_model=BookingProposalOut,
    status_code=201,
)
async def create_trip_booking_proposal(
    trip_id: UUID,
    body: BookingProposalCreateRequest,
    request: Request,
) -> BookingProposalOut:
    async with async_session_factory() as session:
        async with session.begin():
            trip = await _get_trip(session, trip_id)
            _require_trip_access(request, trip)
            try:
                if body.provider_id == "hotelbeds_test":
                    raise AppError("supplier_quote_required", "Select a Hotelbeds rate first.")
                proposal = await create_booking_proposal(session, trip_id, body)
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc
            await session.refresh(proposal)
            return BookingProposalOut.model_validate(proposal)


@router.get(
    "/api/trips/{trip_id}/booking/proposals",
    response_model=list[BookingProposalOut],
)
async def list_trip_booking_proposals(
    trip_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> list[BookingProposalOut]:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    rows = (
        await session.execute(
            select(BookingProposal)
            .where(BookingProposal.trip_id == trip_id)
            .order_by(BookingProposal.created_at.desc())
        )
    ).scalars().all()
    return [BookingProposalOut.model_validate(r) for r in rows]


@router.get(
    "/api/trips/{trip_id}/booking/proposals/{proposal_id}",
    response_model=BookingProposalOut,
)
async def get_trip_booking_proposal(
    trip_id: UUID,
    proposal_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> BookingProposalOut:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    proposal = await session.get(BookingProposal, proposal_id)
    if proposal is None or proposal.trip_id != trip_id:
        raise AppError("booking_proposal_not_found", "BookingProposal not found", 404)
    return BookingProposalOut.model_validate(proposal)


@router.post(
    "/api/trips/{trip_id}/booking/proposals/{proposal_id}/authorize",
    response_model=BookingAuthorizationOut,
)
async def authorize_trip_booking_proposal(
    trip_id: UUID,
    proposal_id: UUID,
    body: BookingAuthorizationRequest,
    request: Request,
) -> BookingAuthorizationOut:
    async with async_session_factory() as session:
        async with session.begin():
            trip = await _get_trip(session, trip_id)
            _require_trip_access(request, trip)
            try:
                _proposal, auth, _attempt = await authorize_booking_proposal(
                    session, trip_id, proposal_id, body
                )
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc
            await session.refresh(auth)
            return BookingAuthorizationOut.model_validate(auth)


@router.post(
    "/api/trips/{trip_id}/booking/proposals/{proposal_id}/revoke",
    response_model=BookingProposalOut,
)
async def revoke_trip_booking_proposal(
    trip_id: UUID,
    proposal_id: UUID,
    body: BookingRevokeRequest,
    request: Request,
) -> BookingProposalOut:
    async with async_session_factory() as session:
        async with session.begin():
            trip = await _get_trip(session, trip_id)
            _require_trip_access(request, trip)
            try:
                proposal = await revoke_booking_proposal(
                    session, trip_id, proposal_id, body.reason
                )
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc
            await session.refresh(proposal)
            return BookingProposalOut.model_validate(proposal)


@router.get(
    "/api/trips/{trip_id}/booking/proposals/{proposal_id}/status",
    response_model=BookingStatusSummaryOut,
)
async def get_trip_booking_proposal_status(
    trip_id: UUID,
    proposal_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> BookingStatusSummaryOut:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    try:
        summary = await get_booking_status_summary(session, trip_id, proposal_id)
    except BookingError as exc:
        raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc
    return BookingStatusSummaryOut(**summary)


@router.post(
    "/api/webhooks/booking/{provider}",
    response_model=WebhookIngestResponse,
)
async def ingest_booking_webhook(
    provider: str,
    request: Request,
    x_booking_signature: str | None = Header(default=None, alias="X-Booking-Signature"),
    x_razorpay_signature: str | None = Header(default=None, alias="X-Razorpay-Signature"),
    x_razorpay_event_id: str | None = Header(default=None, alias="X-Razorpay-Event-Id"),
) -> WebhookIngestResponse:
    raw_body = await request.body()
    app_secrets = getattr(request.app.state, "booking_webhook_secrets", {}) or {}
    secret = (
        app_secrets.get(provider)
        or os.environ.get(f"BOOKING_WEBHOOK_SECRET_{provider.upper()}")
        or os.environ.get("BOOKING_WEBHOOK_SECRET")
    )
    if provider == "razorpay" and not secret:
        secret = (
            os.environ.get("RAZORPAY_WEBHOOK_SECRET")
            or (
                settings.razorpay_webhook_secret.get_secret_value()
                if settings.razorpay_webhook_secret
                else None
            )
        )
    signature = x_razorpay_signature if provider == "razorpay" and x_razorpay_signature else x_booking_signature
    async with async_session_factory() as session:
        async with session.begin():
            try:
                return await ingest_provider_webhook(
                    session,
                    provider=provider,
                    raw_body=raw_body,
                    signature_header=signature,
                    webhook_secret=secret,
                    event_id_header=x_razorpay_event_id,
                )
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc


def _get_razorpay_client(request: Request) -> RazorpayClient:
    override = getattr(request.app.state, "razorpay_client", None)
    if override is not None:
        return override
    try:
        cfg = load_razorpay_config()
    except RazorpayError as exc:
        raise AppError(exc.code, exc.message, exc.status_code) from exc
    return RazorpayClient(cfg)


@router.post(
    "/api/trips/{trip_id}/booking/proposals/{proposal_id}/payments/razorpay/order",
    response_model=RazorpayCheckoutConfigOut,
    status_code=201,
)
async def create_razorpay_payment_order(
    trip_id: UUID,
    proposal_id: UUID,
    body: RazorpayOrderCreateRequest,
    request: Request,
) -> RazorpayCheckoutConfigOut:
    rzp_client = _get_razorpay_client(request)
    async with async_session_factory() as session:
        async with session.begin():
            trip = await _get_trip(session, trip_id)
            _require_trip_access(request, trip)
            try:
                proposal = await session.get(BookingProposal, proposal_id)
                if proposal and proposal.provider_id == "hotelbeds_test" and rzp_client.config.mode != "test":
                    raise AppError("test_mode_required", "Hotelbeds sandbox requires Razorpay test mode.")
                _payment, checkout = await create_razorpay_order_for_proposal(
                    session,
                    trip_id=trip_id,
                    proposal_id=proposal_id,
                    idempotency_key=body.idempotency_key,
                    razorpay_client=rzp_client,
                )
                return checkout
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc


@router.post(
    "/api/trips/{trip_id}/booking/payments/razorpay/verify",
    response_model=PaymentAttemptOut,
)
async def verify_razorpay_checkout(
    trip_id: UUID,
    body: RazorpayCheckoutVerifyRequest,
    request: Request,
) -> PaymentAttemptOut:
    rzp_client = _get_razorpay_client(request)
    async with async_session_factory() as session:
        async with session.begin():
            trip = await _get_trip(session, trip_id)
            _require_trip_access(request, trip)
            try:
                payment = await verify_razorpay_checkout_completion(
                    session,
                    trip_id=trip_id,
                    payment_attempt_id=body.payment_attempt_id,
                    razorpay_order_id=body.razorpay_order_id,
                    razorpay_payment_id=body.razorpay_payment_id,
                    razorpay_signature=body.razorpay_signature,
                    razorpay_client=rzp_client,
                )
                return PaymentAttemptOut.model_validate(payment)
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc


@router.get(
    "/api/trips/{trip_id}/booking/payments/{payment_attempt_id}",
    response_model=PaymentAttemptOut,
)
async def get_booking_payment_status(
    trip_id: UUID,
    payment_attempt_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> PaymentAttemptOut:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    payment = await session.get(PaymentAttempt, payment_attempt_id)
    if payment is None:
        raise AppError("payment_attempt_not_found", "PaymentAttempt not found", 404)
    proposal = await session.get(BookingProposal, payment.booking_proposal_id)
    if proposal is None or proposal.trip_id != trip_id:
        raise AppError("payment_attempt_not_found", "PaymentAttempt not found", 404)
    return PaymentAttemptOut.model_validate(payment)


@router.post(
    "/api/trips/{trip_id}/booking/payments/{payment_attempt_id}/reconcile",
    response_model=ReconciliationResult,
)
async def reconcile_booking_payment(
    trip_id: UUID,
    payment_attempt_id: UUID,
    request: Request,
) -> ReconciliationResult:
    rzp_client = _get_razorpay_client(request)
    async with async_session_factory() as session:
        async with session.begin():
            trip = await _get_trip(session, trip_id)
            _require_trip_access(request, trip)
            payment = await session.get(PaymentAttempt, payment_attempt_id)
            if payment is None:
                raise AppError("payment_attempt_not_found", "PaymentAttempt not found", 404)
            proposal = await session.get(BookingProposal, payment.booking_proposal_id)
            if proposal is None or proposal.trip_id != trip_id:
                raise AppError("payment_attempt_not_found", "PaymentAttempt not found", 404)
            try:
                return await reconcile_razorpay_payment(
                    session,
                    payment_attempt_id=payment_attempt_id,
                    razorpay_client=rzp_client,
                )
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc


@router.post(
    "/api/trips/{trip_id}/booking/payments/{payment_attempt_id}/refunds",
    response_model=RefundRecordOut,
    status_code=201,
)
async def request_booking_payment_refund(
    trip_id: UUID,
    payment_attempt_id: UUID,
    body: RazorpayRefundRequest,
    request: Request,
) -> RefundRecordOut:
    rzp_client = _get_razorpay_client(request)
    async with async_session_factory() as session:
        async with session.begin():
            trip = await _get_trip(session, trip_id)
            _require_trip_access(request, trip)
            try:
                refund = await request_razorpay_refund(
                    session,
                    trip_id=trip_id,
                    payment_attempt_id=payment_attempt_id,
                    refund_amount_paise=body.amount_paise,
                    reason=body.reason,
                    idempotency_key=body.idempotency_key,
                    razorpay_client=rzp_client,
                    speed=body.speed,
                )
                return RefundRecordOut.model_validate(refund)
            except BookingError as exc:
                raise AppError(exc.code, exc.message, exc.status_code, exc.details) from exc


@router.get(
    "/api/trips/{trip_id}/booking/refunds/{refund_id}",
    response_model=RefundRecordOut,
)
async def get_booking_refund_status(
    trip_id: UUID,
    refund_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> RefundRecordOut:
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    refund = await session.get(RefundRecord, refund_id)
    if refund is None:
        raise AppError("refund_not_found", "RefundRecord not found", 404)
    payment = await session.get(PaymentAttempt, refund.payment_attempt_id)
    if payment is None:
        raise AppError("refund_not_found", "RefundRecord not found", 404)
    proposal = await session.get(BookingProposal, payment.booking_proposal_id)
    if proposal is None or proposal.trip_id != trip_id:
        raise AppError("refund_not_found", "RefundRecord not found", 404)
    return RefundRecordOut.model_validate(refund)


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse()


@router.get("/ready", response_model=ReadyResponse)
async def ready(
    runtime: WorkflowRuntime = Depends(get_runtime),
) -> ReadyResponse:
    try:
        await check_database()
        await runtime.check()
    except Exception as exc:
        logger.exception("readiness_check_failed")
        raise AppError(
            "dependencies_unavailable", "Dependencies are unavailable", 503
        ) from exc
    return ReadyResponse(database="ok", checkpointer="ok")


from app.api.catalog_routes import catalog_router  # noqa: E402
from app.api.chitragupt_routes import chitragupt_router  # noqa: E402

router.include_router(catalog_router)
router.include_router(chitragupt_router)


@router.get("/api/trips/{trip_id}/hotelbeds/availability")
async def hotelbeds_availability(trip_id: UUID, request: Request, budget: int,
                                session: AsyncSession = Depends(get_session)):
    from app.tools.hotelbeds import search_hotels

    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    if budget <= 0 or budget > trip.budget:
        raise AppError("invalid_budget", "Choose a hotel budget within your total trip budget.")
    offers = await search_hotels(trip.destination, trip.departure_date, trip.return_date,
                                 trip.travellers, trip.currency, budget, str(trip_id))
    return {"currency": trip.currency, "offers": offers}

from app.services.hotelbeds_checkout import HotelQuote, prepare, fulfill
from app.db.models.booking import BookingRecord


@router.post("/api/trips/{trip_id}/hotelbeds/quote")
async def hotel_quote(trip_id: UUID, body: HotelQuote, request: Request, session: AsyncSession = Depends(get_session)):
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    result = await prepare(session, trip, body)
    await session.commit()
    return result


@router.post("/api/trips/{trip_id}/hotelbeds/{proposal_id}/confirm")
async def hotel_confirm(trip_id: UUID, proposal_id: UUID, request: Request, session: AsyncSession = Depends(get_session)):
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    return await fulfill(session, trip_id, proposal_id)


@router.get("/api/trips/{trip_id}/hotelbeds/vouchers")
async def hotel_vouchers(trip_id: UUID, request: Request, session: AsyncSession = Depends(get_session)):
    trip = await _get_trip(session, trip_id)
    _require_trip_access(request, trip)
    rows = await session.scalars(select(BookingRecord.confirmation_details).join(
        BookingProposal, BookingProposal.id == BookingRecord.booking_proposal_id).where(
        BookingProposal.trip_id == trip_id, BookingProposal.provider_id == "hotelbeds_test"))
    return list(rows)
