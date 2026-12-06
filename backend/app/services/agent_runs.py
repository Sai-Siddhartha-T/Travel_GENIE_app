"""Idempotent persistence for bounded AutoGen subsystem executions."""

import asyncio
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.agents.attraction_research import (
    AgentSubsystemError,
    AgentSubsystemTransientError,
    AttractionResearchInput,
    Discovery,
    run_attraction_research,
)
from app.core.config import settings
from app.db.engine import async_session_factory
from app.db.locks import postgres_advisory_lock
from app.db.models.agent_execution import AgentExecution

NODE_NAME = "attraction_research"


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def run_bounded_attraction_research(
    research_input: AttractionResearchInput,
    *,
    session_factory=async_session_factory,
    discover: Discovery | None = None,
    max_attempts: int | None = None,
) -> dict:
    workflow_id: UUID = research_input.workflow_id
    async with postgres_advisory_lock(f"workflow:{workflow_id}"):
        return await _run_bounded_attraction_research_locked(
            research_input,
            session_factory=session_factory,
            discover=discover,
            max_attempts=max_attempts,
        )


async def _run_bounded_attraction_research_locked(
    research_input: AttractionResearchInput,
    *,
    session_factory,
    discover: Discovery | None,
    max_attempts: int | None,
) -> dict:
    """Execute the bounded AutoGen task at most once per workflow node.

    The execution row is keyed deterministically by workflow + node. A completed
    row is reused, and a PostgreSQL advisory lock prevents concurrent replays
    from executing the same node. In-flight rows are resumed within the
    persisted attempt limit.
    """
    workflow_id: UUID = research_input.workflow_id
    execution_key = f"{workflow_id}:{NODE_NAME}"
    input_payload = research_input.model_dump(mode="json")

    attempt_limit = (
        settings.autogen_max_attempts if max_attempts is None else max_attempts
    )
    attempt_limit = max(1, attempt_limit)
    exhausted = False
    prior_attempts = 0
    async with session_factory() as session, session.begin():
        # Concurrent replays may race to create the execution row. PostgreSQL
        # resolves that race without surfacing an IntegrityError to the caller.
        await session.execute(
            insert(AgentExecution)
            .values(
                id=uuid4(),
                execution_key=execution_key,
                workflow_id=workflow_id,
                node=NODE_NAME,
                status="queued",
                input=input_payload,
                model="autogen_agentchat:deterministic",
                attempts=0,
                request_count=0,
                created_at=_now(),
                updated_at=_now(),
            )
            .on_conflict_do_nothing(index_elements=["execution_key"])
        )
        execution = await session.scalar(
            select(AgentExecution)
            .where(AgentExecution.execution_key == execution_key)
            .with_for_update()
        )
        if execution is None:
            raise RuntimeError("Failed to create or load the agent execution row")
        if execution.status == "completed" and execution.output:
            return execution.output
        if execution.status == "failed":
            raise AgentSubsystemError(
                f"AutoGen execution already failed ({execution.error_code or 'unknown'}); "
                "automatic retry is disabled"
            )
        prior_attempts = execution.attempts
        if prior_attempts >= attempt_limit:
            execution.status = "failed"
            execution.error_code = "agent_retry_exhausted"
            execution.updated_at = _now()
            exhausted = True
        else:
            execution.status = "running"
            execution.input = input_payload
            execution.error_code = None
            execution.updated_at = _now()
            execution_id = execution.id

    if exhausted:
        raise AgentSubsystemTransientError(
            "AutoGen execution exhausted its persisted attempt limit"
        )

    attempts = attempt_limit - prior_attempts
    last_error: AgentSubsystemError | None = None
    output = None
    for attempt in range(attempts):
        async with session_factory() as session, session.begin():
            execution = await session.get(AgentExecution, execution_id)
            if execution is not None:
                execution.attempts += 1
                execution.request_count += 1
                execution.updated_at = _now()
        try:
            output = await run_attraction_research(research_input, discover=discover)
            break
        except AgentSubsystemTransientError as exc:
            last_error = exc
            if attempt + 1 < attempts:
                await asyncio.sleep(0.05 * (attempt + 1))
        except AgentSubsystemError as exc:
            last_error = exc
            break

    if output is None:
        assert last_error is not None
        async with session_factory() as session, session.begin():
            execution = await session.get(AgentExecution, execution_id)
            if execution is not None:
                execution.status = "failed"
                execution.error_code = last_error.code
                execution.updated_at = _now()
        raise last_error

    payload = output.model_dump(mode="json")
    async with session_factory() as session, session.begin():
        execution = await session.get(AgentExecution, execution_id)
        if execution is not None:
            execution.status = "completed"
            execution.output = payload
            execution.error_code = None
            execution.updated_at = _now()
    return payload
