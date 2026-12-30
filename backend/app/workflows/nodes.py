"""LangGraph node implementations.

Nodes coordinate deterministic services and the bounded AutoGen subsystem. All
authoritative state transitions are persisted in PostgreSQL; AutoGen never
commits lifecycle or approval state.
"""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from langgraph.types import interrupt

from app.agents.attraction_research import (
    AgentSubsystemError,
    AttractionResearchInput,
)
from app.core.config import settings
from app.db.city_landmarks import get_curated_landmarks_for_city
from app.db.engine import async_session_factory
from app.db.models.trip import Trip
from app.db.models.trip_attraction import TripAttraction
from app.db.models.user import User
from app.db.models.workflow_registry import WorkflowRegistry
from app.db.models.workflow_run import WorkflowRun
from app.schemas.attraction import Attraction
from app.schemas.itinerary import ItineraryProposal
from app.schemas.route import MatrixInput, Point, Route
from app.schemas.travel import HotelOrigin, TravelRequest
from app.schemas.workflow import DecisionRequest
from app.services.agent_runs import run_bounded_attraction_research
from app.services.decisions import record_decision
from app.services.itinerary import (
    build_optimization_request,
    optimized_proposal,
    content_hash,
    validate_proposal,
    validate_trip_request,
)
from app.services.optimization import optimize_itinerary
from app.services.version_store import ImmutableVersionError, store_itinerary_version
from app.tools.attraction_server import compute_route_matrix
from app.tools.google_routes import MockRoutes
from app.tools.providers import ProviderError
from app.workflows.state import TripWorkflowState


def _now() -> datetime:
    return datetime.now(timezone.utc)


_TRIP_STATUS_BY_WORKFLOW = {
    "awaiting_review": "proposal_pending",
    "completed": "approved",
    "rejected": "rejected",
    "failed": "failed",
    "no_attractions": "no_attractions",
}


async def _set_workflow_status(workflow_id: UUID, status: str, error: dict | None = None) -> None:
    async with async_session_factory() as session, session.begin():
        run = await session.get(WorkflowRun, workflow_id)
        if run is not None:
            run.status = status
            run.updated_at = _now()
            trip_status = _TRIP_STATUS_BY_WORKFLOW.get(status)
            if trip_status is not None:
                trip = await session.get(Trip, run.trip_id)
                if trip is not None:
                    trip.status = trip_status
                    trip.updated_at = _now()
        registry = await session.get(
            WorkflowRegistry, workflow_id, with_for_update=True
        )
        if registry is not None:
            registry.lifecycle_status = status
            registry.updated_at = _now()


async def validate_requirements(state: TripWorkflowState) -> dict:
    """Receive and validate trip requirements deterministically."""
    try:
        request = TravelRequest.model_validate(state["request"])
        validate_trip_request(request)
    except (ValidationError, ValueError) as exc:
        return {
            "workflow_status": "failed",
            "error": {"code": "invalid_requirements", "message": str(exc)},
        }
    return {
        "request": request.model_dump(mode="json"),
        "workflow_status": "validated",
        "error": None,
    }


async def create_trip(state: TripWorkflowState) -> dict:
    """Create the trip and workflow run idempotently."""
    workflow_id = UUID(state["workflow_id"])
    request = TravelRequest.model_validate(state["request"])
    async with async_session_factory() as session, session.begin():
        registry = await session.get(
            WorkflowRegistry, workflow_id, with_for_update=True
        )
        if registry is None:
            raise RuntimeError(f"Workflow {workflow_id} has no registry entry")
        trip = await session.scalar(select(Trip).where(Trip.workflow_id == workflow_id))
        if trip is None:
            email = f"guest-{workflow_id}@travel-genie.local"
            user = await session.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(email=email)
                session.add(user)
                await session.flush()
            trip = Trip(
                user_id=user.id,
                workflow_id=workflow_id,
                status="workflow_started",
                origin=request.origin,
                destination=request.destination,
                departure_date=request.departure_date,
                return_date=request.return_date,
                travellers=request.travellers,
                interests=request.interests,
                budget=Decimal(str(request.budget)),
                currency=request.currency,
                access_token_hash=state.get("access_token_hash"),
            )
            session.add(trip)
            await session.flush()
        run = await session.get(WorkflowRun, workflow_id)
        if run is None:
            run = WorkflowRun(
                workflow_id=workflow_id,
                trip_id=trip.id,
                status="created",
                approval_status="pending",
                itinerary_version=0,
            )
            session.add(run)
        else:
            run.status = "created"
            run.updated_at = _now()
        registry.trip_id = trip.id
        registry.lifecycle_status = "created"
        registry.updated_at = _now()
        trip_id = trip.id
    return {"trip_id": str(trip_id), "workflow_status": "created"}


async def research_attractions(state: TripWorkflowState) -> dict:
    """Run the bounded AutoGen subsystem and persist validated evidence."""
    workflow_id = UUID(state["workflow_id"])
    request = TravelRequest.model_validate(state["request"])
    research_input = AttractionResearchInput(
        workflow_id=workflow_id,
        destination=request.destination,
        interests=request.interests,
    )
    try:
        output = await run_bounded_attraction_research(research_input)
    except AgentSubsystemError as exc:
        await _set_workflow_status(workflow_id, "failed")
        return {
            "workflow_status": "failed",
            "error": {"code": exc.code, "message": str(exc)},
        }

    deduped: list[Attraction] = []
    seen_ids: set[str] = set()
    for item in output["attractions"]:
        attraction = Attraction.model_validate(item)
        if attraction.place_id not in seen_ids:
            seen_ids.add(attraction.place_id)
            deduped.append(attraction)
    # In live environments, fall back cleanly to our verified 20-city landmark catalog
    # when external Google Places / SerpApi returns zero results or rate-limits.
    if not deduped and settings.environment != "test":
        for raw_lm in get_curated_landmarks_for_city(request.destination):
            lm = Attraction.model_validate(raw_lm)
            if lm.place_id not in seen_ids:
                seen_ids.add(lm.place_id)
                deduped.append(lm)
        if deduped:
            output["is_mock"] = False
            output["fallback_source"] = "curated_city_catalog"
    attractions = deduped
    output["attractions"] = [a.model_dump(mode="json") for a in attractions]
    async with async_session_factory() as session, session.begin():
        existing = (
            await session.scalars(
                select(TripAttraction)
                .where(TripAttraction.workflow_id == workflow_id)
                .with_for_update()
            )
        ).all()
        expected = {
            attraction.place_id: (
                output["destination"],
                attraction.name,
                attraction.latitude,
                attraction.longitude,
                attraction.category,
                attraction.opening_hours_status,
                attraction.source,
            )
            for attraction in attractions
        }
        actual = {
            row.place_id: (
                row.destination,
                row.name,
                row.latitude,
                row.longitude,
                row.category,
                row.opening_status,
                row.source,
            )
            for row in existing
        }
        if existing and actual != expected:
            raise RuntimeError(
                f"Persisted attraction evidence for workflow {workflow_id} "
                "does not match the completed research result"
            )
        if not existing:
            for attraction in attractions:
                session.add(
                    TripAttraction(
                        workflow_id=workflow_id,
                        destination=output["destination"],
                        place_id=attraction.place_id,
                        name=attraction.name,
                        latitude=attraction.latitude,
                        longitude=attraction.longitude,
                        category=attraction.category,
                        opening_status=attraction.opening_hours_status,
                        source=attraction.source,
                    )
                )
        run = await session.get(WorkflowRun, workflow_id)
        if run is not None and run.status != "research_completed":
            run.status = "research_completed"
            run.updated_at = _now()
        registry = await session.get(
            WorkflowRegistry, workflow_id, with_for_update=True
        )
        if registry is not None:
            registry.lifecycle_status = "research_completed"
            registry.updated_at = _now()
    return {"research": output, "workflow_status": "research_completed", "error": None}


async def retrieve_routes(state: TripWorkflowState) -> dict:
    """Compute directional route matrix for discovered attractions and optional hotel."""
    if state.get("routes"):
        return {
            "routes": state["routes"],
            "workflow_status": "routes_retrieved",
            "error": None,
        }
    workflow_id = UUID(state["workflow_id"])
    request = TravelRequest.model_validate(state["request"])
    research = state.get("research") or {}
    attractions = [Attraction.model_validate(item) for item in research.get("attractions", [])]
    if not attractions:
        await _set_workflow_status(workflow_id, "no_attractions")
        return {"routes": [], "workflow_status": "no_attractions", "error": None}

    points: list[Point] = []
    seen_coords: set[tuple[float, float]] = set()
    for attr in attractions[:15]:
        coord = (attr.latitude, attr.longitude)
        if coord not in seen_coords:
            seen_coords.add(coord)
            points.append(Point(latitude=attr.latitude, longitude=attr.longitude))

    hotel_point: Point | None = None
    if isinstance(request.hotel, HotelOrigin):
        if request.hotel.has_coordinates:
            hotel_point = request.hotel.point
    elif isinstance(request.hotel, Point):
        hotel_point = request.hotel
    if hotel_point is not None:
        hotel_coord = (hotel_point.latitude, hotel_point.longitude)
        if hotel_coord not in seen_coords:
            seen_coords.add(hotel_coord)
            points.append(hotel_point)

    chunks = [points[i : i + 10] for i in range(0, len(points), 10)]
    serialized_routes: list[dict] = []
    fallback_routes = MockRoutes()
    try:
        for origin_chunk in chunks:
            for dest_chunk in chunks:
                matrix_req = MatrixInput(
                    origins=origin_chunk,
                    destinations=dest_chunk,
                    travel_mode=request.travel_mode,
                )
                try:
                    matrix = await compute_route_matrix(matrix_req)
                except ProviderError:
                    if settings.environment == "test":
                        raise
                    matrix = await fallback_routes.matrix(matrix_req)
                for row in matrix.rows:
                    for route in row:
                        serialized_routes.append(route.model_dump(mode="json"))
    except (ProviderError, ValueError) as exc:
        await _set_workflow_status(workflow_id, "failed")
        return {
            "workflow_status": "failed",
            "error": {"code": "route_provider_error", "message": str(exc)},
        }

    return {
        "routes": serialized_routes,
        "workflow_status": "routes_retrieved",
        "error": None,
    }


async def plan_itinerary_node(state: TripWorkflowState) -> dict:
    """Generate a deterministic, OR-Tools optimized itinerary draft."""
    workflow_id = UUID(state["workflow_id"])
    request = TravelRequest.model_validate(state["request"])
    research = state.get("research") or {}
    attractions = [Attraction.model_validate(item) for item in research.get("attractions", [])]
    if not attractions:
        await _set_workflow_status(workflow_id, "no_attractions")
        return {"workflow_status": "no_attractions", "proposal": None}

    attractions = attractions[:15]
    routes = [Route.model_validate(r) for r in (state.get("routes") or [])]
    opt_request = build_optimization_request(request, attractions, routes)
    if len(attractions) > 6:
        opt_request = opt_request.model_copy(update={"allow_exclusions": True})
    try:
        opt_result = optimize_itinerary(opt_request)
    except ValueError as exc:
        await _set_workflow_status(workflow_id, "failed")
        return {
            "workflow_status": "failed",
            "optimization_result": None,
            "proposal": None,
            "error": {"code": "invalid_itinerary", "message": str(exc)},
        }
    opt_dump = opt_result.model_dump(mode="json")

    if opt_result.status in ("infeasible", "incomplete"):
        reason = "; ".join(opt_result.alternatives or opt_result.warnings or [f"Optimization {opt_result.status}"])
        await _set_workflow_status(workflow_id, "failed")
        return {
            "workflow_status": "failed",
            "optimization_result": opt_dump,
            "proposal": None,
            "error": {"code": f"optimization_{opt_result.status}", "message": reason},
        }

    proposal = optimized_proposal(workflow_id, 1, opt_request, opt_result)
    return {
        "proposal": proposal.model_dump(mode="json"),
        "optimization_result": opt_dump,
        "itinerary_version": 1,
        "workflow_status": "planned",
        "error": None,
    }


async def validate_itinerary_node(state: TripWorkflowState) -> dict:
    """Validate the draft deterministically and persist an immutable version."""
    workflow_id = UUID(state["workflow_id"])
    proposal_dict = state.get("proposal")
    if not proposal_dict:
        await _set_workflow_status(workflow_id, "no_attractions")
        return {"workflow_status": "no_attractions"}

    try:
        proposal = ItineraryProposal.model_validate(proposal_dict)
        validate_proposal(proposal)
    except (ValidationError, ValueError) as exc:
        await _set_workflow_status(workflow_id, "failed")
        return {
            "workflow_status": "failed",
            "error": {"code": "invalid_itinerary", "message": str(exc)},
        }

    digest = content_hash(proposal_dict)
    async with async_session_factory() as session, session.begin():
        run = await session.get(WorkflowRun, workflow_id)
        if run is None:
            raise RuntimeError(f"Workflow {workflow_id} has no authoritative record")
        try:
            await store_itinerary_version(session, proposal_dict, digest)
        except ImmutableVersionError as exc:
            raise RuntimeError(str(exc)) from exc
        run.status = "awaiting_review"
        run.approval_status = "pending"
        run.itinerary_version = proposal.itinerary_version
        run.content_hash = digest
        run.proposal = proposal_dict
        run.updated_at = _now()
        trip = await session.get(Trip, run.trip_id)
        if trip is not None:
            trip.status = "proposal_pending"
            trip.updated_at = _now()
        registry = await session.get(
            WorkflowRegistry, workflow_id, with_for_update=True
        )
        if registry is not None:
            registry.lifecycle_status = "awaiting_review"
            registry.updated_at = _now()

    return {
        "proposal": proposal_dict,
        "content_hash": digest,
        "itinerary_version": proposal.itinerary_version,
        "workflow_status": "awaiting_review",
        "approval_status": "pending",
    }


async def review_itinerary(state: TripWorkflowState) -> dict:
    """Pause for human review and apply the resumed decision idempotently."""
    workflow_id = UUID(state["workflow_id"])
    if state.get("workflow_status") != "awaiting_review":
        return {}

    payload = {
        "workflow_id": state["workflow_id"],
        "itinerary_version": state["itinerary_version"],
        "content_hash": state["content_hash"],
        "proposal": state.get("proposal"),
    }
    decision_payload = interrupt(payload)
    decision = DecisionRequest.model_validate(decision_payload)

    async with async_session_factory() as session:
        snapshot = await record_decision(
            session, workflow_id, decision, allow_existing=True
        )

    return {
        "workflow_status": snapshot["status"],
        "approval_status": snapshot["approval_status"],
        "itinerary_version": snapshot["itinerary_version"],
        "content_hash": snapshot["content_hash"],
        "proposal": snapshot["proposal"],
        "final_itinerary": snapshot["final_itinerary"],
        "feedback": snapshot["human_feedback"],
        "last_decision": decision.model_dump(mode="json"),
    }


async def finalize(state: TripWorkflowState) -> dict:
    """Terminal node. Authoritative state was already persisted transactionally."""
    return {}
