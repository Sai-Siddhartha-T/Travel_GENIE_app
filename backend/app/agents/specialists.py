"""Bounded AutoGen 0.7.5 specialist-agent subsystem (Milestone 5.3 Remediation).

LangGraph remains the only top-level conversation orchestrator. This module
executes one bounded specialist task per call through a real AutoGen
``AssistantAgent`` inside a ``RoundRobinGroupChat`` and returns a strictly
validated Pydantic result. It owns no workflow, approval or booking state.

The default model client is a deterministic replay client (no live provider
calls). Tests inject their own ``ChatCompletionClient`` implementations.
"""

import asyncio
import json
import logging
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Literal, Union
from uuid import UUID, uuid4

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.base import TerminationCondition
from autogen_agentchat.conditions import SourceMatchTermination
from autogen_agentchat.messages import StructuredMessage, TextMessage
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_core import CancellationToken
from autogen_core.models import ChatCompletionClient
from autogen_ext.models.replay import ReplayChatCompletionClient
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictStr,
    ValidationError,
    model_validator,
)

from app.core.config import settings
from app.llm.autogen_adapter import LLMProviderChatCompletionClient
from app.llm.registry import default_registry
from app.schemas.conversation import TripContextSummary

logger = logging.getLogger(__name__)

SpecialistKind = Literal[
    "destination_research",
    "itinerary_analysis",
    "budget_analysis",
]

_MAX_TURNS = 4
_MIN_TURNS = 1
_MAX_TIMEOUT_SECONDS = 30.0


class Coordinate(BaseModel):
    """Minimal coordinate pair used by specialist contexts."""

    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class AttractionSummary(BaseModel):
    """Relevant attraction plus its discovery provenance."""

    model_config = ConfigDict(extra="forbid")

    place_id: str | None = None
    name: str
    category: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    opening_hours_status: str = "not_verified"
    source: str = "unknown"


class DestinationResearchContext(BaseModel):
    """Minimum context needed for destination research."""

    model_config = ConfigDict(extra="forbid")

    trip_id: UUID
    destination: str
    interests: list[str] = Field(default_factory=list)
    attractions: list[AttractionSummary] = Field(default_factory=list)


class RouteSummary(BaseModel):
    """Route distance/duration with its endpoints."""

    model_config = ConfigDict(extra="forbid")

    origin: Coordinate
    destination: Coordinate
    distance_meters: int | None = Field(default=None, ge=0)
    duration_seconds: float | None = Field(default=None, ge=0)
    route_status: str = "unavailable"
    travel_mode: str | None = None
    source: str = "unknown"


class StopSummary(BaseModel):
    """A selected stop with coordinates and scheduling facts."""

    model_config = ConfigDict(extra="forbid")

    place_id: str | None = None
    name: str
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    day: int | None = Field(default=None, ge=1)
    date: str | None = None
    arrival: datetime | None = None
    departure: datetime | None = None
    visit_minutes: int | None = Field(default=None, ge=1)
    opening_hours_status: str = "not_verified"


class DayWindow(BaseModel):
    """Scheduling window for one itinerary day, in minutes from midnight."""

    model_config = ConfigDict(extra="forbid")

    date: str
    start_minute: int = Field(ge=0, le=1440)
    end_minute: int = Field(ge=0, le=1440)

    @model_validator(mode="after")
    def check_ordered(self) -> "DayWindow":
        if self.start_minute >= self.end_minute:
            raise ValueError("Day window end must follow its start")
        return self


class ItineraryAnalysisContext(BaseModel):
    """Minimum context needed for itinerary and schedule analysis."""

    model_config = ConfigDict(extra="forbid")

    trip_id: UUID
    stops: list[StopSummary] = Field(default_factory=list)
    routes: list[RouteSummary] = Field(default_factory=list)
    day_windows: list[DayWindow] = Field(default_factory=list)
    max_daily_travel_minutes: int | None = Field(default=None, ge=0, le=1440)
    default_visit_minutes: int | None = Field(default=None, ge=1, le=1440)


class CostSummary(BaseModel):
    """Known cost component with provenance."""

    model_config = ConfigDict(extra="forbid")

    category: str
    amount_paise: int = Field(ge=0)
    provenance: str = "unknown"


class BudgetAnalysisContext(BaseModel):
    """Minimum context needed for budget analysis."""

    model_config = ConfigDict(extra="forbid")

    trip_id: UUID
    travellers: int = Field(ge=1)
    budget: float = Field(ge=0)
    currency: str
    budget_fit: str = "unknown"
    estimated_total: float | None = Field(default=None, ge=0)
    costs: list[CostSummary] = Field(default_factory=list)


SpecialistContext = Union[
    DestinationResearchContext,
    ItineraryAnalysisContext,
    BudgetAnalysisContext,
]

_CONTEXT_BY_ROLE: dict[SpecialistKind, type[BaseModel]] = {
    "destination_research": DestinationResearchContext,
    "itinerary_analysis": ItineraryAnalysisContext,
    "budget_analysis": BudgetAnalysisContext,
}


def _number(value: object, *, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not minimum <= numeric <= maximum:
        return None
    return numeric


def _coordinate(value: object) -> Coordinate | None:
    if not isinstance(value, dict):
        return None
    latitude = _number(value.get("latitude"), minimum=-90, maximum=90)
    longitude = _number(value.get("longitude"), minimum=-180, maximum=180)
    if latitude is None or longitude is None:
        return None
    return Coordinate(latitude=latitude, longitude=longitude)


def _visit_rows(proposal: dict | None) -> list[dict]:
    if not isinstance(proposal, dict):
        return []
    visits = proposal.get("visits", [])
    return [visit for visit in visits if isinstance(visit, dict)]


def _destination_context(
    ctx: TripContextSummary, proposal: dict | None, interests: list[str] | None
) -> DestinationResearchContext:
    attractions: list[AttractionSummary] = []
    for visit in _visit_rows(proposal):
        attractions.append(
            AttractionSummary(
                place_id=visit.get("place_id"),
                name=str(visit.get("name") or "Unnamed attraction"),
                category=visit.get("category"),
                latitude=_number(visit.get("latitude"), minimum=-90, maximum=90),
                longitude=_number(visit.get("longitude"), minimum=-180, maximum=180),
                opening_hours_status=str(
                    visit.get("opening_hours_status") or "not_verified"
                ),
                source=str(visit.get("source") or "unknown"),
            )
        )
    return DestinationResearchContext(
        trip_id=ctx.trip_id,
        destination=ctx.destination,
        interests=list(interests or []),
        attractions=attractions,
    )


def _itinerary_context(
    ctx: TripContextSummary, proposal: dict | None
) -> ItineraryAnalysisContext:
    visits = _visit_rows(proposal)
    stops: list[StopSummary] = []
    valid_coordinates: set[tuple[float, float]] = set()
    for visit in visits:
        coordinate = _coordinate(visit)
        if coordinate is not None:
            valid_coordinates.add((coordinate.latitude, coordinate.longitude))
        stops.append(
            StopSummary(
                place_id=visit.get("place_id"),
                name=str(visit.get("name") or "Unnamed stop"),
                latitude=coordinate.latitude if coordinate else None,
                longitude=coordinate.longitude if coordinate else None,
                day=(
                    visit.get("day")
                    if isinstance(visit.get("day"), int)
                    and not isinstance(visit.get("day"), bool)
                    else None
                ),
                date=str(visit["date"]) if visit.get("date") is not None else None,
                arrival=visit.get("arrival"),
                departure=visit.get("departure"),
                visit_minutes=(
                    visit.get("visit_minutes")
                    if isinstance(visit.get("visit_minutes"), int)
                    and not isinstance(visit.get("visit_minutes"), bool)
                    else None
                ),
                opening_hours_status=str(
                    visit.get("opening_hours_status") or "not_verified"
                ),
            )
        )

    optimization_request = (
        proposal.get("optimization_request") if isinstance(proposal, dict) else None
    )
    if isinstance(optimization_request, dict):
        hotel = _coordinate(optimization_request.get("hotel"))
        if hotel is not None:
            valid_coordinates.add((hotel.latitude, hotel.longitude))

    routes: list[RouteSummary] = []
    raw_routes = proposal.get("routes", []) if isinstance(proposal, dict) else []
    for route in raw_routes if isinstance(raw_routes, list) else []:
        if not isinstance(route, dict):
            continue
        origin = _coordinate(route.get("origin"))
        destination = _coordinate(route.get("destination"))
        if origin is None or destination is None:
            continue
        if (
            (origin.latitude, origin.longitude) not in valid_coordinates
            or (destination.latitude, destination.longitude) not in valid_coordinates
        ):
            continue
        distance = route.get("distance_meters")
        duration = _number(route.get("duration_seconds"), minimum=0, maximum=10**9)
        routes.append(
            RouteSummary(
                origin=origin,
                destination=destination,
                distance_meters=(
                    distance
                    if isinstance(distance, int) and not isinstance(distance, bool)
                    else None
                ),
                duration_seconds=duration,
                route_status=str(route.get("route_status") or "unavailable"),
                travel_mode=route.get("travel_mode"),
                source=str(route.get("source") or "unknown"),
            )
        )

    day_windows: list[DayWindow] = []
    raw_days = (
        optimization_request.get("days", [])
        if isinstance(optimization_request, dict)
        else []
    )
    for day in raw_days if isinstance(raw_days, list) else []:
        if not isinstance(day, dict):
            continue
        try:
            day_windows.append(
                DayWindow(
                    date=str(day["date"]),
                    start_minute=int(day["start"]),
                    end_minute=int(day["end"]),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue

    max_daily = (
        optimization_request.get("max_daily_travel_minutes")
        if isinstance(optimization_request, dict)
        else None
    )
    default_visit = (
        optimization_request.get("default_visit_minutes")
        if isinstance(optimization_request, dict)
        else None
    )
    return ItineraryAnalysisContext(
        trip_id=ctx.trip_id,
        stops=stops,
        routes=routes,
        day_windows=day_windows,
        max_daily_travel_minutes=(
            max_daily if isinstance(max_daily, int) and not isinstance(max_daily, bool) else None
        ),
        default_visit_minutes=(
            default_visit
            if isinstance(default_visit, int) and not isinstance(default_visit, bool)
            else None
        ),
    )


def _budget_context(
    ctx: TripContextSummary, proposal: dict | None
) -> BudgetAnalysisContext:
    breakdown = proposal.get("budget_breakdown") if isinstance(proposal, dict) else None
    raw_items = breakdown.get("items", []) if isinstance(breakdown, dict) else []
    costs: list[CostSummary] = []
    for item in raw_items if isinstance(raw_items, list) else []:
        if not isinstance(item, dict) or item.get("amount_paise") is None:
            continue
        try:
            amount = int(item["amount_paise"])
        except (TypeError, ValueError):
            continue
        if amount < 0:
            continue
        costs.append(
            CostSummary(
                category=str(item.get("category") or "other"),
                amount_paise=amount,
                provenance=str(item.get("provenance") or "unknown"),
            )
        )

    estimated_total = None
    if isinstance(proposal, dict) and proposal.get("estimated_total_cost") is not None:
        try:
            estimated_total = float(proposal["estimated_total_cost"])
        except (TypeError, ValueError):
            estimated_total = None

    return BudgetAnalysisContext(
        trip_id=ctx.trip_id,
        travellers=ctx.travellers,
        budget=ctx.budget,
        currency=ctx.currency,
        budget_fit=str(proposal.get("budget_fit", "unknown"))
        if isinstance(proposal, dict)
        else "unknown",
        estimated_total=estimated_total,
        costs=costs,
    )


def project_context(
    specialist: SpecialistKind,
    ctx: TripContextSummary,
    proposal: dict | None = None,
    interests: list[str] | None = None,
) -> SpecialistContext:
    """Project trip state into the minimum necessary specialist context.

    Approval state, workflow status, conversation history, access tokens,
    unrelated trip dates and personal data are deliberately excluded.
    """
    if specialist == "destination_research":
        return _destination_context(ctx, proposal, interests)
    if specialist == "itinerary_analysis":
        return _itinerary_context(ctx, proposal)
    return _budget_context(ctx, proposal)


class SpecialistRequest(BaseModel):
    """Explicit, bounded input contract for one specialist execution."""

    model_config = ConfigDict(extra="forbid")

    task_id: UUID = Field(default_factory=uuid4)
    trip_id: UUID
    specialist: SpecialistKind
    user_question: str = Field(default="Analyze my trip", min_length=1, max_length=4000)
    context: SpecialistContext
    max_turns: int = Field(default=2, strict=True, ge=_MIN_TURNS, le=_MAX_TURNS)
    timeout_seconds: float = Field(default=10.0, gt=0, le=_MAX_TIMEOUT_SECONDS)

    @model_validator(mode="after")
    def check_context_identity(self) -> "SpecialistRequest":
        expected = _CONTEXT_BY_ROLE[self.specialist]
        if self.trip_id != self.context.trip_id or not isinstance(
            self.context, expected
        ):
            raise ValueError("Context must match the request role and trip")
        return self


class SpecialistResponse(BaseModel):
    """Strictly validated output from one bounded specialist execution."""

    model_config = ConfigDict(extra="forbid")

    task_id: UUID
    specialist: SpecialistKind
    findings: StrictStr = Field(min_length=1)
    evidence: list[StrictStr] = Field(default_factory=list)
    unknowns: list[StrictStr] = Field(default_factory=list)
    confidence: Literal["verified", "partial", "insufficient"] = "partial"
    error: StrictStr | None = None


SpecialistClientFactory = Callable[[SpecialistRequest], ChatCompletionClient]


def _grounded_response(request: SpecialistRequest) -> SpecialistResponse:
    """Build deterministic grounded model output for the replay client.

    This is the mock model's answer, not the specialist execution itself. The
    AutoGen agent/team still performs the task, parses structured output and
    enforces turns and cancellation.
    """
    ctx = request.context
    if isinstance(ctx, DestinationResearchContext):
        names = [attraction.name for attraction in ctx.attractions]
        sources = sorted({attraction.source for attraction in ctx.attractions})
        findings = (
            f"{ctx.destination} research found {len(names)} persisted attraction(s)"
        )
        findings += f": {', '.join(names)}." if names else "."
        if sources:
            findings += f" Discovery provenance: {', '.join(sources)}."
        unknowns: list[str] = []
        if not names:
            unknowns.append("No attractions have been discovered yet.")
        if any(a.opening_hours_status != "verified" for a in ctx.attractions):
            unknowns.append("Opening hours are not verified.")
        if any(a.source == "mock_fixture" for a in ctx.attractions):
            unknowns.append(
                "Attraction data is mock fixture data, not live provider data."
            )
        confidence = "partial" if names else "insufficient"
        evidence = [
            f"destination={ctx.destination}",
            f"attraction_count={len(names)}",
            f"interests={', '.join(ctx.interests) or 'none'}",
        ]
    elif isinstance(ctx, ItineraryAnalysisContext):
        names = [stop.name for stop in ctx.stops]
        known_route_seconds = sum(
            route.duration_seconds or 0 for route in ctx.routes
        )
        findings = (
            f"Itinerary contains {len(names)} stop(s) across "
            f"{len(ctx.day_windows)} day window(s)."
        )
        if names:
            findings += f" Stops: {', '.join(names)}."
        findings += (
            f" {len(ctx.routes)} route leg(s) are available with "
            f"{known_route_seconds / 60:.0f} known travel minute(s)."
        )
        unknowns = []
        if not names:
            unknowns.append("No itinerary stops are persisted yet.")
        if any(stop.opening_hours_status != "verified" for stop in ctx.stops):
            unknowns.append("Some opening hours are not verified.")
        if any(route.duration_seconds is None for route in ctx.routes):
            unknowns.append("Some route durations are unavailable.")
        confidence = "verified" if names and not unknowns else ("partial" if names else "insufficient")
        evidence = [
            f"stops={len(names)}",
            f"day_windows={len(ctx.day_windows)}",
            f"routes={len(ctx.routes)}",
            f"max_daily_travel_minutes={ctx.max_daily_travel_minutes}",
        ]
    else:
        known_total = sum(cost.amount_paise for cost in ctx.costs)
        findings = (
            f"Group budget is ₹{ctx.budget:,.0f} {ctx.currency} for "
            f"{ctx.travellers} travellers."
        )
        if ctx.costs:
            findings += (
                f" {len(ctx.costs)} known cost component(s) total "
                f"₹{known_total / 100:,.0f}."
            )
        else:
            findings += " No known cost components are available."
        if ctx.estimated_total is not None:
            findings += f" Estimated total cost is ₹{ctx.estimated_total:,.0f}."
        findings += f" Budget fit is {ctx.budget_fit.replace('_', ' ')}."
        unknowns = []
        if not ctx.costs:
            unknowns.append("Attraction, transport and hotel prices are unknown.")
        if ctx.budget_fit == "unknown":
            unknowns.append("Budget fit cannot be confirmed from known costs.")
        confidence = "partial" if ctx.costs else "insufficient"
        evidence = [
            f"budget={ctx.budget}",
            f"travellers={ctx.travellers}",
            f"known_cost_components={len(ctx.costs)}",
            f"estimated_total={ctx.estimated_total}",
        ]

    return SpecialistResponse(
        task_id=request.task_id,
        specialist=request.specialist,
        findings=findings,
        evidence=evidence,
        unknowns=unknowns,
        confidence=confidence,
        error=None,
    )


def _grounded_client(request: SpecialistRequest) -> ChatCompletionClient:
    """Return the deterministic replay client used when no adapter is injected."""
    payload = _grounded_response(request).model_dump_json()
    return ReplayChatCompletionClient([payload] * request.max_turns)


def _default_client(request: SpecialistRequest) -> ChatCompletionClient:
    """Resolve the configured LLM provider into an AutoGen ChatCompletionClient.

    When ``settings.llm_provider == "mock"``, returns the deterministic grounded
    replay client so existing offline tests and mock workflows remain unchanged.
    For ``gemini``, ``groq``, and ``ollama``, resolves from ``default_registry``
    without falling back to mock on error.
    """
    if settings.llm_provider == "mock":
        return _grounded_client(request)
    provider = default_registry.resolve(settings.llm_provider)
    return LLMProviderChatCompletionClient(provider, model_name=settings.llm_provider)


def _system_message(request: SpecialistRequest) -> str:
    role = {
        "destination_research": (
            "You are a destination research specialist. Use only the supplied "
            "attraction context and discovery provenance. Do not invent live "
            "availability, prices or opening hours."
        ),
        "itinerary_analysis": (
            "You are an itinerary analysis specialist. Use only the supplied "
            "stops, coordinates, routes, opening-hours status and scheduling "
            "constraints. Do not invent travel times or schedules."
        ),
        "budget_analysis": (
            "You are a budget analysis specialist. Use only the supplied group "
            "budget, currency, group size and known cost components. Do not "
            "invent prices or claim booking authorization."
        ),
    }[request.specialist]
    return (
        f"{role} Copy task_id {request.task_id} and specialist {request.specialist} into the response. "
        "Use error=null for a successful answer. Answer the user's question and return the structured "
        "SpecialistResponse. Findings must be a string. Never claim to book, "
        "pay for, or modify an itinerary."
    )


def build_specialist_agent(
    request: SpecialistRequest, client: ChatCompletionClient
) -> AssistantAgent:
    """Build the real AutoGen AssistantAgent for this specialist task."""
    return AssistantAgent(
        name=request.specialist,
        model_client=client,
        system_message=_system_message(request),
        output_content_type=SpecialistResponse,
        model_client_stream=False,
    )


def build_specialist_team(
    agent: AssistantAgent,
    request: SpecialistRequest,
    *,
    termination_condition: TerminationCondition | None = None,
) -> RoundRobinGroupChat:
    """Build the bounded AutoGen team.

    ``max_turns`` is passed directly to AgentChat as the hard turn cap. The
    default termination condition stops early once the specialist responds.
    """
    condition = termination_condition or SourceMatchTermination([request.specialist])
    return RoundRobinGroupChat(
        [agent],
        termination_condition=condition,
        max_turns=request.max_turns,
        custom_message_types=[StructuredMessage[SpecialistResponse]],
    )


def _task_message(request: SpecialistRequest) -> TextMessage:
    payload = {
        "question": request.user_question,
        "context": request.context.model_dump(mode="json"),
    }
    return TextMessage(content=json.dumps(payload, sort_keys=True), source="langgraph")


def _extract_response(
    messages: Sequence[object], request: SpecialistRequest
) -> SpecialistResponse:
    for message in reversed(messages):
        if getattr(message, "source", None) != request.specialist:
            continue
        content = getattr(message, "content", None)
        if isinstance(content, SpecialistResponse):
            return validate_result(request, content)
        if isinstance(content, str):
            return validate_result(request, content)
    raise ValueError("No specialist message was produced by the AutoGen team")


def validate_result(
    request: SpecialistRequest, raw: object
) -> SpecialistResponse:
    """Strictly validate complete specialist output against the request.

    Re-validates even already-constructed Pydantic objects so that
    ``model_copy(update=...)`` cannot bypass type or identity checks.
    """
    if isinstance(raw, SpecialistResponse):
        candidate = raw.model_dump(mode="python")
    elif isinstance(raw, BaseModel):
        candidate = raw.model_dump(mode="python")
    elif isinstance(raw, (str, bytes, bytearray)):
        candidate = raw
    elif isinstance(raw, dict):
        candidate = raw
    else:
        raise TypeError("Specialist output must be JSON, a mapping or a Pydantic model")

    try:
        parsed = (
            SpecialistResponse.model_validate_json(candidate)
            if isinstance(candidate, (str, bytes, bytearray))
            else SpecialistResponse.model_validate(candidate)
        )
    except ValidationError as exc:
        raise ValueError("Specialist output failed validation") from exc

    if parsed.specialist != request.specialist:
        raise ValueError("Specialist identity mismatch")
    if parsed.task_id != request.task_id:
        raise ValueError("Specialist task identity mismatch")
    if parsed.error is None and not parsed.findings.strip():
        raise ValueError("Specialist findings must not be blank")
    return parsed


def _failure(
    request: SpecialistRequest, code: str, unknown: str
) -> SpecialistResponse:
    return SpecialistResponse(
        task_id=request.task_id,
        specialist=request.specialist,
        findings="Specialist analysis is unavailable for this request.",
        unknowns=[unknown],
        confidence="insufficient",
        error=code,
    )


async def _cancel_after(
    token: CancellationToken, seconds: float, deadline_reached: list[bool]
) -> None:
    try:
        await asyncio.sleep(seconds)
    except asyncio.CancelledError:
        return
    deadline_reached.append(True)
    token.cancel()


async def run_bounded_specialist(
    request: SpecialistRequest,
    *,
    client_factory: SpecialistClientFactory | None = None,
    termination_condition: TerminationCondition | None = None,
) -> SpecialistResponse:
    """Execute one bounded specialist task through AutoGen and validate it.

    The timeout cancels the AutoGen ``CancellationToken``. This is cooperative
    cancellation: it cannot force termination of arbitrary native or blocking
    code. A genuine hard wall-clock deadline requires process isolation.
    """
    try:
        factory = client_factory or _default_client
        client = factory(request)
        agent = build_specialist_agent(request, client)
        team = build_specialist_team(
            agent, request, termination_condition=termination_condition
        )
    except Exception:
        logger.exception(
            "specialist_setup_failed specialist=%s task_id=%s",
            request.specialist,
            request.task_id,
        )
        return _failure(
            request,
            "specialist_execution_error",
            "The specialist could not be started.",
        )

    token = CancellationToken()
    deadline_reached: list[bool] = []
    timeout = min(request.timeout_seconds, settings.autogen_timeout_seconds)
    watchdog = asyncio.create_task(_cancel_after(token, timeout, deadline_reached))

    try:
        result = await team.run(
            task=_task_message(request),
            cancellation_token=token,
        )
    except asyncio.CancelledError:
        if deadline_reached or token.is_cancelled():
            logger.warning(
                "specialist_timeout specialist=%s task_id=%s",
                request.specialist,
                request.task_id,
            )
            return _failure(
                request,
                "specialist_timeout",
                "Analysis did not complete within the execution deadline.",
            )
        raise
    except Exception as exc:
        logger.exception(
            "specialist_execution_failed specialist=%s task_id=%s",
            request.specialist,
            request.task_id,
        )
        if isinstance(exc, ValidationError) or "validation error" in str(exc).lower():
            return _failure(
                request,
                "specialist_validation_error",
                "The specialist response failed validation.",
            )
        return _failure(
            request,
            "specialist_execution_error",
            "The specialist could not complete its analysis.",
        )
    finally:
        watchdog.cancel()
        try:
            await watchdog
        except asyncio.CancelledError:
            pass

    try:
        return _extract_response(result.messages, request)
    except (ValueError, TypeError):
        logger.exception(
            "specialist_validation_failed specialist=%s task_id=%s",
            request.specialist,
            request.task_id,
        )
        return _failure(
            request,
            "specialist_validation_error",
            "The specialist response failed validation.",
        )
