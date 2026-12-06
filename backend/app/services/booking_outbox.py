"""Transactional outbox processor for provider-independent booking execution."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol
import uuid

from sqlalchemy import select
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


async def process_pending_outbox_events(
    session: AsyncSession,
    *,
    adapter: BookingExecutionAdapter,
    batch_size: int = 10,
    max_attempts: int = 3,
) -> dict[str, int]:
    """Claim and process pending booking outbox events using FOR UPDATE SKIP LOCKED.

    - Duplicate-delivery protection: if the BookingAttempt is already in a terminal
      or uncertain state (``confirmed``, ``failed``, ``uncertain_timeout``,
      ``reconciliation_required``), the outbox event is marked ``completed``
      without invoking the external adapter again.
    - ``uncertain_timeout`` NEVER auto-retries: it marks the attempt
      ``uncertain_timeout`` and outbox event ``manual_reconciliation``.
    - ``failed_transient`` resets outbox event to ``pending`` up to ``max_attempts``,
      then escalates to ``failed``.
    """
    stmt = (
        select(BookingOutboxEvent)
        .where(BookingOutboxEvent.status == "pending")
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

    for event in events:
        event.status = "processing"
        event.attempts = (event.attempts or 0) + 1

        payload = dict(event.payload or {})
        proposal = await session.get(BookingProposal, event.booking_proposal_id, with_for_update=True)
        if proposal is None:
            event.status = "failed"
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

        try:
            outcome = await adapter.execute_booking_attempt(
                attempt=attempt,
                proposal=proposal,
                payload=payload,
            )
        except TimeoutError:
            outcome = ExecutionOutcome(
                status="uncertain_timeout",
                error_classification="timeout",
            )
        except Exception:  # noqa: BLE001
            outcome = ExecutionOutcome(
                status="failed_transient",
                error_classification="adapter_exception",
            )

        if outcome.status == "confirmed":
            assert_transition(
                BOOKING_ATTEMPT_TRANSITIONS, attempt.execution_status, "confirmed", "BookingAttempt"
            )
            attempt.execution_status = "confirmed"
            attempt.provider_reference = outcome.provider_reference
            attempt.updated_at = _utcnow()

            if proposal.status == "executing":
                assert_transition(
                    PROPOSAL_TRANSITIONS, proposal.status, "confirmed", "BookingProposal"
                )
                proposal.status = "confirmed"

            existing_rec = (
                await session.execute(
                    select(BookingRecord).where(
                        BookingRecord.booking_proposal_id == proposal.id
                    )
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
                BOOKING_ATTEMPT_TRANSITIONS,
                attempt.execution_status,
                "uncertain_timeout",
                "BookingAttempt",
            )
            attempt.execution_status = "uncertain_timeout"
            attempt.error_classification = outcome.error_classification or "timeout"
            attempt.updated_at = _utcnow()

            if proposal.status == "executing":
                assert_transition(
                    PROPOSAL_TRANSITIONS, proposal.status, "uncertain", "BookingProposal"
                )
                proposal.status = "uncertain"

            # Never auto-retry uncertain timeouts; wait for reconciliation.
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

        elif outcome.status == "failed_transient" and event.attempts < max_attempts:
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
                    "attempts": event.attempts,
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
                assert_transition(
                    PROPOSAL_TRANSITIONS, proposal.status, "failed", "BookingProposal"
                )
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

    await session.flush()
    return counts
