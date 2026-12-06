"""Tests for the Milestone 5.3 AutoGen-backed specialist subsystem."""

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

import pytest
from autogen_agentchat.base import TerminationCondition
from autogen_agentchat.messages import TextMessage
from autogen_core import CancellationToken
from autogen_core.models import (
    ChatCompletionClient,
    ModelFamily,
    ModelInfo,
    RequestUsage,
)
from autogen_ext.models.replay import ReplayChatCompletionClient

from app.agents import specialists
from app.agents.specialists import (
    BudgetAnalysisContext,
    DestinationResearchContext,
    ItineraryAnalysisContext,
    SpecialistRequest,
    SpecialistResponse,
    build_specialist_agent,
    build_specialist_team,
    project_context,
    run_bounded_specialist,
    validate_result,
)
from app.schemas.conversation import TripContextSummary

SPECIALIST_KINDS = [
    "destination_research",
    "itinerary_analysis",
    "budget_analysis",
]

CONTEXT_KEYS = {
    "destination_research": {
        "trip_id",
        "destination",
        "interests",
        "attractions",
    },
    "itinerary_analysis": {
        "trip_id",
        "stops",
        "routes",
        "day_windows",
        "max_daily_travel_minutes",
        "default_visit_minutes",
    },
    "budget_analysis": {
        "trip_id",
        "travellers",
        "budget",
        "currency",
        "budget_fit",
        "estimated_total",
        "costs",
    },
}


def _ctx() -> TripContextSummary:
    return TripContextSummary(
        trip_id=uuid4(),
        origin="Pune",
        destination="Hyderabad",
        departure_date="2027-03-10",
        return_date="2027-03-12",
        travellers=2,
        budget=30000.0,
        currency="INR",
        workflow_status="awaiting_review",
        approval_status="pending",
        itinerary_version=1,
        visits_count=3,
        visit_names=["Charminar", "Salar Jung Museum", "Golconda Fort"],
        warnings=["Opening hours unverified"],
        budget_fit="unknown",
        is_mock_data=True,
    )


def _proposal() -> dict:
    stop = {
        "place_id": "hyd_001",
        "name": "Charminar",
        "category": "monument",
        "latitude": 17.3616,
        "longitude": 78.4747,
        "day": 1,
        "date": "2027-03-10",
        "arrival": "2027-03-10T09:00:00+05:30",
        "departure": "2027-03-10T10:30:00+05:30",
        "visit_minutes": 90,
        "opening_hours_status": "not_verified",
        "source": "mock_fixture",
    }
    second_stop = {
        **stop,
        "place_id": "hyd_002",
        "name": "Salar Jung Museum",
        "latitude": 17.3714,
        "longitude": 78.4804,
    }
    hotel = {"latitude": 17.4126, "longitude": 78.4480}
    return {
        "visits": [stop, second_stop],
        "routes": [
            {
                "origin": hotel,
                "destination": {
                    "latitude": stop["latitude"],
                    "longitude": stop["longitude"],
                },
                "distance_meters": 2400,
                "duration_seconds": 420,
                "route_status": "available",
                "travel_mode": "DRIVE",
                "source": "mock_fixture",
                "retrieved_at": "2027-01-01T00:00:00Z",
            },
            {
                "origin": {
                    "latitude": stop["latitude"],
                    "longitude": stop["longitude"],
                },
                "destination": {
                    "latitude": second_stop["latitude"],
                    "longitude": second_stop["longitude"],
                },
                "distance_meters": 1800,
                "duration_seconds": 360,
                "route_status": "available",
                "travel_mode": "WALK",
                "source": "mock_fixture",
            },
            {
                "origin": {"latitude": 0.0, "longitude": 0.0},
                "destination": {"latitude": 0.0, "longitude": 0.0},
                "distance_meters": 1,
                "duration_seconds": 1,
                "route_status": "available",
                "travel_mode": "WALK",
                "source": "mock_fixture",
            },
        ],
        "optimization_request": {
            "days": [
                {"date": "2027-03-10", "start": 540, "end": 1020},
                {"date": "2027-03-11", "start": 540, "end": 1020},
            ],
            "max_daily_travel_minutes": 180,
            "default_visit_minutes": 90,
            "hotel": {**hotel, "name": "private hotel name"},
        },
        "budget_breakdown": {
            "items": [
                {
                    "category": "transport",
                    "amount_paise": 200,
                    "provenance": "quoted",
                    "note": "private note",
                }
            ]
        },
        "estimated_total_cost": "2.00",
        "budget_fit": "within_budget",
        # Deliberately sensitive/unrelated fields that must not be projected.
        "approval_status": "approved",
        "request": {"origin": "private origin", "departure_date": "2027-03-10"},
        "conversation_history": ["private conversation"],
        "access_token": "secret-token",
        "db_session": "session-object",
        "user_email": "private@example.com",
    }


def _request(kind: str = "budget_analysis", **kwargs) -> SpecialistRequest:
    ctx = _ctx()
    return SpecialistRequest(
        trip_id=ctx.trip_id,
        specialist=kind,
        context=project_context(kind, ctx, _proposal(), ["history"]),
        **kwargs,
    )


def _valid_response(request: SpecialistRequest, **overrides) -> SpecialistResponse:
    data = {
        "task_id": request.task_id,
        "specialist": request.specialist,
        "findings": "Grounded specialist findings.",
        "evidence": ["evidence-one"],
        "unknowns": ["unknown-one"],
        "confidence": "partial",
        "error": None,
    }
    data.update(overrides)
    return SpecialistResponse(**data)


def _client_for(request: SpecialistRequest, **overrides) -> ReplayChatCompletionClient:
    return ReplayChatCompletionClient(
        [_valid_response(request, **overrides).model_dump_json()]
    )


class NeverTermination(TerminationCondition):
    """Termination condition that never stops early."""

    def __init__(self) -> None:
        self._terminated = False

    @property
    def terminated(self) -> bool:
        return self._terminated

    async def __call__(self, messages) -> None:  # noqa: ANN001
        return None

    async def reset(self) -> None:
        self._terminated = False


class CooperativeBlockingClient(ChatCompletionClient):
    """Mock client that waits until the AutoGen cancellation token fires."""

    def __init__(self) -> None:
        self.started = False
        self.stopped = False
        self.token: CancellationToken | None = None

    async def create(
        self,
        messages,
        *,
        tools=(),
        tool_choice="auto",
        json_output=None,
        extra_create_args=None,
        cancellation_token=None,
    ):
        self.started = True
        self.token = cancellation_token
        event = asyncio.Event()
        if cancellation_token is not None:
            cancellation_token.add_callback(event.set)
        try:
            await event.wait()
            raise asyncio.CancelledError("token cancelled")
        finally:
            self.stopped = True

    async def create_stream(
        self,
        messages,
        *,
        tools=(),
        tool_choice="auto",
        json_output=None,
        extra_create_args=None,
        cancellation_token=None,
    ) -> AsyncGenerator[Any, None]:
        raise NotImplementedError
        yield  # pragma: no cover

    async def close(self) -> None:
        return None

    def count_tokens(self, messages, *, tools=()) -> int:
        return 1

    @property
    def model_info(self) -> ModelInfo:
        return ModelInfo(
            vision=False,
            function_calling=False,
            json_output=True,
            family=ModelFamily.UNKNOWN,
            structured_output=True,
        )

    @property
    def capabilities(self):
        return {"vision": False, "function_calling": False, "json_output": True}

    @property
    def actual_usage(self) -> RequestUsage:
        return RequestUsage(prompt_tokens=0, completion_tokens=0)

    @property
    def total_usage(self) -> RequestUsage:
        return RequestUsage(prompt_tokens=0, completion_tokens=0)

    @property
    def remaining_tokens(self) -> int:
        return 1000


# ---------------------------------------------------------------------------
# Actual AutoGen execution evidence
# ---------------------------------------------------------------------------


def test_autogen_runtime_executes_specialist_task():
    request = _request("budget_analysis")
    client = _client_for(request)

    result = asyncio.run(
        run_bounded_specialist(request, client_factory=lambda _: client)
    )

    assert result.task_id == request.task_id
    assert result.specialist == "budget_analysis"
    assert result.error is None
    assert result.findings == "Grounded specialist findings."

    # The real AutoGen AssistantAgent made the model call and requested
    # structured output for the SpecialistResponse schema.
    assert len(client.create_calls) == 1
    call = client.create_calls[0]
    assert call["json_output"] is SpecialistResponse
    rendered = " ".join(str(getattr(m, "content", "")) for m in call["messages"])
    assert "budget analysis specialist" in rendered.lower()
    assert '"context"' in rendered
    assert '"question"' in rendered
    assert "private conversation" not in rendered


@pytest.mark.parametrize("kind", SPECIALIST_KINDS)
def test_all_specialist_roles_execute_through_autogen(kind):
    request = _request(kind)
    client = _client_for(request)

    result = asyncio.run(
        run_bounded_specialist(request, client_factory=lambda _: client)
    )

    assert result.error is None
    assert result.specialist == kind
    assert len(client.create_calls) == 1
    task = json.loads(client.create_calls[0]["messages"][-1].content)
    assert set(task["context"]) == CONTEXT_KEYS[kind]
    assert task["context"]["trip_id"] == str(request.trip_id)


def test_default_replay_client_executes_all_roles():
    for kind in SPECIALIST_KINDS:
        result = asyncio.run(run_bounded_specialist(_request(kind)))
        assert result.error is None
        assert result.specialist == kind
        assert result.findings


# ---------------------------------------------------------------------------
# Turn limits
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("limit", [0, 5, "2", 2.5])
def test_invalid_turn_limits_rejected(limit):
    with pytest.raises(ValueError):
        _request(max_turns=limit)


@pytest.mark.parametrize("limit", [1, 4])
def test_minimum_and_maximum_turn_limits_accepted(limit):
    assert _request(max_turns=limit).max_turns == limit


@pytest.mark.parametrize("limit", [1, 4])
def test_autogen_enforces_max_turns_as_hard_cap(limit):
    request = _request("budget_analysis", max_turns=limit)
    payload = _valid_response(request).model_dump_json()
    client = ReplayChatCompletionClient([payload] * (limit + 2))
    team = build_specialist_team(
        build_specialist_agent(request, client),
        request,
        termination_condition=NeverTermination(),
    )

    result = asyncio.run(
        team.run(task=TextMessage(content="Analyze this", source="langgraph"))
    )

    assert len(client.create_calls) == limit
    assert f"Maximum number of turns {limit} reached" in result.stop_reason
    assert len(result.messages) == limit + 1


@pytest.mark.parametrize("limit", [1, 4])
def test_run_bounded_specialist_passes_turn_cap(limit):
    request = _request("budget_analysis", max_turns=limit)
    payload = _valid_response(request).model_dump_json()
    client = ReplayChatCompletionClient([payload] * (limit + 2))

    result = asyncio.run(
        run_bounded_specialist(
            request,
            client_factory=lambda _: client,
            termination_condition=NeverTermination(),
        )
    )

    assert result.error is None
    assert len(client.create_calls) == limit


# ---------------------------------------------------------------------------
# Timeout and cancellation
# ---------------------------------------------------------------------------


def test_timeout_returns_controlled_failure_and_cancels_participant():
    request = _request("budget_analysis", timeout_seconds=0.1)
    client = CooperativeBlockingClient()

    result = asyncio.run(
        run_bounded_specialist(request, client_factory=lambda _: client)
    )

    assert result.error == "specialist_timeout"
    assert result.confidence == "insufficient"
    assert result.task_id == request.task_id
    assert client.started is True
    assert client.stopped is True
    assert client.token is not None and client.token.is_cancelled() is True


@pytest.mark.parametrize("timeout", [0, 31])
def test_invalid_timeout_rejected(timeout):
    with pytest.raises(ValueError):
        _request(timeout_seconds=timeout)


def test_global_timeout_cap_is_applied(monkeypatch):
    request = _request("budget_analysis", timeout_seconds=30.0)
    client = _client_for(request)
    seen = {}
    original = specialists._cancel_after

    async def observe(token, seconds, deadline_reached):
        seen["seconds"] = seconds
        await original(token, seconds, deadline_reached)

    monkeypatch.setattr(specialists, "_cancel_after", observe)
    monkeypatch.setattr(specialists.settings, "autogen_timeout_seconds", 5.0)
    result = asyncio.run(
        run_bounded_specialist(request, client_factory=lambda _: client)
    )

    assert result.error is None
    assert seen["seconds"] == 5.0


# ---------------------------------------------------------------------------
# Strict response validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "corruption",
    [
        "findings_integer",
        "findings_missing",
        "findings_empty",
        "evidence_integer",
        "unknowns_integer",
        "specialist_mismatch",
        "task_mismatch",
        "extra_field",
        "malformed_json",
        "not_object",
        "missing_task_id",
    ],
)
def test_validate_result_rejects_malformed_responses(corruption):
    request = _request("budget_analysis")
    valid = _valid_response(request)
    if corruption == "findings_integer":
        raw = valid.model_dump()
        raw["findings"] = 12345
    elif corruption == "findings_missing":
        raw = valid.model_dump(exclude={"findings"})
    elif corruption == "findings_empty":
        raw = valid.model_dump()
        raw["findings"] = ""
    elif corruption == "evidence_integer":
        raw = valid.model_dump()
        raw["evidence"] = [123]
    elif corruption == "unknowns_integer":
        raw = valid.model_dump()
        raw["unknowns"] = [123]
    elif corruption == "specialist_mismatch":
        raw = valid.model_dump()
        raw["specialist"] = "itinerary_analysis"
    elif corruption == "task_mismatch":
        raw = valid.model_dump()
        raw["task_id"] = uuid4()
    elif corruption == "extra_field":
        raw = {**valid.model_dump(), "unexpected": "value"}
    elif corruption == "malformed_json":
        raw = "{not valid json"
    elif corruption == "not_object":
        raw = "[1, 2, 3]"
    else:
        raw = valid.model_dump(exclude={"task_id"})

    with pytest.raises((ValueError, TypeError)):
        validate_result(request, raw)


def test_findings_integer_regression():
    """Regression for the original findings=12345 audit finding."""
    request = _request("budget_analysis")
    raw = _valid_response(request).model_dump()
    raw["findings"] = 12345

    with pytest.raises(ValueError, match="failed validation"):
        validate_result(request, raw)


def test_validate_result_revalidates_constructed_models():
    import warnings

    request = _request("budget_analysis")
    forged = _valid_response(request).model_copy(update={"findings": 12345})
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pytest.raises(ValueError, match="failed validation"):
            validate_result(request, forged)


def test_malformed_model_output_becomes_controlled_failure():
    request = _request("budget_analysis")
    payload = json.dumps(
        {
            "task_id": str(request.task_id),
            "specialist": "budget_analysis",
            "findings": 12345,
            "evidence": [],
            "unknowns": [],
            "confidence": "partial",
            "error": None,
        }
    )
    client = ReplayChatCompletionClient([payload])

    result = asyncio.run(
        run_bounded_specialist(request, client_factory=lambda _: client)
    )

    assert result.error == "specialist_validation_error"
    assert result.task_id == request.task_id
    assert result.confidence == "insufficient"
    assert "12345" not in result.findings


def test_client_setup_failure_returns_controlled_failure():
    request = _request("budget_analysis")

    def broken_factory(_request):
        raise RuntimeError("factory_boom")

    result = asyncio.run(
        run_bounded_specialist(request, client_factory=broken_factory)
    )

    assert result.error == "specialist_execution_error"
    assert result.task_id == request.task_id
    assert result.confidence == "insufficient"


def test_response_requires_task_id():
    with pytest.raises(ValueError):
        SpecialistResponse(
            specialist="budget_analysis",
            findings="Missing task identity.",
        )


# ---------------------------------------------------------------------------
# LangGraph integration and failure containment
# ---------------------------------------------------------------------------


def test_graph_uses_validated_specialist_findings(monkeypatch):
    from app.workflows import conversation_graph

    seen = []

    async def valid(request):
        seen.append(request)
        return _valid_response(
            request,
            findings="Validated specialist findings.",
            unknowns=["No live prices."],
        )

    monkeypatch.setattr(conversation_graph, "run_bounded_specialist", valid)
    state = asyncio.run(
        conversation_graph.build_conversation_graph().ainvoke(
            {
                "user_content": "Budget?",
                "trip_context": _ctx().model_dump(mode="json"),
                "history": [{"content": "private conversation history"}],
            }
        )
    )

    assert seen[0].user_question == "Budget?"
    assert "private conversation history" not in seen[0].model_dump_json()
    assert "Validated specialist findings." in state["assistant_reply"]
    assert "Unknowns: No live prices." in state["assistant_reply"]


def test_graph_rejects_forged_findings_and_falls_back(monkeypatch):
    from app.workflows import conversation_graph

    async def forged(request):
        data = _valid_response(request).model_dump()
        data["findings"] = 12345
        return data

    monkeypatch.setattr(conversation_graph, "run_bounded_specialist", forged)
    state = asyncio.run(
        conversation_graph.build_conversation_graph().ainvoke(
            {"user_content": "Budget?", "trip_context": _ctx().model_dump(mode="json")}
        )
    )

    assert "30,000" in state["assistant_reply"]
    assert "12345" not in state["assistant_reply"]
    assert "budget fit:" in state["assistant_reply"]


def test_graph_contains_specialist_exceptions(monkeypatch):
    from app.workflows import conversation_graph

    async def broken(request):
        raise RuntimeError("specialist_boom")

    monkeypatch.setattr(conversation_graph, "run_bounded_specialist", broken)
    state = asyncio.run(
        conversation_graph.build_conversation_graph().ainvoke(
            {"user_content": "Budget?", "trip_context": _ctx().model_dump(mode="json")}
        )
    )

    assert "30,000" in state["assistant_reply"]
    assert "budget fit:" in state["assistant_reply"]


def test_graph_contains_context_projection_failures(monkeypatch):
    from app.workflows import conversation_graph

    def broken_projection(*args, **kwargs):
        raise ValueError("projection_boom")

    monkeypatch.setattr(conversation_graph, "project_context", broken_projection)
    state = asyncio.run(
        conversation_graph.build_conversation_graph().ainvoke(
            {"user_content": "Budget?", "trip_context": _ctx().model_dump(mode="json")}
        )
    )

    assert "30,000" in state["assistant_reply"]
    assert "budget fit:" in state["assistant_reply"]


# ---------------------------------------------------------------------------
# Context isolation and request identity
# ---------------------------------------------------------------------------


def test_projection_builds_minimal_isolated_contexts():
    ctx = _ctx()
    proposal = _proposal()

    destination = project_context("destination_research", ctx, proposal, ["history"])
    itinerary = project_context("itinerary_analysis", ctx, proposal, [])
    budget = project_context("budget_analysis", ctx, proposal, [])

    assert isinstance(destination, DestinationResearchContext)
    assert isinstance(itinerary, ItineraryAnalysisContext)
    assert isinstance(budget, BudgetAnalysisContext)

    assert set(destination.model_dump()) == CONTEXT_KEYS["destination_research"]
    assert set(itinerary.model_dump()) == CONTEXT_KEYS["itinerary_analysis"]
    assert set(budget.model_dump()) == CONTEXT_KEYS["budget_analysis"]

    assert destination.destination == "Hyderabad"
    assert destination.interests == ["history"]
    assert destination.attractions[0].source == "mock_fixture"
    assert destination.attractions[0].latitude == pytest.approx(17.3616)

    assert itinerary.stops[0].opening_hours_status == "not_verified"
    assert itinerary.stops[0].latitude == pytest.approx(17.3616)
    assert itinerary.stops[0].day == 1
    assert len(itinerary.routes) == 2
    assert itinerary.routes[0].duration_seconds == pytest.approx(420)
    assert itinerary.routes[0].origin.latitude == pytest.approx(17.4126)
    assert itinerary.day_windows[0].start_minute == 540
    assert itinerary.max_daily_travel_minutes == 180
    assert itinerary.default_visit_minutes == 90

    assert budget.travellers == 2
    assert budget.budget == 30000.0
    assert budget.currency == "INR"
    assert budget.budget_fit == "within_budget"
    assert budget.estimated_total == pytest.approx(2.0)
    assert budget.costs[0].amount_paise == 200
    assert budget.costs[0].provenance == "quoted"

    for projected in (destination, itinerary, budget):
        rendered = projected.model_dump_json()
        assert "private" not in rendered
        assert "approval" not in rendered
        assert "conversation" not in rendered
        assert "access_token" not in rendered
        assert "db_session" not in rendered
        assert "user_email" not in rendered
        assert ctx.workflow_status not in rendered
        assert ctx.approval_status not in rendered
        assert ctx.warnings[0] not in rendered
        assert "Pune" not in rendered

    # Destination and budget contexts contain no trip dates at all; itinerary
    # day windows contain only the scheduling dates they actually need.
    assert ctx.departure_date not in destination.model_dump_json()
    assert ctx.return_date not in destination.model_dump_json()
    assert ctx.departure_date not in budget.model_dump_json()
    assert ctx.return_date not in budget.model_dump_json()


def test_cross_trip_and_wrong_role_rejected():
    request = _request("budget_analysis")
    for mismatch in ({"trip_id": uuid4()}, {"specialist": "destination_research"}):
        with pytest.raises(ValueError, match="role and trip"):
            SpecialistRequest.model_validate({**request.model_dump(), **mismatch})

    nested = request.model_dump()
    nested["context"]["trip_id"] = uuid4()
    with pytest.raises(ValueError, match="role and trip"):
        SpecialistRequest.model_validate(nested)


def test_wrong_context_type_rejected():
    ctx = _ctx()
    destination_context = project_context("destination_research", ctx, _proposal(), [])
    with pytest.raises(ValueError, match="role and trip"):
        SpecialistRequest(
            trip_id=ctx.trip_id,
            specialist="budget_analysis",
            context=destination_context,
        )
