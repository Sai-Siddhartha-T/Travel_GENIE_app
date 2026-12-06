"""Durable LangGraph runtime backed by PostgreSQL checkpointing.

Checkpoint persistence uses ``langgraph-checkpoint-postgres`` with an
``AsyncConnectionPool``. In-memory checkpointing is never used here; startup
fails if the PostgreSQL checkpointer cannot be initialized.
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import select

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.config import settings
from app.db.engine import async_session_factory
from app.db.locks import postgres_advisory_lock
from app.db.models.human_decision import HumanDecision
from app.db.models.trip import Trip
from app.db.models.user import User
from app.db.models.workflow_registry import WorkflowRegistry
from app.db.models.workflow_run import WorkflowRun
from app.schemas.travel import TravelRequest
from app.services.itinerary import validate_trip_request
from app.workflows.graph import build_graph

logger = logging.getLogger("travel_genie.workflow")

MAX_RESUME_ATTEMPTS = 5
TERMINAL_WORKFLOW_STATUSES = {"completed", "rejected", "failed", "no_attractions"}


def checkpoint_conninfo() -> str:
    """Return a psycopg-compatible connection string for the checkpointer."""
    return settings.checkpoint_database_url


class CheckpointStateMissing(RuntimeError):
    """Raised when durable application state has no corresponding checkpoint."""


class WorkflowRuntime:
    """Owns the compiled graph and its durable checkpoint connection pool."""

    def __init__(self, conninfo: str | None = None) -> None:
        self._conninfo = conninfo or checkpoint_conninfo()
        self._pool: AsyncConnectionPool | None = None
        self._saver: AsyncPostgresSaver | None = None
        self.graph = None

    async def start(self) -> None:
        self._pool = AsyncConnectionPool(
            conninfo=self._conninfo,
            open=False,
            kwargs={
                "autocommit": True,
                "prepare_threshold": 0,
                "row_factory": dict_row,
            },
        )
        try:
            await self._pool.open()
            self._saver = AsyncPostgresSaver(self._pool)
            await self._saver.setup()
            self.graph = build_graph(self._saver)
        except Exception:
            await self.stop()
            raise

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None
        self._saver = None
        self.graph = None

    async def check(self) -> None:
        """Verify the checkpoint pool and checkpoint tables are usable."""
        if self._pool is None:
            raise RuntimeError("Checkpoint connection pool is not initialized")
        async with self._pool.connection() as connection:
            await connection.execute("SELECT 1")
            # A reachable database is not enough: the checkpoint schema must
            # exist for recovery and HITL resume to work.
            for table in ("checkpoints", "checkpoint_writes", "checkpoint_blobs"):
                await connection.execute(f"SELECT 1 FROM {table} LIMIT 1")

    @staticmethod
    def config(workflow_id: UUID) -> dict:
        return {"configurable": {"thread_id": str(workflow_id)}}

    async def start_workflow(
        self,
        request: TravelRequest,
        workflow_id: UUID | None = None,
        access_token_hash: str | None = None,
    ) -> UUID:
        """Start a new workflow and return its ID."""
        workflow_id = workflow_id or uuid4()
        initial = {
            "workflow_id": str(workflow_id),
            "access_token_hash": access_token_hash,
            "request": request.model_dump(mode="json"),
            "workflow_status": "received",
            "approval_status": "pending",
            "itinerary_version": 0,
            "feedback": [],
        }
        await self._register_workflow(workflow_id, initial, request)
        async with async_session_factory() as session:
            registry = await session.get(WorkflowRegistry, workflow_id)
            if registry is not None:
                initial = dict(registry.initial_state)
        async with postgres_advisory_lock(f"workflow:{workflow_id}"):
            await self._mark_execution_started(workflow_id)
            try:
                async for _ in self.graph.astream(
                    initial, self.config(workflow_id), stream_mode="values"
                ):
                    pass
                snapshot = await self.snapshot(workflow_id)
                await self._sync_registry_from_checkpoint(
                    workflow_id, snapshot["values"]
                )
            except Exception as exc:
                await self._mark_recovery_error(
                    workflow_id, "workflow_start_failed", exc
                )
                raise
        return workflow_id

    async def _register_workflow(
        self,
        workflow_id: UUID,
        initial_state: dict,
        request: TravelRequest,
    ) -> None:
        """Commit a recoverable workflow identity before LangGraph starts."""
        try:
            validate_trip_request(request)
            valid_request = True
        except ValueError:
            valid_request = False

        async with async_session_factory() as session, session.begin():
            existing = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if existing is not None:
                raise RuntimeError(f"Workflow {workflow_id} is already registered")
            registry = WorkflowRegistry(
                workflow_id=workflow_id,
                checkpoint_thread_id=str(workflow_id),
                lifecycle_status="registered",
                recovery_status="pending",
                initial_state=initial_state,
                recovery_metadata={"recovery_attempts": 0},
            )
            session.add(registry)
            if valid_request:
                email = f"guest-{workflow_id}@travel-genie.local"
                user = await session.scalar(select(User).where(User.email == email))
                if user is None:
                    user = User(email=email)
                    session.add(user)
                    await session.flush()
                trip = Trip(
                    user_id=user.id,
                    workflow_id=workflow_id,
                    status="workflow_registered",
                    origin=request.origin,
                    destination=request.destination,
                    departure_date=request.departure_date,
                    return_date=request.return_date,
                    travellers=request.travellers,
                    interests=request.interests,
                    budget=Decimal(str(request.budget)),
                    currency=request.currency,
                    access_token_hash=initial_state.get("access_token_hash"),
                )
                session.add(trip)
                await session.flush()
                session.add(
                    WorkflowRun(
                        workflow_id=workflow_id,
                        trip_id=trip.id,
                        status="registered",
                        approval_status="pending",
                        itinerary_version=0,
                    )
                )
                initial_state = {**initial_state, "trip_id": str(trip.id)}
                registry.trip_id = trip.id
                registry.initial_state = initial_state

    async def _mark_execution_started(self, workflow_id: UUID) -> None:
        async with async_session_factory() as session, session.begin():
            registry = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if registry is None:
                raise RuntimeError(f"Workflow {workflow_id} has no registry entry")
            if registry.execution_started_at is None:
                registry.execution_started_at = datetime.now(timezone.utc)
            registry.lifecycle_status = "running"
            registry.recovery_status = "pending"
            registry.updated_at = datetime.now(timezone.utc)

    async def _sync_registry_from_checkpoint(
        self,
        workflow_id: UUID,
        values: dict,
        *,
        reconciled: bool = False,
    ) -> None:
        status = str(values.get("workflow_status") or "running")
        async with async_session_factory() as session, session.begin():
            registry = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if registry is None:
                raise RuntimeError(f"Workflow {workflow_id} has no registry entry")
            run = await session.get(WorkflowRun, workflow_id, with_for_update=True)
            if run is not None:
                self._apply_checkpoint_state(run, values)
                trip = await session.get(Trip, run.trip_id, with_for_update=True)
                if trip is not None:
                    trip.status = self._trip_status(run.status)
                    trip.updated_at = datetime.now(timezone.utc)
            registry.lifecycle_status = status
            registry.recovery_status = "healthy"
            registry.recovery_metadata = {
                **(registry.recovery_metadata or {}),
                "last_error_code": None,
            }
            if reconciled:
                registry.last_reconciled_at = datetime.now(timezone.utc)
            registry.updated_at = datetime.now(timezone.utc)

    async def _mark_recovery_error(
        self,
        workflow_id: UUID,
        error_code: str,
        error: Exception,
        *,
        recovery_status: str = "error",
    ) -> None:
        now = datetime.now(timezone.utc)
        async with async_session_factory() as session, session.begin():
            registry = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if registry is not None:
                registry.lifecycle_status = "recovery_error"
                registry.recovery_status = recovery_status
                registry.recovery_metadata = {
                    **(registry.recovery_metadata or {}),
                    "last_error_code": error_code,
                    "last_error_type": type(error).__name__,
                    "last_attempt_at": now.isoformat(),
                    "recovery_attempts": int(
                        (registry.recovery_metadata or {}).get(
                            "recovery_attempts", 0
                        )
                    )
                    + 1,
                }
                registry.last_reconciled_at = now
                registry.updated_at = now
            run = await session.get(WorkflowRun, workflow_id, with_for_update=True)
            if run is not None:
                run.status = "recovery_error"
                run.updated_at = now
                trip = await session.get(Trip, run.trip_id, with_for_update=True)
                if trip is not None:
                    trip.status = "recovery_error"
                    trip.updated_at = now
        logger.error(
            "workflow_reconciliation_error",
            extra={
                "workflow_id": str(workflow_id),
                "error_code": error_code,
                "error_type": type(error).__name__,
                "recovery_status": recovery_status,
            },
        )

    async def snapshot(self, workflow_id: UUID) -> dict:
        state = await self.graph.aget_state(self.config(workflow_id))
        return {
            "values": dict(state.values),
            "next": list(state.next),
            "interrupted": bool(state.interrupts),
        }

    async def resume(self, workflow_id: UUID, decision_payload: dict) -> dict:
        """Resume a paused workflow after a committed decision.

        A missing checkpoint is an error: marking the decision resumed without
        applying it would silently lose the graph-side transition. When the
        graph is mid-superstep (non-empty ``next`` but no pending interrupt),
        the stream is continued without a resume value; the decision is only
        marked resumed once the checkpoint proves it was applied.
        """
        async with postgres_advisory_lock(f"workflow:{workflow_id}"):
            attempts = await self._record_resume_attempt(workflow_id, decision_payload)
            try:
                return await self._resume_locked(workflow_id, decision_payload)
            except Exception as exc:
                await self._record_resume_failure(
                    workflow_id, decision_payload, exc, attempts
                )
                raise

    async def _resume_locked(self, workflow_id: UUID, decision_payload: dict) -> dict:
        config = self.config(workflow_id)
        state = await self.graph.aget_state(config)
        if not state.values:
            raise CheckpointStateMissing(
                f"Workflow {workflow_id} has no checkpoint state; refusing to "
                "mark its decision as resumed"
            )
        if not state.next:
            if not self._decision_applied(state.values, decision_payload):
                raise RuntimeError(
                    f"Workflow {workflow_id} has no pending graph work, but its "
                    "checkpoint does not reflect the committed decision"
                )
            snapshot = await self.snapshot(workflow_id)
            await self._mark_decision_resumed(
                workflow_id, decision_payload, snapshot["values"]
            )
            return snapshot

        if state.interrupts:
            stream = self.graph.astream(
                Command(resume=decision_payload), config, stream_mode="values"
            )
        else:
            # The review node checkpoint was written but the graph has already
            # consumed the interrupt (for example, a crash before the outbox
            # row was marked resumed). Continue from the next node without
            # injecting a resume value.
            stream = self.graph.astream(None, config, stream_mode="values")

        async for _ in stream:
            pass

        snapshot = await self.snapshot(workflow_id)
        if not self._decision_applied(snapshot["values"], decision_payload):
            # The graph paused again without consuming this decision (for
            # example, a crash inside the review node before the resume value
            # was durably stored). Keep the outbox row pending so startup
            # recovery can retry with a real interrupt.
            raise RuntimeError(
                f"Workflow {workflow_id} did not apply decision for itinerary "
                f"version {decision_payload.get('itinerary_version')}; "
                "leaving it pending for recovery"
            )
        await self._mark_decision_resumed(
            workflow_id, decision_payload, snapshot["values"]
        )
        return snapshot

    @staticmethod
    def _decision_applied(values: dict, decision_payload: dict) -> bool:
        """Return whether a checkpoint reflects the supplied decision."""
        version = decision_payload.get("itinerary_version")
        if version is None:
            return True
        if int(values.get("itinerary_version") or 0) > int(version):
            # A modification advanced the itinerary to a later version.
            return True
        last = values.get("last_decision") or {}
        return (
            last.get("itinerary_version") == version
            and last.get("content_hash") == decision_payload.get("content_hash")
            and last.get("decision") == decision_payload.get("decision")
            and last.get("feedback", "") == decision_payload.get("feedback", "")
        )

    async def recover_pending_decisions(
        self,
        workflow_id: UUID | None = None,
        *,
        retry_errors: bool = False,
    ) -> int:
        """Resume workflows whose decision committed before a process restart.

        Each outbox row is isolated: a single corrupt or checkpoint-less row
        must not block startup or the recovery of other decisions.
        """
        if retry_errors:
            await self._requeue_recoverable_decisions(workflow_id)
        async with async_session_factory() as session:
            statement = (
                select(HumanDecision)
                .where(HumanDecision.resume_status == "pending")
                .order_by(HumanDecision.decided_at)
            )
            if workflow_id is not None:
                statement = statement.where(HumanDecision.workflow_id == workflow_id)
            rows = (await session.scalars(statement)).all()
            pending = [
                (
                    row.workflow_id,
                    {
                        k: v
                        for k, v in (row.decision or {}).items()
                        if k not in ("request_hash", "result_snapshot")
                    },
                )
                for row in rows
            ]

        resumed = 0
        for workflow_id, payload in pending:
            try:
                await self.resume(workflow_id, payload)
                resumed += 1
            except Exception:  # noqa: BLE001 - isolate one outbox row
                logger.exception(
                    "pending_decision_resume_failed",
                    extra={
                        "workflow_id": str(workflow_id),
                        "itinerary_version": payload.get("itinerary_version"),
                    },
                )
        if resumed != len(pending):
            logger.warning(
                "pending_decisions_remain",
                extra={"pending": len(pending), "resumed": resumed},
            )
        return resumed

    async def _requeue_recoverable_decisions(
        self, workflow_id: UUID | None
    ) -> None:
        async with async_session_factory() as session:
            statement = select(HumanDecision).where(
                HumanDecision.resume_status == "error"
            )
            if workflow_id is not None:
                statement = statement.where(HumanDecision.workflow_id == workflow_id)
            errored = (await session.scalars(statement)).all()
            candidates = [
                (
                    row.workflow_id,
                    {
                        k: v
                        for k, v in (row.decision or {}).items()
                        if k not in ("request_hash", "result_snapshot")
                    },
                    row.itinerary_version,
                )
                for row in errored
            ]

        for candidate_id, payload, version in candidates:
            try:
                snapshot = await self.snapshot(candidate_id)
            except Exception:
                continue
            if not snapshot["values"]:
                continue
            async with async_session_factory() as session, session.begin():
                decision = await session.get(
                    HumanDecision,
                    (candidate_id, version),
                    with_for_update=True,
                )
                if decision is None or decision.resume_status != "error":
                    continue
                decision.resume_status = "pending"
                decision.resume_error_code = None
                registry = await session.get(
                    WorkflowRegistry, candidate_id, with_for_update=True
                )
                if registry is not None:
                    registry.recovery_status = "pending"
                    registry.recovery_metadata = {
                        **(registry.recovery_metadata or {}),
                        "last_error_code": None,
                    }
                    registry.updated_at = datetime.now(timezone.utc)

    async def recover_incomplete_workflows(
        self,
        workflow_id: UUID | None = None,
        *,
        retry_errors: bool = False,
    ) -> int:
        """Recover work from the pre-execution registry, not only WorkflowRun."""
        async with async_session_factory() as session:
            pending_decisions = set(
                (
                    await session.scalars(
                        select(HumanDecision.workflow_id).where(
                            HumanDecision.resume_status.in_(("pending", "error"))
                        )
                    )
                ).all()
            )
            statement = (
                select(WorkflowRegistry)
                .where(
                    WorkflowRegistry.lifecycle_status.not_in(
                        tuple(TERMINAL_WORKFLOW_STATUSES)
                    )
                )
                .order_by(WorkflowRegistry.created_at)
            )
            if workflow_id is not None:
                statement = statement.where(
                    WorkflowRegistry.workflow_id == workflow_id
                )
            if not retry_errors:
                statement = statement.where(
                    WorkflowRegistry.recovery_status != "error"
                )
            registries = (await session.scalars(statement)).all()

        recovered = 0
        for registry_row in registries:
            current_id = registry_row.workflow_id
            if current_id in pending_decisions:
                continue
            try:
                async with postgres_advisory_lock(f"workflow:{current_id}"):
                    async with async_session_factory() as session, session.begin():
                        registry = await session.get(
                            WorkflowRegistry, current_id, with_for_update=True
                        )
                        if registry is None:
                            continue
                        if (
                            registry.recovery_status == "error"
                            and not retry_errors
                        ):
                            continue
                        initial_state = dict(registry.initial_state)
                        started_at = registry.execution_started_at
                        lifecycle_status = registry.lifecycle_status
                        registry.recovery_status = "pending"
                        registry.updated_at = datetime.now(timezone.utc)

                    snapshot = await self.snapshot(current_id)
                    if not snapshot["values"]:
                        if lifecycle_status != "registered" or started_at is not None:
                            raise CheckpointStateMissing(
                                f"Workflow {current_id} was started but has no checkpoint"
                            )
                        await self._mark_execution_started(current_id)
                        async for _ in self.graph.astream(
                            initial_state,
                            self.config(current_id),
                            stream_mode="values",
                        ):
                            pass
                        snapshot = await self.snapshot(current_id)
                    elif snapshot["interrupted"]:
                        await self._sync_registry_from_checkpoint(
                            current_id, snapshot["values"], reconciled=True
                        )
                        continue
                    elif snapshot["next"]:
                        async for _ in self.graph.astream(
                            None, self.config(current_id), stream_mode="values"
                        ):
                            pass
                        snapshot = await self.snapshot(current_id)
                    if snapshot["next"] and not snapshot["interrupted"]:
                        raise RuntimeError(
                            f"Workflow {current_id} remained incomplete after recovery"
                        )
                    await self._sync_registry_from_checkpoint(
                        current_id, snapshot["values"], reconciled=True
                    )
                    recovered += 1
            except Exception as exc:  # noqa: BLE001 - isolate one workflow
                error_code = (
                    "checkpoint_missing"
                    if isinstance(exc, CheckpointStateMissing)
                    else "workflow_recovery_failed"
                )
                await self._mark_recovery_error(current_id, error_code, exc)
                logger.exception(
                    "incomplete_workflow_recovery_failed",
                    extra={"workflow_id": str(current_id)},
                )
        return recovered

    async def _record_resume_attempt(
        self, workflow_id: UUID, decision_payload: dict
    ) -> int:
        version = decision_payload.get("itinerary_version")
        if version is None:
            return 0
        async with async_session_factory() as session, session.begin():
            decision = await session.get(
                HumanDecision, (workflow_id, version), with_for_update=True
            )
            if decision is None or decision.resume_status == "resumed":
                return 0
            decision.resume_attempts += 1
            decision.last_resume_attempt_at = datetime.now(timezone.utc)
            registry = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if registry is not None:
                registry.recovery_status = "pending"
                registry.updated_at = datetime.now(timezone.utc)
            return decision.resume_attempts

    async def _record_resume_failure(
        self,
        workflow_id: UUID,
        decision_payload: dict,
        error: Exception,
        attempts: int,
    ) -> None:
        version = decision_payload.get("itinerary_version")
        error_code = (
            "checkpoint_missing"
            if isinstance(error, CheckpointStateMissing)
            else "decision_resume_failed"
        )
        terminal = (
            isinstance(error, CheckpointStateMissing)
            or attempts >= MAX_RESUME_ATTEMPTS
        )
        now = datetime.now(timezone.utc)
        async with async_session_factory() as session, session.begin():
            if version is not None:
                decision = await session.get(
                    HumanDecision, (workflow_id, version), with_for_update=True
                )
                if decision is not None and decision.resume_status != "resumed":
                    decision.resume_status = "error" if terminal else "pending"
                    decision.resume_error_code = error_code
            registry = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if registry is not None:
                registry.recovery_status = "error" if terminal else "pending"
                registry.recovery_metadata = {
                    **(registry.recovery_metadata or {}),
                    "last_error_code": error_code,
                    "last_error_type": type(error).__name__,
                    "last_attempt_at": now.isoformat(),
                }
                registry.last_reconciled_at = now
                registry.updated_at = now
            if terminal:
                run = await session.get(
                    WorkflowRun, workflow_id, with_for_update=True
                )
                if run is not None:
                    run.status = "recovery_error"
                    run.final_itinerary = None
                    run.updated_at = now
                    trip = await session.get(
                        Trip, run.trip_id, with_for_update=True
                    )
                    if trip is not None:
                        trip.status = "recovery_error"
                        trip.updated_at = now
                if registry is not None:
                    registry.lifecycle_status = "recovery_error"
            else:
                run = await session.get(
                    WorkflowRun, workflow_id, with_for_update=True
                )
                if run is not None:
                    run.status = "decision_pending_resume"
                    run.final_itinerary = None
                    run.updated_at = now
                    trip = await session.get(
                        Trip, run.trip_id, with_for_update=True
                    )
                    if trip is not None:
                        trip.status = "decision_pending_resume"
                        trip.updated_at = now
                if registry is not None:
                    registry.lifecycle_status = "decision_pending_resume"

        logger.error(
            "decision_resume_reconciliation_failed",
            extra={
                "workflow_id": str(workflow_id),
                "itinerary_version": version,
                "error_code": error_code,
                "error_type": type(error).__name__,
                "resume_status": "error" if terminal else "pending",
            },
        )

    async def _mark_decision_resumed(
        self,
        workflow_id: UUID,
        decision_payload: dict,
        checkpoint_values: dict,
    ) -> None:
        version = decision_payload.get("itinerary_version")
        async with async_session_factory() as session, session.begin():
            if version is not None:
                decision = await session.get(
                    HumanDecision, (workflow_id, version), with_for_update=True
                )
            else:
                decision = None
            if decision is not None:
                decision.resume_status = "resumed"
                decision.resumed_at = datetime.now(timezone.utc)
                decision.resume_error_code = None
            run = await session.get(WorkflowRun, workflow_id, with_for_update=True)
            if run is not None:
                self._apply_checkpoint_state(run, checkpoint_values)
                trip = await session.get(Trip, run.trip_id, with_for_update=True)
                if trip is not None:
                    trip.status = self._trip_status(run.status)
                    trip.updated_at = datetime.now(timezone.utc)
            registry = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if registry is not None:
                registry.lifecycle_status = str(
                    checkpoint_values.get("workflow_status") or "running"
                )
                registry.recovery_status = "healthy"
                registry.recovery_metadata = {
                    **(registry.recovery_metadata or {}),
                    "last_error_code": None,
                }
                registry.last_reconciled_at = datetime.now(timezone.utc)
                registry.updated_at = datetime.now(timezone.utc)

    @staticmethod
    def _trip_status(workflow_status: str) -> str:
        return {
            "decision_pending_resume": "decision_pending_resume",
            "awaiting_review": "proposal_pending",
            "completed": "approved",
            "rejected": "rejected",
            "failed": "failed",
            "no_attractions": "no_attractions",
            "recovery_error": "recovery_error",
        }.get(workflow_status, workflow_status)

    @staticmethod
    def _apply_checkpoint_state(run: WorkflowRun, values: dict) -> None:
        run.status = str(values.get("workflow_status") or run.status)
        run.approval_status = str(values.get("approval_status") or run.approval_status)
        run.itinerary_version = int(
            values.get("itinerary_version") or run.itinerary_version
        )
        run.content_hash = values.get("content_hash")
        run.proposal = values.get("proposal")
        run.final_itinerary = values.get("final_itinerary")
        run.human_feedback = values.get("feedback") or []
        run.updated_at = datetime.now(timezone.utc)

    async def reconcile_workflows(
        self,
        workflow_id: UUID | None = None,
        *,
        retry_errors: bool = False,
        dry_run: bool = False,
    ) -> dict:
        """Reconcile HITL outbox rows and registry-backed incomplete workflows."""
        if dry_run:
            resumed_decisions = 0
            recovered_workflows = 0
        else:
            from app.services.pending_modifications import (
                recover_confirmed_pending_modifications,
            )

            async with async_session_factory() as session, session.begin():
                await recover_confirmed_pending_modifications(session)
            resumed_decisions = await self.recover_pending_decisions(
                workflow_id, retry_errors=retry_errors
            )
            recovered_workflows = await self.recover_incomplete_workflows(
                workflow_id, retry_errors=retry_errors
            )
        now = datetime.now(timezone.utc)
        async with async_session_factory() as session:
            pending = select(HumanDecision).where(
                HumanDecision.resume_status == "pending"
            )
            errored = select(HumanDecision).where(
                HumanDecision.resume_status == "error"
            )
            registry_errors = select(WorkflowRegistry).where(
                WorkflowRegistry.recovery_status == "error"
            )
            if workflow_id is not None:
                pending = pending.where(HumanDecision.workflow_id == workflow_id)
                errored = errored.where(HumanDecision.workflow_id == workflow_id)
                registry_errors = registry_errors.where(
                    WorkflowRegistry.workflow_id == workflow_id
                )
            pending_rows = (await session.scalars(pending)).all()
            error_decisions = (await session.scalars(errored)).all()
            error_workflows = (await session.scalars(registry_errors)).all()
        return {
            "dry_run": dry_run,
            "decisions_resumed": resumed_decisions,
            "workflows_recovered": recovered_workflows,
            "pending_resume_count": len(pending_rows),
            "pending_decisions": [
                {
                    "workflow_id": str(row.workflow_id),
                    "itinerary_version": row.itinerary_version,
                    "attempts": row.resume_attempts,
                    "decided_at": row.decided_at.isoformat(),
                    "age_seconds": max(
                        0, int((now - row.decided_at).total_seconds())
                    ),
                }
                for row in pending_rows
            ],
            "error_decisions": [
                {
                    "workflow_id": str(row.workflow_id),
                    "itinerary_version": row.itinerary_version,
                    "error_code": row.resume_error_code,
                    "attempts": row.resume_attempts,
                    "decided_at": row.decided_at.isoformat(),
                }
                for row in error_decisions
            ],
            "error_workflows": [
                {
                    "workflow_id": str(row.workflow_id),
                    "lifecycle_status": row.lifecycle_status,
                    "recovery_metadata": row.recovery_metadata,
                }
                for row in error_workflows
            ],
        }
