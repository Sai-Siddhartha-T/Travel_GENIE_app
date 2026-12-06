"""Provider-independent booking, payment, and refund reconciliation service."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.booking import (
    BookingAttempt,
    BookingProposal,
    BookingRecord,
    PaymentAttempt,
    RefundRecord,
)
from app.schemas.booking import ReconciliationResult
from app.services.booking_foundation import (
    BOOKING_ATTEMPT_TRANSITIONS,
    PAYMENT_ATTEMPT_TRANSITIONS,
    PROPOSAL_TRANSITIONS,
    REFUND_TRANSITIONS,
    BookingError,
    assert_transition,
    record_audit_event,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(slots=True)
class ReconciliationProbeResult:
    """Result from a provider status lookup."""

    outcome: str  # confirmed | failed | still_pending | unsupported
    provider_ref: str | None = None
    reason: str | None = None
    confirmation_details: dict[str, Any] | None = None


class BookingReconciliationAdapter(Protocol):
    """Protocol for looking up uncertain booking/payment/refund states at providers."""

    async def lookup_booking_status(self, attempt: BookingAttempt) -> ReconciliationProbeResult:
        ...

    async def lookup_payment_status(self, payment: PaymentAttempt) -> ReconciliationProbeResult:
        ...

    async def lookup_refund_status(self, refund: RefundRecord) -> ReconciliationProbeResult:
        ...


async def reconcile_booking_attempt(
    session: AsyncSession,
    *,
    attempt_id: uuid.UUID,
    adapter: BookingReconciliationAdapter | None = None,
) -> ReconciliationResult:
    """Reconcile an uncertain or in-progress BookingAttempt without guessing."""
    attempt = await session.get(BookingAttempt, attempt_id, with_for_update=True)
    if attempt is None:
        raise BookingError("booking_attempt_not_found", "BookingAttempt not found", status_code=404)

    proposal = await session.get(BookingProposal, attempt.booking_proposal_id, with_for_update=True)
    if proposal is None:
        raise BookingError("booking_proposal_not_found", "BookingProposal not found", status_code=404)

    if attempt.execution_status in {"confirmed", "failed"}:
        return ReconciliationResult(
            entity_type="booking_attempt",
            entity_id=attempt.id,
            status="reconciled" if attempt.execution_status == "confirmed" else "failed",
            manual_reconciliation_required=False,
            message=f"BookingAttempt already in terminal state '{attempt.execution_status}'",
        )

    if adapter is None:
        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="reconciler",
            action="reconcile.unsupported",
            metadata={"reason": "no_reconciliation_adapter"},
        )
        return ReconciliationResult(
            entity_type="booking_attempt",
            entity_id=attempt.id,
            status="unsupported",
            manual_reconciliation_required=True,
            message="Provider lookup adapter not available",
        )

    probe = await adapter.lookup_booking_status(attempt)
    prev = attempt.execution_status

    if probe.outcome == "unsupported":
        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="reconciler",
            action="reconcile.unsupported",
            metadata={"reason": probe.reason},
        )
        return ReconciliationResult(
            entity_type="booking_attempt",
            entity_id=attempt.id,
            status="unsupported",
            manual_reconciliation_required=True,
            message=probe.reason or "Provider lookup unsupported",
        )

    if probe.outcome == "confirmed":
        assert_transition(
            BOOKING_ATTEMPT_TRANSITIONS, attempt.execution_status, "confirmed", "BookingAttempt"
        )
        attempt.execution_status = "confirmed"
        attempt.provider_reference = probe.provider_ref or attempt.provider_reference
        attempt.updated_at = _utcnow()

        if proposal.status in {"executing", "uncertain"}:
            assert_transition(
                PROPOSAL_TRANSITIONS, proposal.status, "confirmed", "BookingProposal"
            )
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
                    provider_reference=attempt.provider_reference or f"ref-{attempt.id}",
                    booking_status="confirmed",
                    confirmation_details=probe.confirmation_details or {},
                    provider_confirmed_at=_utcnow(),
                    cancellation_status="none",
                )
            )

        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="reconciler",
            action="reconcile.confirmed",
            metadata={"previous_status": prev, "provider_reference": attempt.provider_reference},
        )
        await session.flush()
        return ReconciliationResult(
            entity_type="booking_attempt",
            entity_id=attempt.id,
            status="reconciled",
            manual_reconciliation_required=False,
            message="BookingAttempt reconciled to confirmed",
        )

    if probe.outcome == "failed":
        assert_transition(
            BOOKING_ATTEMPT_TRANSITIONS, attempt.execution_status, "failed", "BookingAttempt"
        )
        attempt.execution_status = "failed"
        attempt.error_classification = "reconciled_failed"
        attempt.updated_at = _utcnow()

        if proposal.status in {"executing", "uncertain"}:
            assert_transition(PROPOSAL_TRANSITIONS, proposal.status, "failed", "BookingProposal")
            proposal.status = "failed"

        await record_audit_event(
            session,
            trip_id=proposal.trip_id,
            entity_type="booking_attempt",
            entity_id=attempt.id,
            actor="reconciler",
            action="reconcile.failed",
            metadata={"previous_status": prev, "reason": probe.reason},
        )
        await session.flush()
        return ReconciliationResult(
            entity_type="booking_attempt",
            entity_id=attempt.id,
            status="failed",
            manual_reconciliation_required=False,
            message=probe.reason or "BookingAttempt reconciled to failed",
        )

    return ReconciliationResult(
        entity_type="booking_attempt",
        entity_id=attempt.id,
        status="still_pending",
        manual_reconciliation_required=attempt.execution_status == "uncertain_timeout",
        message=probe.reason or "Provider reports booking still pending",
    )


async def reconcile_payment_attempt(
    session: AsyncSession,
    *,
    payment_id: uuid.UUID,
    adapter: BookingReconciliationAdapter | None = None,
) -> ReconciliationResult:
    """Reconcile an uncertain or pending PaymentAttempt."""
    payment = await session.get(PaymentAttempt, payment_id, with_for_update=True)
    if payment is None:
        raise BookingError("payment_attempt_not_found", "PaymentAttempt not found", status_code=404)

    if adapter is None:
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="unsupported",
            manual_reconciliation_required=True,
            message="Provider lookup adapter not available",
        )

    probe = await adapter.lookup_payment_status(payment)
    if probe.outcome == "confirmed" and payment.payment_status != "captured":
        assert_transition(
            PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "captured", "PaymentAttempt"
        )
        payment.payment_status = "captured"
        payment.provider_payment_ref = probe.provider_ref or payment.provider_payment_ref
        payment.updated_at = _utcnow()
        await session.flush()
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="reconciled",
            message="Payment reconciled to captured",
        )
    if probe.outcome == "failed" and payment.payment_status != "failed":
        assert_transition(
            PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "failed", "PaymentAttempt"
        )
        payment.payment_status = "failed"
        payment.updated_at = _utcnow()
        await session.flush()
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="failed",
            message=probe.reason or "Payment reconciled to failed",
        )
    if probe.outcome == "unsupported":
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="unsupported",
            manual_reconciliation_required=True,
            message=probe.reason or "Provider lookup unsupported",
        )
    return ReconciliationResult(
        entity_type="payment_attempt",
        entity_id=payment.id,
        status="still_pending",
        message="Payment still pending",
    )


async def reconcile_refund_record(
    session: AsyncSession,
    *,
    refund_id: uuid.UUID,
    adapter: BookingReconciliationAdapter | None = None,
) -> ReconciliationResult:
    """Reconcile a requested/processing RefundRecord."""
    refund = await session.get(RefundRecord, refund_id, with_for_update=True)
    if refund is None:
        raise BookingError("refund_not_found", "RefundRecord not found", status_code=404)

    if adapter is None:
        return ReconciliationResult(
            entity_type="refund_record",
            entity_id=refund.id,
            status="unsupported",
            manual_reconciliation_required=True,
            message="Provider lookup adapter not available",
        )

    probe = await adapter.lookup_refund_status(refund)
    if probe.outcome == "confirmed" and refund.refund_status != "succeeded":
        assert_transition(REFUND_TRANSITIONS, refund.refund_status, "succeeded", "RefundRecord")
        refund.refund_status = "succeeded"
        refund.provider_refund_ref = probe.provider_ref or refund.provider_refund_ref
        refund.updated_at = _utcnow()
        await session.flush()
        return ReconciliationResult(
            entity_type="refund_record",
            entity_id=refund.id,
            status="reconciled",
            message="Refund reconciled to succeeded",
        )
    if probe.outcome == "failed" and refund.refund_status != "failed":
        assert_transition(REFUND_TRANSITIONS, refund.refund_status, "failed", "RefundRecord")
        refund.refund_status = "failed"
        refund.updated_at = _utcnow()
        await session.flush()
        return ReconciliationResult(
            entity_type="refund_record",
            entity_id=refund.id,
            status="failed",
            message=probe.reason or "Refund reconciled to failed",
        )
    return ReconciliationResult(
        entity_type="refund_record",
        entity_id=refund.id,
        status="still_pending",
        message="Refund still pending",
    )


async def create_refund_for_failed_or_cancelled_booking(
    session: AsyncSession,
    *,
    payment_attempt_id: uuid.UUID,
    booking_attempt_id: uuid.UUID,
    refund_amount_paise: int,
    reason: str,
    idempotency_key: str,
    actor: str = "system",
) -> RefundRecord:
    """Create a RefundRecord only after booking is confirmed failed or cancelled.

    Explicitly blocks refund creation when the BookingAttempt is ``uncertain_timeout``,
    ``reconciliation_required``, ``submitted``, or ``processing`` so we never
    auto-refund an unverified booking.
    """
    payment = await session.get(PaymentAttempt, payment_attempt_id, with_for_update=True)
    if payment is None:
        raise BookingError("payment_attempt_not_found", "PaymentAttempt not found", status_code=404)

    if payment.payment_status != "captured":
        raise BookingError(
            "payment_not_captured",
            f"Cannot refund payment in status '{payment.payment_status}'",
            status_code=409,
        )

    attempt = await session.get(BookingAttempt, booking_attempt_id, with_for_update=True)
    if attempt is None:
        raise BookingError("booking_attempt_not_found", "BookingAttempt not found", status_code=404)

    proposal = await session.get(BookingProposal, attempt.booking_proposal_id)
    if proposal is None:
        raise BookingError("booking_proposal_not_found", "BookingProposal not found", status_code=404)

    if attempt.execution_status in {
        "uncertain_timeout",
        "reconciliation_required",
        "submitted",
        "processing",
        "created",
    }:
        raise BookingError(
            "booking_outcome_uncertain",
            f"Cannot create refund while BookingAttempt is '{attempt.execution_status}'; reconcile first",
            status_code=409,
        )

    if attempt.execution_status != "failed" and proposal.status != "cancelled":
        raise BookingError(
            "booking_not_refundable_state",
            f"BookingAttempt in status '{attempt.execution_status}' is not eligible for refund",
            status_code=409,
        )

    if refund_amount_paise <= 0 or refund_amount_paise > payment.amount_paise:
        raise BookingError("invalid_refund_amount", "Invalid refund amount", status_code=400)

    refund = RefundRecord(
        payment_attempt_id=payment.id,
        refund_amount_paise=refund_amount_paise,
        currency=payment.currency,
        refund_status="requested",
        reason=reason,
        idempotency_key=idempotency_key,
    )
    session.add(refund)
    await session.flush()

    await record_audit_event(
        session,
        trip_id=proposal.trip_id,
        entity_type="refund_record",
        entity_id=refund.id,
        actor=actor,
        action="refund.created",
        metadata={
            "payment_attempt_id": str(payment.id),
            "booking_attempt_id": str(attempt.id),
            "refund_amount_paise": refund_amount_paise,
            "reason": reason,
        },
    )
    return refund
