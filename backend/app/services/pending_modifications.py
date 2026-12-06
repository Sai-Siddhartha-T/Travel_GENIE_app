"""Durable PendingModification state machine and crash recovery (Milestone 7.5.1)."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.pending_modification import PendingModification
from app.db.models.workflow_run import WorkflowRun
from app.schemas.workflow import DecisionRequest
from app.services.decisions import DecisionError, record_decision

VALID_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"confirmed", "cancelled", "stale", "expired"},
    "confirmed": {"executed", "failed"},
    "cancelled": set(),
    "stale": set(),
    "expired": set(),
    "executed": set(),
    "failed": set(),
}

DEFAULT_PROPOSAL_TTL_SECONDS = 1800


class PendingModificationError(Exception):
    """Structured error raised on invalid state transition or execution failure."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 409,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize_pending_modification(pm: PendingModification) -> dict:
    return {
        "id": str(pm.id),
        "conversation_id": str(pm.conversation_id),
        "workflow_id": str(pm.workflow_id),
        "trip_id": str(pm.trip_id),
        "operations": pm.operations,
        "proposal_summary": pm.proposal_summary,
        "itinerary_version": pm.itinerary_version,
        "content_hash": pm.content_hash,
        "status": pm.status,
        "created_at": pm.created_at.isoformat(),
        "expires_at": pm.expires_at.isoformat(),
        "confirmed_at": pm.confirmed_at.isoformat() if pm.confirmed_at else None,
        "executed_at": pm.executed_at.isoformat() if pm.executed_at else None,
        "result_itinerary_version": pm.result_itinerary_version,
        "result_content_hash": pm.result_content_hash,
        "error_code": pm.error_code,
        "error_message": pm.error_message,
    }


async def create_pending_modification(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    workflow_id: UUID,
    trip_id: UUID,
    operations: list[dict],
    proposal_summary: str,
    itinerary_version: int,
    content_hash: str,
    idempotency_key: str | None = None,
    ttl_seconds: int = DEFAULT_PROPOSAL_TTL_SECONDS,
) -> PendingModification:
    """Create a durable pending modification proposal."""
    if idempotency_key is not None:
        existing = await session.scalar(
            select(PendingModification).where(
                PendingModification.conversation_id == conversation_id,
                PendingModification.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if (
                existing.operations == operations
                and existing.itinerary_version == itinerary_version
                and existing.content_hash == content_hash
            ):
                return existing
            raise PendingModificationError(
                "idempotency_key_conflict",
                "Idempotency key was already used for a different proposal",
                409,
            )

    now = _utcnow()
    pm = PendingModification(
        id=uuid4(),
        conversation_id=conversation_id,
        workflow_id=workflow_id,
        trip_id=trip_id,
        operations=operations,
        proposal_summary=proposal_summary,
        itinerary_version=itinerary_version,
        content_hash=content_hash,
        status="pending",
        created_at=now,
        expires_at=now + timedelta(seconds=ttl_seconds),
        idempotency_key=idempotency_key,
    )
    session.add(pm)
    await session.flush()
    return pm


async def transition_pending_modification(
    session: AsyncSession,
    proposal_id: UUID,
    target_status: str,
    *,
    error_code: str | None = None,
    error_message: str | None = None,
    result_itinerary_version: int | None = None,
    result_content_hash: str | None = None,
) -> PendingModification:
    """Enforce explicit state machine transitions with row-level locking."""
    pm = await session.scalar(
        select(PendingModification)
        .where(PendingModification.id == proposal_id)
        .with_for_update()
    )
    if pm is None:
        raise PendingModificationError(
            "proposal_not_found", "Pending modification proposal not found", 404
        )
    allowed = VALID_TRANSITIONS.get(pm.status, set())
    if target_status not in allowed:
        raise PendingModificationError(
            "invalid_proposal_transition",
            f"Cannot transition proposal {pm.id} from '{pm.status}' to '{target_status}'",
            409,
        )
    now = _utcnow()
    pm.status = target_status
    if target_status == "confirmed":
        pm.confirmed_at = now
    elif target_status == "executed":
        pm.executed_at = now
        pm.result_itinerary_version = result_itinerary_version
        pm.result_content_hash = result_content_hash
    elif target_status == "failed":
        pm.error_code = error_code
        pm.error_message = error_message
    await session.flush()
    return pm


async def cancel_pending_modification(
    session: AsyncSession,
    proposal_id: UUID,
    *,
    trip_id: UUID | None = None,
) -> PendingModification:
    pm = await session.scalar(
        select(PendingModification)
        .where(PendingModification.id == proposal_id)
        .with_for_update()
    )
    if pm is None or (trip_id is not None and pm.trip_id != trip_id):
        raise PendingModificationError(
            "proposal_not_found", "Pending modification proposal not found", 404
        )
    if pm.status == "cancelled":
        return pm
    return await transition_pending_modification(session, pm.id, "cancelled")


async def confirm_and_execute_pending_modification(
    session: AsyncSession,
    proposal_id: UUID,
    *,
    trip_id: UUID | None = None,
    expected_version: int | None = None,
    expected_hash: str | None = None,
    raise_on_failure: bool = True,
) -> dict:
    """Confirm and execute a PendingModification atomically with idempotency.

    - If already ``executed``, returns the original result without re-executing.
    - If ``cancelled``, ``stale``, ``expired``, or ``failed``, raises without executing.
    - If ``pending``, validates expiry and current WorkflowRun version/hash,
      transitions ``pending -> confirmed``, executes ``record_decision()`` inside
      a savepoint, and transitions ``confirmed -> executed`` or ``confirmed -> failed``.
    - If already ``confirmed`` (e.g. crash recovery), resumes execution safely
      via the deterministic ``pm-<id>`` idempotency key.
    """
    pm = await session.scalar(
        select(PendingModification)
        .where(PendingModification.id == proposal_id)
        .with_for_update()
    )
    if pm is None or (trip_id is not None and pm.trip_id != trip_id):
        raise PendingModificationError(
            "proposal_not_found", "Pending modification proposal not found", 404
        )

    if pm.status == "executed":
        return {
            **serialize_pending_modification(pm),
            "idempotent_replay": True,
        }

    if pm.status in ("cancelled", "stale", "expired", "failed"):
        raise PendingModificationError(
            f"proposal_{pm.status}",
            f"Modification proposal {pm.id} is '{pm.status}' and cannot be executed.",
            409,
            details=serialize_pending_modification(pm),
        )

    now = _utcnow()
    if pm.status == "pending":
        if expected_version is not None and pm.itinerary_version != expected_version:
            raise PendingModificationError(
                "proposal_binding_mismatch",
                "Confirmation version does not match proposal version.",
                409,
            )
        if expected_hash is not None and pm.content_hash != expected_hash:
            raise PendingModificationError(
                "proposal_binding_mismatch",
                "Confirmation content hash does not match proposal content hash.",
                409,
            )
        if pm.expires_at <= now:
            pm.status = "expired"
            await session.flush()
            raise PendingModificationError(
                "proposal_expired",
                f"Modification proposal {pm.id} expired at {pm.expires_at.isoformat()}.",
                409,
                details=serialize_pending_modification(pm),
            )

        run = await session.get(WorkflowRun, pm.workflow_id, with_for_update=True)
        if (
            run is None
            or run.itinerary_version != pm.itinerary_version
            or run.content_hash != pm.content_hash
        ):
            pm.status = "stale"
            await session.flush()
            raise PendingModificationError(
                "proposal_stale",
                "Itinerary has changed since this modification was proposed. Please request a fresh modification.",
                409,
                details=serialize_pending_modification(pm),
            )

        pm.status = "confirmed"
        pm.confirmed_at = now
        await session.flush()

    # Now pm.status == "confirmed"
    decision_req = DecisionRequest(
        itinerary_version=pm.itinerary_version,
        content_hash=pm.content_hash,
        decision="modify",
        feedback=pm.proposal_summary,
        modifications=pm.operations,
        idempotency_key=f"pm-{pm.id}",
    )
    try:
        async with session.begin_nested():
            snapshot = await record_decision(
                session,
                pm.workflow_id,
                decision_req,
                manage_transaction=False,
            )
        pm.status = "executed"
        pm.executed_at = _utcnow()
        pm.result_itinerary_version = snapshot["itinerary_version"]
        pm.result_content_hash = snapshot["content_hash"]
        await session.flush()
        return {
            **serialize_pending_modification(pm),
            "idempotent_replay": False,
            "snapshot": snapshot,
        }
    except DecisionError as exc:
        pm.status = "failed"
        pm.error_code = exc.code
        pm.error_message = exc.message
        await session.flush()
        if raise_on_failure:
            raise PendingModificationError(
                exc.code,
                exc.message,
                exc.status_code,
                details={
                    **(exc.details or {}),
                    "proposal": serialize_pending_modification(pm),
                },
            ) from exc
        return serialize_pending_modification(pm)


async def list_pending_modifications_for_trip(
    session: AsyncSession,
    trip_id: UUID,
) -> list[PendingModification]:
    return list(
        (
            await session.scalars(
                select(PendingModification)
                .where(PendingModification.trip_id == trip_id)
                .order_by(PendingModification.created_at.desc())
            )
        ).all()
    )


async def recover_confirmed_pending_modifications(session: AsyncSession) -> int:
    """Recover any PendingModification rows left in 'confirmed' state after a crash."""
    rows = (
        await session.scalars(
            select(PendingModification)
            .where(PendingModification.status == "confirmed")
            .order_by(PendingModification.created_at.asc())
        )
    ).all()
    recovered = 0
    for pm in rows:
        res = await confirm_and_execute_pending_modification(
            session, pm.id, raise_on_failure=False
        )
        if res.get("status") in ("executed", "failed"):
            recovered += 1
    return recovered
