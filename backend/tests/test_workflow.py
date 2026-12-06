"""Stage B-D integration tests: LangGraph workflow, AutoGen boundary, HITL."""

import asyncio
import json
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select, text

from app.agents import discovery
from app.agents.attraction_research import (
    AgentSubsystemError,
    AgentSubsystemTransientError,
    AgentSubsystemTimeout,
    AgentSubsystemValidationError,
    AttractionResearchInput,
    parse_research_output,
    run_attraction_research,
)
from app.agents.discovery import discover_attractions
from app.db.engine import async_session_factory
from app.db.models.agent_execution import AgentExecution
from app.db.models.human_decision import HumanDecision
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.planned_visit import PlannedVisit
from app.db.models.trip import Trip
from app.db.models.trip_attraction import TripAttraction
from app.db.models.workflow_registry import WorkflowRegistry
from app.db.models.workflow_run import WorkflowRun
from app.schemas.attraction import AttractionSearchResult
from app.schemas.travel import TravelRequest
from app.schemas.workflow import DecisionRequest
from app.services.agent_runs import run_bounded_attraction_research
from app.services.decisions import DecisionError, record_decision
from app.services.itinerary import content_hash
from app.services.version_store import ImmutableVersionError, store_itinerary_version
from app.tools.attraction_data import MOCK_ATTRACTIONS
from app.workflows.runtime import WorkflowRuntime
from app.workflows.nodes import research_attractions
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

REQUEST = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-01-10",
    "return_date": "2027-01-12",
    "travellers": 2,
    "interests": [],
    "budget": 30000,
    "currency": "INR",
}


def run_with_runtime(case):
    async def wrapper():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            return await case(runtime)
        finally:
            await runtime.stop()

    return asyncio.run(wrapper())


def _fake_discovery():
    async def fake_discover(destination: str, interests: list[str]) -> AttractionSearchResult:
        return AttractionSearchResult.model_validate(
            {
                "destination": destination,
                "attractions": MOCK_ATTRACTIONS["hyderabad"],
                "is_mock": True,
            }
        )

    return fake_discover


async def _submit(runtime: WorkflowRuntime, workflow_id, decision: dict) -> dict:
    async with async_session_factory() as session:
        await record_decision(
            session, workflow_id, DecisionRequest.model_validate(decision)
        )
    return await runtime.resume(workflow_id, decision)


def test_workflow_progresses_to_human_review():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        snap = await runtime.snapshot(workflow_id)
        values = snap["values"]

        assert snap["interrupted"] is True
        assert snap["next"] == ["review"]
        assert values["workflow_status"] == "awaiting_review"
        assert values["itinerary_version"] == 1
        proposal = values["proposal"]
        assert [visit["day"] for visit in proposal["visits"]] == [1, 2, 3]
        assert {visit["place_id"] for visit in proposal["visits"]} == {
            "hyd_001",
            "hyd_002",
            "hyd_003",
        }
        assert proposal["budget_fit"] == "unknown"
        assert proposal["budget_confidence"] == "unknown"
        assert proposal["budget_breakdown"] is not None
        assert proposal["solver_optimality"] == "optimal"
        assert proposal["schedule_status"] == "conditional"
        assert proposal["estimated_total_cost"] is None
        assert proposal["is_mock_data"] is True
        assert values["content_hash"] == content_hash(proposal)
        # Cross-framework boundary: only the validated AutoGen result entered state.
        assert values["research"]["generated_by"] == "autogen_agentchat"
        assert all(
            item["source"] == "mock_fixture"
            for item in values["research"]["attractions"]
        )

        async with async_session_factory() as session:
            run = await session.get(WorkflowRun, workflow_id)
            assert run is not None
            assert run.status == "awaiting_review"
            assert run.approval_status == "pending"
            trip = await session.get(Trip, run.trip_id)
            assert trip is not None and trip.destination == "Hyderabad"
            assert trip.status == "proposal_pending"
            version = await session.get(ItineraryVersion, (workflow_id, 1))
            assert version is not None
            assert version.content_hash == values["content_hash"]
            planned = (
                await session.scalars(
                    select(PlannedVisit)
                    .where(PlannedVisit.workflow_id == workflow_id)
                    .order_by(PlannedVisit.day, PlannedVisit.place_id)
                )
            ).all()
            assert [row.day for row in planned] == [1, 2, 3]
            assert {row.place_id for row in planned} == {
                "hyd_001",
                "hyd_002",
                "hyd_003",
            }
            assert all(
                row.start_time is not None and row.duration_minutes == 90
                for row in planned
            )
            attractions = (
                await session.scalars(
                    select(TripAttraction).where(
                        TripAttraction.workflow_id == workflow_id
                    )
                )
            ).all()
            assert len(attractions) == 3
            assert all(item.source == "mock_fixture" for item in attractions)
            execution = await session.scalar(
                select(AgentExecution).where(AgentExecution.workflow_id == workflow_id)
            )
            assert execution is not None
            assert execution.status == "completed"
            assert execution.output["generated_by"] == "autogen_agentchat"
            assert execution.model == "autogen_agentchat:deterministic"

    run_with_runtime(case)


def test_registry_and_trip_exist_before_graph_execution(monkeypatch):
    async def case(runtime: WorkflowRuntime):
        graph = runtime.graph
        original_astream = graph.astream

        async def verify_registration(initial, config, *, stream_mode):
            thread_id = config["configurable"]["thread_id"]
            workflow_id = UUID(thread_id)
            async with async_session_factory() as session:
                registry = await session.get(WorkflowRegistry, workflow_id)
                run = await session.get(WorkflowRun, workflow_id)
                assert registry is not None
                assert registry.checkpoint_thread_id == thread_id
                assert registry.trip_id is not None
                assert registry.initial_state["trip_id"] == str(registry.trip_id)
                assert registry.lifecycle_status == "running"
                assert run is not None and run.status == "registered"
            async for item in original_astream(
                initial, config, stream_mode=stream_mode
            ):
                yield item

        monkeypatch.setattr(graph, "astream", verify_registration)
        workflow_id = await runtime.start_workflow(
            TravelRequest.model_validate(REQUEST)
        )
        registry = await _get_registry(workflow_id)
        assert registry.trip_id is not None
        assert registry.lifecycle_status == "awaiting_review"

    run_with_runtime(case)


async def _get_registry(workflow_id: UUID) -> WorkflowRegistry | None:
    async with async_session_factory() as session:
        return await session.get(WorkflowRegistry, workflow_id)


def test_restart_recovers_crash_after_registration_before_graph_start():
    async def case():
        request = TravelRequest.model_validate(REQUEST)
        workflow_id = uuid4()
        initial = {
            "workflow_id": str(workflow_id),
            "access_token_hash": None,
            "request": request.model_dump(mode="json"),
            "workflow_status": "received",
            "approval_status": "pending",
            "itinerary_version": 0,
            "feedback": [],
        }
        first = WorkflowRuntime()
        await first.start()
        try:
            await first._register_workflow(workflow_id, initial, request)
            registry = await _get_registry(workflow_id)
            assert registry is not None
            assert registry.trip_id is not None
            assert registry.execution_started_at is None
        finally:
            await first.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            report = await recovered.reconcile_workflows(
                workflow_id, dry_run=True
            )
            assert report["dry_run"] is True
            assert report["workflows_recovered"] == 0
            registry = await _get_registry(workflow_id)
            assert registry.lifecycle_status == "registered"
            assert registry.execution_started_at is None

            assert await recovered.recover_incomplete_workflows() == 1
            snapshot = await recovered.snapshot(workflow_id)
            assert snapshot["interrupted"] is True
            assert snapshot["values"]["workflow_status"] == "awaiting_review"
            registry = await _get_registry(workflow_id)
            assert registry.lifecycle_status == "awaiting_review"
            assert registry.recovery_status == "healthy"
            assert registry.last_reconciled_at is not None
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_inconsistent_registry_and_run_status_uses_registry_as_authoritative():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            workflow_id = await runtime.start_workflow(
                TravelRequest.model_validate(REQUEST)
            )
            async with async_session_factory() as session, session.begin():
                run = await session.get(WorkflowRun, workflow_id)
                run.status = "created"
                # Leave WorkflowRegistry.lifecycle_status as "awaiting_review"
        finally:
            await runtime.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            assert await recovered.recover_incomplete_workflows() == 0
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_concurrent_workflows_keep_checkpoint_state_isolated():
    async def case(runtime: WorkflowRuntime):
        hyderabad = TravelRequest.model_validate(REQUEST)
        puri = TravelRequest.model_validate(
            {**REQUEST, "destination": "Puri"}
        )
        workflow_ids = await asyncio.gather(
            runtime.start_workflow(hyderabad),
            runtime.start_workflow(puri),
        )

        assert workflow_ids[0] != workflow_ids[1]
        snapshots = await asyncio.gather(
            *(runtime.snapshot(workflow_id) for workflow_id in workflow_ids)
        )
        assert [
            snapshot["values"]["request"]["destination"]
            for snapshot in snapshots
        ] == ["Hyderabad", "Puri"]
        assert snapshots[0]["interrupted"] is True
        assert snapshots[1]["values"]["workflow_status"] == "no_attractions"
        assert snapshots[1]["interrupted"] is False

    run_with_runtime(case)


def test_autogen_structured_output_validation():
    async def case():
        research_input = AttractionResearchInput(
            workflow_id=uuid4(), destination="Hyderabad", interests=[]
        )
        output = await run_attraction_research(
            research_input, discover=_fake_discovery()
        )
        assert output.generated_by == "autogen_agentchat"
        assert len(output.attractions) == 3
        assert all(item.source == "mock_fixture" for item in output.attractions)

        with pytest.raises(AgentSubsystemValidationError):
            parse_research_output("not-json", research_input)

        wrong_destination = json.dumps(
            {
                "destination": "Pune",
                "attractions": [],
                "is_mock": True,
                "generated_by": "autogen_agentchat",
            }
        )
        with pytest.raises(AgentSubsystemValidationError):
            parse_research_output(wrong_destination, research_input)

        duplicated = MOCK_ATTRACTIONS["hyderabad"][0]
        duplicate_output = json.dumps(
            {
                "destination": "Hyderabad",
                "attractions": [duplicated, duplicated],
                "is_mock": True,
                "generated_by": "autogen_agentchat",
            }
        )
        with pytest.raises(AgentSubsystemValidationError):
            parse_research_output(duplicate_output, research_input)

    asyncio.run(case())


def test_autogen_failure_is_persisted_and_routes_to_failed(monkeypatch):
    async def boom(destination: str, interests: list[str]):
        raise discovery.DiscoveryError("simulated MCP outage")

    monkeypatch.setattr(discovery, "discover_attractions", boom)

    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        snap = await runtime.snapshot(workflow_id)
        assert snap["values"]["workflow_status"] == "failed"
        assert snap["values"]["error"]["code"] == "agent_transient_failure"
        assert snap["next"] == []

        async with async_session_factory() as session:
            run = await session.get(WorkflowRun, workflow_id)
            assert run is not None and run.status == "failed"
            execution = await session.scalar(
                select(AgentExecution).where(AgentExecution.workflow_id == workflow_id)
            )
            assert execution is not None
            assert execution.status == "failed"
            assert execution.error_code == "agent_transient_failure"
            assert execution.attempts == 2
            assert execution.request_count == 2

    run_with_runtime(case)


def test_autogen_attempt_limit_is_not_reset_after_failure():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        async with async_session_factory() as session, session.begin():
            await session.execute(
                delete(AgentExecution).where(
                    AgentExecution.workflow_id == workflow_id
                )
            )

        calls = 0

        async def fail_once_per_invocation(destination: str, interests: list[str]):
            nonlocal calls
            calls += 1
            raise AgentSubsystemTransientError("temporary failure")

        research_input = AttractionResearchInput(
            workflow_id=workflow_id, destination="Hyderabad", interests=[]
        )
        with pytest.raises(AgentSubsystemTransientError):
            await run_bounded_attraction_research(
                research_input,
                discover=fail_once_per_invocation,
                max_attempts=1,
            )
        with pytest.raises(AgentSubsystemError):
            await run_bounded_attraction_research(
                research_input,
                discover=fail_once_per_invocation,
                max_attempts=1,
            )

        assert calls == 1
        async with async_session_factory() as session:
            execution = await session.scalar(
                select(AgentExecution).where(
                    AgentExecution.workflow_id == workflow_id
                )
            )
            assert execution.status == "failed"
            assert execution.attempts == 1
            assert execution.error_code == "agent_transient_failure"

    run_with_runtime(case)


def test_completed_autogen_execution_is_reused():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))

        async def forbidden(destination: str, interests: list[str]):
            raise AssertionError("completed execution must be reused, not re-run")

        output = await run_bounded_attraction_research(
            AttractionResearchInput(
                workflow_id=workflow_id, destination="Hyderabad", interests=[]
            ),
            discover=forbidden,
        )
        assert len(output["attractions"]) == 3

    run_with_runtime(case)


def test_replayed_research_node_does_not_rewrite_persisted_evidence():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        snapshot = await runtime.snapshot(workflow_id)
        async with async_session_factory() as session, session.begin():
            run = await session.get(WorkflowRun, workflow_id)
            run.status = "research_completed"
            rows = (
                await session.scalars(
                    select(TripAttraction).where(
                        TripAttraction.workflow_id == workflow_id
                    )
                )
            ).all()
            original_ids = {row.place_id: row.id for row in rows}

        await research_attractions(snapshot["values"])

        async with async_session_factory() as session:
            rows = (
                await session.scalars(
                    select(TripAttraction).where(
                        TripAttraction.workflow_id == workflow_id
                    )
                )
            ).all()
            assert {row.place_id: row.id for row in rows} == original_ids
            run = await session.get(WorkflowRun, workflow_id)
            assert run.status == "research_completed"

    run_with_runtime(case)


def test_in_flight_execution_is_retried_after_crash():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        async with async_session_factory() as session, session.begin():
            execution = await session.scalar(
                select(AgentExecution).where(AgentExecution.workflow_id == workflow_id)
            )
            execution.status = "running"
            execution.output = None

        calls: list[int] = []

        async def fake_discover(destination: str, interests: list[str]):
            calls.append(1)
            return AttractionSearchResult.model_validate(
                {
                    "destination": destination,
                    "attractions": MOCK_ATTRACTIONS["hyderabad"],
                    "is_mock": True,
                }
            )

        output = await run_bounded_attraction_research(
            AttractionResearchInput(
                workflow_id=workflow_id, destination="Hyderabad", interests=[]
            ),
            discover=fake_discover,
        )
        assert calls == [1]
        assert len(output["attractions"]) == 3

        async with async_session_factory() as session:
            execution = await session.scalar(
                select(AgentExecution).where(AgentExecution.workflow_id == workflow_id)
            )
            assert execution.status == "completed"
            assert execution.attempts == 2
            assert execution.request_count == 2

    run_with_runtime(case)


def test_hitl_approval_completes_workflow():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]
        decision = {
            "itinerary_version": 1,
            "content_hash": values["content_hash"],
            "decision": "approve",
        }
        await _submit(runtime, workflow_id, decision)

        snap = await runtime.snapshot(workflow_id)
        assert snap["values"]["workflow_status"] == "completed"
        assert snap["values"]["approval_status"] == "approved"
        assert snap["values"]["final_itinerary"]["visits"] == values["proposal"]["visits"]
        assert snap["next"] == []

        async with async_session_factory() as session:
            run = await session.get(WorkflowRun, workflow_id)
            assert run.status == "completed"
            assert run.approval_status == "approved"
            trip = await session.get(Trip, run.trip_id)
            assert trip.status == "approved"
            row = await session.get(HumanDecision, (workflow_id, 1))
            assert row is not None and row.resume_status == "resumed"

    run_with_runtime(case)


def test_hitl_rejection():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]
        await _submit(
            runtime,
            workflow_id,
            {
                "itinerary_version": 1,
                "content_hash": values["content_hash"],
                "decision": "reject",
                "feedback": "Dates do not work",
            },
        )
        snap = await runtime.snapshot(workflow_id)
        assert snap["values"]["workflow_status"] == "rejected"
        assert snap["values"]["approval_status"] == "rejected"
        assert snap["next"] == []

        async with async_session_factory() as session:
            run = await session.get(WorkflowRun, workflow_id)
            assert run.status == "rejected"
            assert run.approval_status == "rejected"

    run_with_runtime(case)


def test_hitl_modification_creates_new_version():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]
        first_hash = values["content_hash"]

        await _submit(
            runtime,
            workflow_id,
            {
                "itinerary_version": 1,
                "content_hash": first_hash,
                "decision": "modify",
                "feedback": "hyd_003, hyd_001",
            },
        )

        snap = await runtime.snapshot(workflow_id)
        assert snap["values"]["workflow_status"] == "awaiting_review"
        assert snap["values"]["itinerary_version"] == 2
        assert snap["interrupted"] is True
        assert snap["values"]["content_hash"] != first_hash
        assert [visit["place_id"] for visit in snap["values"]["proposal"]["visits"]] == [
            "hyd_003",
            "hyd_001",
        ]

        async with async_session_factory() as session:
            version_one = await session.get(ItineraryVersion, (workflow_id, 1))
            version_two = await session.get(ItineraryVersion, (workflow_id, 2))
            assert version_one.content_hash == first_hash
            assert [v["day"] for v in version_one.proposal["visits"]] == [1, 2, 3]
            assert {v["place_id"] for v in version_one.proposal["visits"]} == {
                "hyd_001",
                "hyd_002",
                "hyd_003",
            }
            assert version_two is not None
            assert version_two.content_hash == snap["values"]["content_hash"]
            planned = (
                await session.scalars(
                    select(PlannedVisit)
                    .where(
                        PlannedVisit.workflow_id == workflow_id,
                        PlannedVisit.version == 2,
                    )
                    .order_by(PlannedVisit.day, PlannedVisit.start_time)
                )
            ).all()
            # Dates come from CP-SAT; the reviewer fixes the order of the stops.
            solved = version_two.proposal["visits"]
            assert version_two.proposal["solver_optimality"] == "optimal"
            assert [(row.day, row.place_id) for row in planned] == [
                (visit["day"], visit["place_id"]) for visit in solved
            ]
            assert all(row.start_time and row.duration_minutes > 0 for row in planned)

        await _submit(
            runtime,
            workflow_id,
            {
                "itinerary_version": 2,
                "content_hash": snap["values"]["content_hash"],
                "decision": "approve",
            },
        )
        final = await runtime.snapshot(workflow_id)
        assert final["values"]["workflow_status"] == "completed"
        assert final["values"]["itinerary_version"] == 2
        assert [v["place_id"] for v in final["values"]["final_itinerary"]["visits"]] == [
            "hyd_003",
            "hyd_001",
        ]

    run_with_runtime(case)


def test_duplicate_decision_is_rejected():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]
        decision = {
            "itinerary_version": 1,
            "content_hash": values["content_hash"],
            "decision": "modify",
            "feedback": "hyd_003, hyd_001",
        }
        await _submit(runtime, workflow_id, decision)

        with pytest.raises(DecisionError) as excinfo:
            async with async_session_factory() as session:
                await record_decision(
                    session, workflow_id, DecisionRequest.model_validate(decision)
                )
        assert excinfo.value.code == "duplicate_decision"

    run_with_runtime(case)


def test_stale_itinerary_version_is_rejected():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]
        async with async_session_factory() as session, session.begin():
            run = await session.get(WorkflowRun, workflow_id)
            run.itinerary_version = 2

        with pytest.raises(DecisionError) as excinfo:
            async with async_session_factory() as session:
                await record_decision(
                    session,
                    workflow_id,
                    DecisionRequest.model_validate(
                        {
                            "itinerary_version": 1,
                            "content_hash": values["content_hash"],
                            "decision": "approve",
                        }
                    ),
                )
        assert excinfo.value.code == "stale_itinerary_version"

    run_with_runtime(case)


def test_content_hash_mismatch_is_rejected():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        with pytest.raises(DecisionError) as excinfo:
            async with async_session_factory() as session:
                await record_decision(
                    session,
                    workflow_id,
                    DecisionRequest.model_validate(
                        {
                            "itinerary_version": 1,
                            "content_hash": "0" * 64,
                            "decision": "approve",
                        }
                    ),
                )
        assert excinfo.value.code == "content_hash_mismatch"

    run_with_runtime(case)


def test_restart_recovers_committed_review_boundary():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            workflow_id = await runtime.start_workflow(
                TravelRequest.model_validate(REQUEST)
            )
            values = (await runtime.snapshot(workflow_id))["values"]
            decision = {
                "itinerary_version": 1,
                "content_hash": values["content_hash"],
                "decision": "approve",
            }
            # Commit the decision, then simulate a crash before resuming the graph.
            async with async_session_factory() as session:
                await record_decision(
                    session, workflow_id, DecisionRequest.model_validate(decision)
                )
        finally:
            await runtime.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            resumed = await recovered.recover_pending_decisions()
            assert resumed == 1
            snap = await recovered.snapshot(workflow_id)
            assert snap["values"]["workflow_status"] == "completed"
            assert snap["values"]["approval_status"] == "approved"
            async with async_session_factory() as session:
                run = await session.get(WorkflowRun, workflow_id)
                assert run.status == "completed"
                row = await session.get(HumanDecision, (workflow_id, 1))
                assert row.resume_status == "resumed"
                assert row.resumed_at is not None
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_restart_recovers_incomplete_workflow_before_review():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            workflow_id = await runtime.start_workflow(
                TravelRequest.model_validate(REQUEST)
            )
            await runtime.graph.aupdate_state(
                runtime.config(workflow_id),
                {"workflow_status": "created"},
                as_node="create_trip",
            )
            async with async_session_factory() as session, session.begin():
                run = await session.get(WorkflowRun, workflow_id)
                run.status = "created"
                trip = await session.get(Trip, run.trip_id)
                trip.status = "workflow_started"
                registry = await session.get(WorkflowRegistry, workflow_id)
                registry.lifecycle_status = "created"
        finally:
            await runtime.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            assert await recovered.recover_incomplete_workflows() == 1
            snapshot = await recovered.snapshot(workflow_id)
            assert snapshot["interrupted"] is True
            assert snapshot["next"] == ["review"]
            assert snapshot["values"]["workflow_status"] == "awaiting_review"
            async with async_session_factory() as session:
                run = await session.get(WorkflowRun, workflow_id)
                assert run.status == "awaiting_review"
                trip = await session.get(Trip, run.trip_id)
                assert trip.status == "proposal_pending"
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_mcp_attraction_server_integration():
    async def case():
        result = await discover_attractions("Hyderabad", ["Museum"])
        assert result.is_mock is True
        assert [item.place_id for item in result.attractions] == ["hyd_003"]
        assert all(item.source == "mock_fixture" for item in result.attractions)
        assert all(
            item.opening_hours_status == "not_verified" for item in result.attractions
        )

    asyncio.run(case())


def test_no_external_http_calls_during_autogen_execution(monkeypatch):
    import httpx

    async def forbidden(*args, **kwargs):
        raise AssertionError("external HTTP call attempted during automated tests")

    monkeypatch.setattr(httpx.AsyncClient, "send", forbidden)

    async def case():
        research_input = AttractionResearchInput(
            workflow_id=uuid4(), destination="Hyderabad", interests=[]
        )
        output = await run_attraction_research(
            research_input, discover=_fake_discovery()
        )
        assert len(output.attractions) == 3

    asyncio.run(case())


def test_autogen_timeout_is_bounded():
    async def case():
        async def slow_discover(destination: str, interests: list[str]):
            await asyncio.sleep(1)
            return AttractionSearchResult.model_validate(
                {
                    "destination": destination,
                    "attractions": MOCK_ATTRACTIONS["hyderabad"],
                    "is_mock": True,
                }
            )

        research_input = AttractionResearchInput(
            workflow_id=uuid4(), destination="Hyderabad", interests=[]
        )
        with pytest.raises(AgentSubsystemTimeout):
            await run_attraction_research(
                research_input, discover=slow_discover, timeout_seconds=0.05
            )

    asyncio.run(case())


def test_itinerary_version_cannot_be_overwritten():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]

        with pytest.raises(ImmutableVersionError):
            async with async_session_factory() as session, session.begin():
                await store_itinerary_version(
                    session, values["proposal"], "0" * 64
                )

        async with async_session_factory() as session:
            version = await session.get(ItineraryVersion, (workflow_id, 1))
            assert version.content_hash == values["content_hash"]
            assert version.proposal["visits"] == values["proposal"]["visits"]

    run_with_runtime(case)


def test_checkpoint_survives_runtime_restart_and_is_postgres_backed():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            assert isinstance(runtime._saver, AsyncPostgresSaver)
            workflow_id = await runtime.start_workflow(
                TravelRequest.model_validate(REQUEST)
            )
            values = (await runtime.snapshot(workflow_id))["values"]
        finally:
            await runtime.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            snap = await recovered.snapshot(workflow_id)
            assert snap["interrupted"] is True
            assert snap["next"] == ["review"]
            assert snap["values"]["content_hash"] == values["content_hash"]
            assert snap["values"]["itinerary_version"] == 1

            await _submit(
                recovered,
                workflow_id,
                {
                    "itinerary_version": 1,
                    "content_hash": values["content_hash"],
                    "decision": "approve",
                },
            )
            final = await recovered.snapshot(workflow_id)
            assert final["values"]["workflow_status"] == "completed"
            assert final["next"] == []
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_failed_decision_leaves_no_partial_state():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]

        with pytest.raises(DecisionError) as excinfo:
            async with async_session_factory() as session:
                await record_decision(
                    session,
                    workflow_id,
                    DecisionRequest.model_validate(
                        {
                            "itinerary_version": 1,
                            "content_hash": "0" * 64,
                            "decision": "approve",
                        }
                    ),
                )
        assert excinfo.value.code == "content_hash_mismatch"

        async with async_session_factory() as session:
            run = await session.get(WorkflowRun, workflow_id)
            assert run.status == "awaiting_review"
            assert run.approval_status == "pending"
            assert run.content_hash == values["content_hash"]
            assert run.itinerary_version == 1
            trip = await session.get(Trip, run.trip_id)
            assert trip.status == "proposal_pending"
            assert await session.get(HumanDecision, (workflow_id, 1)) is None
            versions = (
                await session.scalars(
                    select(ItineraryVersion).where(
                        ItineraryVersion.workflow_id == workflow_id
                    )
                )
            ).all()
            assert len(versions) == 1

    run_with_runtime(case)


def test_failed_modification_rolls_back_new_version():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]

        with pytest.raises(DecisionError) as excinfo:
            async with async_session_factory() as session:
                await record_decision(
                    session,
                    workflow_id,
                    DecisionRequest.model_validate(
                        {
                            "itinerary_version": 1,
                            "content_hash": values["content_hash"],
                            "decision": "modify",
                            "feedback": "hyd_999",
                        }
                    ),
                )
        assert excinfo.value.code == "invalid_modification"

        async with async_session_factory() as session:
            run = await session.get(WorkflowRun, workflow_id)
            assert run.itinerary_version == 1
            assert run.content_hash == values["content_hash"]
            assert run.status == "awaiting_review"
            assert await session.get(ItineraryVersion, (workflow_id, 2)) is None
            assert await session.get(HumanDecision, (workflow_id, 1)) is None

    run_with_runtime(case)


def test_concurrent_identical_decisions_only_one_is_recorded():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        values = (await runtime.snapshot(workflow_id))["values"]
        decision = DecisionRequest.model_validate(
            {
                "itinerary_version": 1,
                "content_hash": values["content_hash"],
                "decision": "approve",
            }
        )

        async def attempt():
            async with async_session_factory() as session:
                return await record_decision(session, workflow_id, decision)

        results = await asyncio.gather(attempt(), attempt(), return_exceptions=True)
        successes = [result for result in results if isinstance(result, dict)]
        errors = [result for result in results if isinstance(result, DecisionError)]
        assert len(successes) == 1
        assert len(errors) == 1
        assert errors[0].code in {"duplicate_decision", "invalid_workflow_state"}

        async with async_session_factory() as session:
            rows = (
                await session.scalars(
                    select(HumanDecision).where(
                        HumanDecision.workflow_id == workflow_id
                    )
                )
            ).all()
            assert len(rows) == 1
            assert rows[0].decision["decision"] == "approve"

        second_runtime = WorkflowRuntime()
        await second_runtime.start()
        try:
            results = await asyncio.gather(
                runtime.resume(workflow_id, decision.model_dump(mode="json")),
                second_runtime.resume(
                    workflow_id, decision.model_dump(mode="json")
                ),
                return_exceptions=True,
            )
            assert all(isinstance(result, dict) for result in results), results
        finally:
            await second_runtime.stop()
        snap = await runtime.snapshot(workflow_id)
        assert snap["values"]["workflow_status"] == "completed"
        assert snap["next"] == []

    run_with_runtime(case)


def test_workflow_rejects_non_inr_request():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(
            TravelRequest.model_validate({**REQUEST, "currency": "USD"})
        )
        snap = await runtime.snapshot(workflow_id)
        assert snap["values"]["workflow_status"] == "failed"
        assert snap["values"]["error"]["code"] == "invalid_requirements"
        assert "INR" in snap["values"]["error"]["message"]

        async with async_session_factory() as session:
            assert await session.get(WorkflowRun, workflow_id) is None

    run_with_runtime(case)


def test_recovery_is_idempotent_after_graph_completed():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            workflow_id = await runtime.start_workflow(
                TravelRequest.model_validate(REQUEST)
            )
            values = (await runtime.snapshot(workflow_id))["values"]
            decision = {
                "itinerary_version": 1,
                "content_hash": values["content_hash"],
                "decision": "approve",
            }
            async with async_session_factory() as session:
                await record_decision(
                    session, workflow_id, DecisionRequest.model_validate(decision)
                )
            await runtime.resume(workflow_id, decision)

            # Simulate a crash after the graph advanced but before the outbox
            # row was marked resumed.
            async with async_session_factory() as session, session.begin():
                row = await session.get(HumanDecision, (workflow_id, 1))
                row.resume_status = "pending"
                row.resumed_at = None
        finally:
            await runtime.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            assert await recovered.recover_pending_decisions() == 1
            snap = await recovered.snapshot(workflow_id)
            assert snap["values"]["workflow_status"] == "completed"
            assert snap["values"]["approval_status"] == "approved"
            assert snap["next"] == []
            async with async_session_factory() as session:
                row = await session.get(HumanDecision, (workflow_id, 1))
                assert row.resume_status == "resumed"
                assert row.resumed_at is not None
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_recovery_after_review_checkpoint_before_finalize():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            workflow_id = await runtime.start_workflow(
                TravelRequest.model_validate(REQUEST)
            )
            values = (await runtime.snapshot(workflow_id))["values"]
            decision = {
                "itinerary_version": 1,
                "content_hash": values["content_hash"],
                "decision": "approve",
            }
            async with async_session_factory() as session:
                await record_decision(
                    session, workflow_id, DecisionRequest.model_validate(decision)
                )

            # Simulate the review checkpoint written before finalize ran. The
            # graph has consumed the interrupt but the outbox row is pending.
            await runtime.graph.aupdate_state(
                runtime.config(workflow_id),
                {
                    "workflow_status": "completed",
                    "approval_status": "approved",
                    "final_itinerary": values["proposal"],
                    "last_decision": decision,
                },
                as_node="review",
            )
            snap = await runtime.snapshot(workflow_id)
            assert snap["next"] == ["finalize"]
            assert snap["interrupted"] is False
        finally:
            await runtime.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            assert await recovered.recover_pending_decisions() == 1
            snap = await recovered.snapshot(workflow_id)
            assert snap["values"]["workflow_status"] == "completed"
            assert snap["values"]["approval_status"] == "approved"
            assert snap["next"] == []
            async with async_session_factory() as session:
                row = await session.get(HumanDecision, (workflow_id, 1))
                assert row.resume_status == "resumed"
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_recovery_applies_modification_and_pauses_for_new_version():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        try:
            workflow_id = await runtime.start_workflow(
                TravelRequest.model_validate(REQUEST)
            )
            values = (await runtime.snapshot(workflow_id))["values"]
            decision = {
                "itinerary_version": 1,
                "content_hash": values["content_hash"],
                "decision": "modify",
                "feedback": "hyd_003, hyd_001",
            }
            async with async_session_factory() as session:
                await record_decision(
                    session, workflow_id, DecisionRequest.model_validate(decision)
                )
        finally:
            await runtime.stop()

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            assert await recovered.recover_pending_decisions() == 1
            snap = await recovered.snapshot(workflow_id)
            assert snap["values"]["workflow_status"] == "awaiting_review"
            assert snap["values"]["itinerary_version"] == 2
            assert snap["interrupted"] is True
            assert snap["next"] == ["review"]
            assert [
                visit["place_id"] for visit in snap["values"]["proposal"]["visits"]
            ] == ["hyd_003", "hyd_001"]
            async with async_session_factory() as session:
                row = await session.get(HumanDecision, (workflow_id, 1))
                assert row.resume_status == "resumed"

            await _submit(
                recovered,
                workflow_id,
                {
                    "itinerary_version": 2,
                    "content_hash": snap["values"]["content_hash"],
                    "decision": "approve",
                },
            )
            final = await recovered.snapshot(workflow_id)
            assert final["values"]["workflow_status"] == "completed"
            assert final["values"]["itinerary_version"] == 2
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_recovery_isolates_checkpointless_decision():
    async def case():
        runtime = WorkflowRuntime()
        await runtime.start()
        workflows: list[tuple[object, dict]] = []
        try:
            for _ in range(2):
                workflow_id = await runtime.start_workflow(
                    TravelRequest.model_validate(REQUEST)
                )
                values = (await runtime.snapshot(workflow_id))["values"]
                decision = {
                    "itinerary_version": 1,
                    "content_hash": values["content_hash"],
                    "decision": "approve",
                }
                async with async_session_factory() as session:
                    await record_decision(
                        session,
                        workflow_id,
                        DecisionRequest.model_validate(decision),
                    )
                workflows.append((workflow_id, decision))
        finally:
            await runtime.stop()

        broken_id, _ = workflows[0]
        healthy_id, _ = workflows[1]

        # Remove every checkpoint belonging to the first workflow.
        async with async_session_factory() as session, session.begin():
            for table in ("checkpoint_writes", "checkpoint_blobs", "checkpoints"):
                await session.execute(
                    text(f"DELETE FROM {table} WHERE thread_id = :thread_id"),
                    {"thread_id": str(broken_id)},
                )

        recovered = WorkflowRuntime()
        await recovered.start()
        try:
            assert await recovered.recover_pending_decisions() == 1
            healthy = await recovered.snapshot(healthy_id)
            assert healthy["values"]["workflow_status"] == "completed"
            async with async_session_factory() as session:
                broken_row = await session.get(HumanDecision, (broken_id, 1))
                healthy_row = await session.get(HumanDecision, (healthy_id, 1))
                assert broken_row.resume_status == "error"
                assert broken_row.resume_error_code == "checkpoint_missing"
                assert broken_row.resume_attempts == 1
                assert healthy_row.resume_status == "resumed"
                broken_run = await session.get(WorkflowRun, broken_id)
                broken_trip = await session.get(Trip, broken_run.trip_id)
                registry = await session.get(WorkflowRegistry, broken_id)
                assert broken_run.status == "recovery_error"
                assert broken_trip.status == "recovery_error"
                assert broken_run.final_itinerary is None
                assert registry.recovery_status == "error"
                assert registry.recovery_metadata["last_error_code"] == "checkpoint_missing"
        finally:
            await recovered.stop()

    asyncio.run(case())


def test_recovery_retries_when_review_did_not_apply_decision():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(
            TravelRequest.model_validate(REQUEST)
        )
        values = (await runtime.snapshot(workflow_id))["values"]
        decision = {
            "itinerary_version": 1,
            "content_hash": values["content_hash"],
            "decision": "approve",
        }
        async with async_session_factory() as session:
            await record_decision(
                session, workflow_id, DecisionRequest.model_validate(decision)
            )

        # Simulate a crash inside the review node after the interrupt was
        # consumed but before the resume value was durably applied.
        await runtime.graph.aupdate_state(
            runtime.config(workflow_id),
            {"workflow_status": "awaiting_review"},
            as_node="validate_itinerary",
        )
        snap = await runtime.snapshot(workflow_id)
        assert snap["next"] == ["review"]
        assert snap["interrupted"] is False

        with pytest.raises(RuntimeError, match="did not apply"):
            await runtime.resume(workflow_id, decision)

        async with async_session_factory() as session:
            row = await session.get(HumanDecision, (workflow_id, 1))
            assert row.resume_status == "pending"

        # The retry now sees a real interrupt and applies the decision.
        assert await runtime.recover_pending_decisions() == 1
        final = await runtime.snapshot(workflow_id)
        assert final["values"]["workflow_status"] == "completed"
        assert final["values"]["approval_status"] == "approved"
        async with async_session_factory() as session:
            row = await session.get(HumanDecision, (workflow_id, 1))
            assert row.resume_status == "resumed"

    run_with_runtime(case)


def test_concurrent_agent_execution_creation_is_race_safe():
    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(
            TravelRequest.model_validate(REQUEST)
        )
        async with async_session_factory() as session, session.begin():
            await session.execute(
                delete(AgentExecution).where(
                    AgentExecution.workflow_id == workflow_id
                )
            )

        research_input = AttractionResearchInput(
            workflow_id=workflow_id, destination="Hyderabad", interests=[]
        )
        calls = 0
        first_call_started = asyncio.Event()
        release_discovery = asyncio.Event()

        async def blocked_discovery(destination: str, interests: list[str]):
            nonlocal calls
            calls += 1
            first_call_started.set()
            await release_discovery.wait()
            return await _fake_discovery()(destination, interests)

        first = asyncio.create_task(
            run_bounded_attraction_research(
                research_input, discover=blocked_discovery
            )
        )
        await first_call_started.wait()
        second = asyncio.create_task(
            run_bounded_attraction_research(
                research_input, discover=blocked_discovery
            )
        )
        await asyncio.sleep(0.05)
        calls_before_release = calls
        release_discovery.set()
        results = await asyncio.gather(first, second, return_exceptions=True)
        assert all(isinstance(result, dict) for result in results), results
        assert calls_before_release == 1
        assert calls == 1

        async with async_session_factory() as session:
            rows = (
                await session.scalars(
                    select(AgentExecution).where(
                        AgentExecution.workflow_id == workflow_id
                    )
                )
            ).all()
            assert len(rows) == 1
            assert rows[0].status == "completed"

    run_with_runtime(case)


def test_hotel_origin_cost_inputs_and_hitl_modify_rehydrates_attractions():
    from app.schemas.travel import HotelOrigin, TripCostInputs

    rich_request = TravelRequest.model_validate(
        {
            **REQUEST,
            "hotel": {
                "name": "Banjara Hills Stay",
                "latitude": 17.4126,
                "longitude": 78.4480,
                "check_in_date": "2027-01-10",
                "check_out_date": "2027-01-12",
                "provenance": "user_provided",
                "estimated_nightly_cost_paise": 300000,
                "cost_provenance": "quoted",
            },
            "cost_inputs": {
                "transport_paise": 100000,
                "transport_provenance": "confirmed",
                "meals_paise": 200000,
                "meals_provenance": "quoted",
                "other_paise": 50000,
                "other_provenance": "confirmed",
            },
        }
    )

    async def case(runtime: WorkflowRuntime):
        workflow_id = await runtime.start_workflow(rich_request)
        snap = await runtime.snapshot(workflow_id)
        proposal = snap["values"]["proposal"]
        assert isinstance(rich_request.hotel, HotelOrigin)
        assert isinstance(rich_request.cost_inputs, TripCostInputs)
        assert proposal["hotel_origin"]["name"] == "Banjara Hills Stay"
        assert proposal["budget_breakdown"]["known_subtotal_paise"] == 950000
        assert proposal["budget_confidence"] == "conditional"
        assert proposal["solver_optimality"] == "optimal"
        assert proposal["objective_values"]["travel_seconds"] > 0

        await _submit(
            runtime,
            workflow_id,
            {
                "itinerary_version": 1,
                "content_hash": snap["values"]["content_hash"],
                "decision": "modify",
                "feedback": "hyd_003, hyd_001",
            },
        )
        v2_snap = await runtime.snapshot(workflow_id)
        v2_proposal = v2_snap["values"]["proposal"]
        assert v2_proposal["itinerary_version"] == 2
        assert [v["place_id"] for v in v2_proposal["visits"]] == ["hyd_003", "hyd_001"]
        assert v2_proposal["hotel_origin"]["name"] == "Banjara Hills Stay"
        assert v2_proposal["budget_breakdown"]["known_subtotal_paise"] == 950000

    run_with_runtime(case)


def test_autogen_research_accepts_google_places_and_validates_mixed():
    from app.agents.attraction_research import AttractionResearchOutput

    async def google_discover(destination: str, interests: list[str]) -> AttractionSearchResult:
        return AttractionSearchResult.model_validate(
            {
                "destination": destination,
                "is_mock": False,
                "attractions": [
                    {
                        "place_id": "g_hyd_1",
                        "name": "Charminar",
                        "latitude": 17.3616,
                        "longitude": 78.4747,
                        "category": "historical_landmark",
                        "opening_hours_status": "verified",
                        "source": "google_places",
                    }
                ],
            }
        )

    async def case():
        research_input = AttractionResearchInput(
            workflow_id=uuid4(), destination="Hyderabad", interests=[]
        )
        output = await run_attraction_research(research_input, discover=google_discover)
        assert output.is_mock is False
        assert output.attractions[0].source == "google_places"
        assert output.attractions[0].opening_hours_status == "verified"

        # Mixed mock + google_places must keep is_mock=True.
        mixed = AttractionResearchOutput(
            destination="Hyderabad",
            is_mock=True,
            attractions=[
                output.attractions[0],
                MOCK_ATTRACTIONS["hyderabad"][0],
            ],
        )
        assert mixed.is_mock is True

        # google_places-only marked as is_mock=True must be rejected.
        with pytest.raises(ValueError, match="is_mock=False"):
            AttractionResearchOutput(
                destination="Hyderabad",
                is_mock=True,
                attractions=[output.attractions[0]],
            )

    asyncio.run(case())


def test_modification_solves_against_original_windows_and_rolls_back(monkeypatch):
    from app.schemas.optimization import Window
    from app.services import itinerary
    from app.workflows import nodes

    build = nodes.build_optimization_request
    solve = itinerary.optimize_itinerary
    solves = []

    def fixed_windows(*args):
        request = build(*args)
        for index, selection in enumerate(request.selected):
            selection.verified_windows = {
                day.date: [Window(start=600, end=840)] if index == day_index else []
                for day_index, day in enumerate(request.days)
            }
        return request

    def measured_solve(request):
        result = solve(request)
        solves.append(result.solver_optimality)
        return result

    monkeypatch.setattr(nodes, "build_optimization_request", fixed_windows)
    monkeypatch.setattr(itinerary, "optimize_itinerary", measured_solve)

    async def case(runtime):
        workflow = await runtime.start_workflow(TravelRequest.model_validate(REQUEST))
        state = (await runtime.snapshot(workflow))["values"]
        ids = [v["place_id"] for v in state["proposal"]["visits"]]
        decision = {"itinerary_version": 1, "content_hash": state["content_hash"], "decision": "modify"}
        with pytest.raises(DecisionError, match="cannot be scheduled"):
            await _submit(runtime, workflow, {**decision, "feedback": ",".join(reversed(ids))})
        async with async_session_factory() as session:
            run = await session.get(WorkflowRun, workflow)
            assert run.status == "awaiting_review" and run.content_hash == decision["content_hash"]
            assert await session.get(HumanDecision, (workflow, 1)) is None
            assert await session.get(ItineraryVersion, (workflow, 2)) is None
        await _submit(runtime, workflow, {**decision, "feedback": ",".join(ids[1:])})
        assert solves == ["infeasible", "optimal"]
        async with async_session_factory() as session:
            first = await session.get(ItineraryVersion, (workflow, 1))
            revised = await session.get(ItineraryVersion, (workflow, 2))
            assert first.content_hash == decision["content_hash"]
            assert first.proposal == state["proposal"]
            assert revised.content_hash == content_hash(revised.proposal) != first.content_hash
            assert [v["place_id"] for v in revised.proposal["visits"]] == ids[1:]

    run_with_runtime(case)
