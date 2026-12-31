"""Transactional outbox processor with crash-consistent claim/lease protocol.

Implements strict two-transaction execution for production workers:
  1. Transaction A (Claim & Commit): FOR UPDATE SKIP LOCKED claims pending (or
     expired-lease processing) rows, sets ``lease_owner`` + ``lease_expires_at``,
     increments ``attempts``, transitions attempt->submitted / proposal->executing,
     and commits.
  2. Outside Transaction: Invokes the external supplier adapter using the stable
     attempt idempotency key so no DB transaction stays open across network I/O.
  3. Transaction B (Finalize & Commit): Locks rows, records supplier outcome
     (confirmed / uncertain_timeout / failed_transient / failed), clears lease,
     and commits.

Also preserves ``process_pending_outbox_events(session, ...)`` for existing
single-session callers/unit tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Protocol
import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.booking import (
    BookingAttempt,
    BookingOutboxEvent,
    BookingProposal,
    BookingRecord,
)
from app.services.booking_foundation import (
    BOOKING_ATTEMPT_TRANSITIONS,
    PROPOSAL_TRANSITIONS,
    assert_transition,
    record_audit_event,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(slots=True)
class ExecutionOutcome:
    """Result returned by a BookingExecutionAdapter."""

    status: str  # confirmed | failed_transient | failed_permanent | uncertain_timeout
    provider_reference: str | None = None
    error_classification: str | None = None
    confirmation_details: dict[str, Any] | None = None


@dataclass(slots=True)
class ClaimedOutboxItem:
    event_id: uuid.UUID
    proposal_id: uuid.UUID
    attempt_id: uuid.UUID
    trip_id: uuid.UUID
    attempt_number: int
    event_attempts: int
    idempotency_key: str
    payload: dict[str, Any]


class BookingExecutionAdapter(Protocol):
    """Protocol for provider-specific booking execution adapters (Milestone 8.1+)."""

    async def execute_booking_attempt(
        self,
        *,
        attempt: BookingAttempt,
        proposal: BookingProposal,
        payload: dict[str, Any],
    ) -> ExecutionOutcome:
        ...


async def _claim_events_in_tx(
    session: AsyncSession,
    *,
    batch_size: int,
    worker_id: str,
    lease_seconds: int,
) -> tuple[list[ClaimedOutboxItem], dict[str, int]]:
    now = _utcnow()
    lease_until = now + timedelta(seconds=max(5, lease_seconds))
    stmt = (
        select(BookingOutboxEvent)
        .where(
            or_(
                BookingOutboxEvent.status == "pending",
                (
                    (BookingOutboxEvent.status == "processing")
                    & (BookingOutboxEvent.lease_expires_at.is_not(None))
                    & (BookingOutboxEvent.lease_expires_at < now)
                ),
            )
        )
        .order_by(BookingOutboxEvent.created_at.asc())
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )
    events = list((await session.execute(stmt)).scalars().all())
    counts = {
        "claimed": len(events),
        "processed": 0,
        "skipped_duplicate": 0,
        "retried": 0,
        "uncertain": 0,
        "failed": 0,
    }
    claimed: list[ClaimedOutboxItem] = []

    for event in events:
        event.status = "processing"
        event.lease_owner = worker_id
        event.lease_expires_at = lease_until
        event.attempts = (event.attempts or 0) + 1

        payload = dict(event.payload or {})
        proposal = await session.get(BookingProposal, event.booking_proposal_id, with_for_update=True)
        if proposal is None:
            event.status = "failed"
            event.lease_owner = None
            event.lease_expires_at = None
            event.last_error_code = "proposal_not_found"
            counts["failed"] += 1
            continue

        attempt_id_raw = payload.get("booking_attempt_id")
        if attempt_id_raw:
            attempt = await session.get(
                BookingAttempt, uuid.UUID(str(attempt_id_raw)), with_for_update=True
            )
        else:
            attempt = (
                await session.execute(
                    select(BookingAttempt)
                    .where(BookingAttempt.booking_proposal_id == proposal.id)
                    .order_by(BookingAttempt.attempt_number.desc())
                    .limit(1)
                    .with_for_update()
                )
            ).scalar_one_or_none()

        if attempt is None:
            event.status = "failed"
            event.lease_owner = None
            event.lease_expires_at = None
            event.last_error_code = "attempt_not_found"
            counts["failed"] += 1
            continue

        # Duplicate-delivery / already-resolved guard
        if attempt.execution_status in {
            "confirmed",
            "failed",
            "uncertain_timeout",
            "reconciliation_required",
        }:
            event.status = "completed"
            event.lease_owner = None
            event.lease_expires_at = None
            event.processed_at = _utcnow()
            counts["skipped_duplicate"] += 1
            await record_audit_event(
                session,
                trip_id=proposal.trip_id,
                entity_type="booking_outbox_event",
                entity_id=event.id,
                actor="outbox_worker",
                action="outbox.duplicate_delivery_skipped",
                metadata={"attempt_id": str(attempt.id), "status": attempt.execution_status},
            )
            continue

        if attempt.execution_status == "created":
            assert_transition(
                BOOKING_ATTEMPT_TRANSITIONS, attempt.execution_status, "submitted", "BookingAttempt"
            )
            attempt.execution_status = "submitted"
            attempt.updated_at = _utcnow()

        if proposal.status == "authorized":
            assert_transition(PROPOSAL_TRANSITIONS, proposal.status, "executing", "BookingProposal")
            proposal.status = "executing"

        claimed.append(
            ClaimedOutboxItem(
                event_id=event.id,
                proposal_id=proposal.id,
                attempt_id=attempt.id,
                trip_id=proposal.trip_id,
                attempt_number=attempt.attempt_number,
                event_attempts=event.attempts,
                idempotency_key=attempt.provider_idempotency_key or attempt.internal_idempotency_key,
                payload=payload,
            )
        )

    await session.flush()
    return claimed, counts


async def _apply_outcome_in_tx(
    session: AsyncSession,
    *,
    item: ClaimedOutboxItem,
    outcome: ExecutionOutcome,
    max_attempts: int,
    counts: dict[str, int],
) -> None:
    event = await session.get(BookingOutboxEvent, item.event_id, with_for_update=True)
    proposal = await session.get(BookingProposal, item.proposal_id, with_for_update=True)
    attempt = await session.get(BookingAttempt, item.attempt_id, with_for_update=True)
    if event is None or proposal is None or attempt is None:
        return

    # Clear lease regardless of outcome
    event.lease_owner = None
    event.lease_expires_at = None

    if attempt.execution_status in {"confirmed", "failed", "uncertain_timeout", "reconciliation_required"}:
        event.status = "completed"
        event.processed_at = _utcnow()
        counts["skipped_duplicate"] += 1
        return

    if outcome.status == "confirmed":
        assert_transition(
            BOOKING_ATTEMPT_TRANSITIONS, attempt.execution_status, "confirmed", "BookingAttempt"
        )
        attempt.execution_status = "confirmed"
        attempt.provider_reference = outcome.provider_reference
        attempt.updated_at = _utcnow()

        if proposal.status == "executing":
            assert_transition(PROPOSAL_TRANSITIONS, proposal.status, "confirmed", "BookingProposal")
            proposal.status = "confirmed"

        existing_rec = (
            await session.execute(
                select(BookingRecord).where(BookingRecord.booking_proposal_id == proposal.id)
            )
        ).scalar_one_or_none()
        if existing_rec is None:
            session.add(
                BookingRecord(
                    booking_proposal_id=proposal.id,
                    provider_reference=outcome.provider_reference or f"ref-{attempt.id}",
                    booking_status="confirmed",
                    confirmation_details=outcome.confirmation_details or {},
                    provider_confirmed_at=_utcnow(),
                    cancellation_status="none",
                )
            )

        event.status = "completed"
        event.processed_at = _utcnow()
        counts["processed"] += 1
        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="outbox_worker",
            action="booking_attempt.confirmed",
            metadata={"provider_reference": outcome.provider_reference},
        )

    elif outcome.status == "uncertain_timeout":
        assert_transition(
            BOOKING_ATTEMPT_TRANSITIONS, attempt.execution_status, "uncertain_timeout", "BookingAttempt"
        )
        attempt.execution_status = "uncertain_timeout"
        attempt.error_classification = outcome.error_classification or "timeout"
        attempt.updated_at = _utcnow()

        if proposal.status == "executing":
            assert_transition(PROPOSAL_TRANSITIONS, proposal.status, "uncertain", "BookingProposal")
            proposal.status = "uncertain"

        event.status = "manual_reconciliation"
        event.last_error_code = attempt.error_classification
        event.processed_at = _utcnow()
        counts["uncertain"] += 1
        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="outbox_worker",
            action="booking_attempt.uncertain_timeout",
            metadata={"error_classification": attempt.error_classification},
        )

    elif outcome.status == "failed_transient" and item.event_attempts < max_attempts:
        attempt.error_classification = outcome.error_classification or "transient_error"
        attempt.updated_at = _utcnow()
        event.status = "pending"
        event.last_error_code = attempt.error_classification
        counts["retried"] += 1
        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="outbox_worker",
            action="booking_attempt.failed_transient",
            metadata={
                "attempts": item.event_attempts,
                "error_classification": attempt.error_classification,
            },
        )

    else:
        assert_transition(
            BOOKING_ATTEMPT_TRANSITIONS, attempt.execution_status, "failed", "BookingAttempt"
        )
        attempt.execution_status = "failed"
        attempt.error_classification = outcome.error_classification or "failed_permanent"
        attempt.updated_at = _utcnow()

        if proposal.status == "executing":
            assert_transition(PROPOSAL_TRANSITIONS, proposal.status, "failed", "BookingProposal")
            proposal.status = "failed"

        event.status = "failed"
        event.last_error_code = attempt.error_classification
        event.processed_at = _utcnow()
        counts["failed"] += 1
        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="outbox_worker",
            action="booking_attempt.failed",
            metadata={"error_classification": attempt.error_classification},
        )


async def run_outbox_worker_cycle(
    session_factory: Callable[[], AsyncSession],
    *,
    adapter: BookingExecutionAdapter,
    batch_size: int = 10,
    max_attempts: int = 3,
    lease_seconds: int = 60,
    worker_id: str | None = None,
) -> dict[str, int]:
    """Crash-consistent two-transaction outbox worker cycle.

    Transaction A commits the lease claim BEFORE any external adapter I/O.
    Transaction B commits the finalized supplier outcome afterward.
    """
    wid = worker_id or f"outbox-{uuid.uuid4().hex[:8]}"
    # TX A: Claim & Commit
    async with session_factory() as claim_session, claim_session.begin():
        claimed, counts = await _claim_events_in_tx(
            claim_session,
            batch_size=batch_size,
            worker_id=wid,
            lease_seconds=lease_seconds,
        )

    if not claimed:
        return counts

    # Outside DB transaction: call external supplier adapter
    for item in claimed:
        async with session_factory() as read_session:
            proposal_snap = await read_session.get(BookingProposal, item.proposal_id)
            attempt_snap = await read_session.get(BookingAttempt, item.attempt_id)
        if proposal_snap is None or attempt_snap is None:
            outcome = ExecutionOutcome(status="failed_permanent", error_classification="missing_row")
        else:
            try:
                outcome = await adapter.execute_booking_attempt(
                    attempt=attempt_snap,
                    proposal=proposal_snap,
                    payload=item.payload,
                )
            except TimeoutError:
                outcome = ExecutionOutcome(status="uncertain_timeout", error_classification="timeout")
            except Exception:  # noqa: BLE001
                outcome = ExecutionOutcome(status="failed_transient", error_classification="adapter_exception")

        # TX B: Persist & Commit
        async with session_factory() as finalize_session, finalize_session.begin():
            await _apply_outcome_in_tx(
                finalize_session,
                item=item,
                outcome=outcome,
                max_attempts=max_attempts,
                counts=counts,
            )

    return counts


async def process_pending_outbox_events(
    session: AsyncSession,
    *,
    adapter: BookingExecutionAdapter,
    batch_size: int = 10,
    max_attempts: int = 3,
    lease_seconds: int = 60,
    worker_id: str | None = None,
) -> dict[str, int]:
    """Single-session helper preserved for backwards compatibility with callers/tests.

    For crash-consistent multi-transaction execution in production workers, use
    ``run_outbox_worker_cycle(session_factory, ...)``.
    """
    wid = worker_id or f"outbox-{uuid.uuid4().hex[:8]}"
    claimed, counts = await _claim_events_in_tx(
        session,
        batch_size=batch_size,
        worker_id=wid,
        lease_seconds=lease_seconds,
    )
    for item in claimed:
        proposal = await session.get(BookingProposal, item.proposal_id)
        attempt = await session.get(BookingAttempt, item.attempt_id)
        if proposal is None or attempt is None:
            continue
        try:
            outcome = await adapter.execute_booking_attempt(
                attempt=attempt,
                proposal=proposal,
                payload=item.payload,
            )
        except TimeoutError:
            outcome = ExecutionOutcome(status="uncertain_timeout", error_classification="timeout")
        except Exception:  # noqa: BLE001
            outcome = ExecutionOutcome(status="failed_transient", error_classification="adapter_exception")
        await _apply_outcome_in_tx(
            session,
            item=item,
            outcome=outcome,
            max_attempts=max_attempts,
            counts=counts,
        )
    await session.flush()
    return counts
