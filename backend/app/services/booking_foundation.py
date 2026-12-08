"""Booking proposal, authorization, and state machine service (Milestone 8.0)."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.booking import (
    BookingAttempt,
    BookingAuditEvent,
    BookingAuthorization,
    BookingOutboxEvent,
    BookingProposal,
    BookingRecord,
    PaymentAttempt,
    RefundRecord,
)
from app.db.models.trip import Trip
from app.schemas.booking import (
    BookingAuthorizationRequest,
    BookingProposalCreateRequest,
    assert_no_sensitive_payment_data,
)

PROPOSAL_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"pending_authorization", "cancelled"},
    "pending_authorization": {
        "authorized",
        "rejected",
        "expired",
        "price_changed",
        "inventory_unavailable",
        "cancelled",
    },
    "authorized": {"executing", "expired", "rejected", "price_changed", "cancelled"},
    "executing": {"confirmed", "failed", "uncertain", "price_changed", "inventory_unavailable"},
    "confirmed": {"cancelled"},
    "rejected": set(),
    "expired": set(),
    "price_changed": set(),
    "inventory_unavailable": set(),
    "failed": set(),
    "uncertain": {"confirmed", "failed", "cancelled"},
    "cancelled": set(),
}

AUTHORIZATION_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"authorized", "rejected", "expired", "revoked"},
    "authorized": {"consumed", "expired", "revoked"},
    "consumed": set(),
    "rejected": set(),
    "expired": set(),
    "revoked": set(),
}

BOOKING_ATTEMPT_TRANSITIONS: dict[str, set[str]] = {
    "created": {"submitted", "failed"},
    "submitted": {"processing", "confirmed", "failed", "uncertain_timeout", "reconciliation_required"},
    "processing": {"confirmed", "failed", "uncertain_timeout", "reconciliation_required"},
    "uncertain_timeout": {"confirmed", "failed", "reconciliation_required"},
    "reconciliation_required": {"confirmed", "failed"},
    "confirmed": set(),
    "failed": set(),
}

PAYMENT_ATTEMPT_TRANSITIONS: dict[str, set[str]] = {
    "created": {"pending", "authorized", "captured", "failed", "uncertain"},
    "pending": {"authorized", "captured", "failed", "uncertain"},
    "authorized": {"captured", "failed", "uncertain"},
    "uncertain": {"captured", "failed", "refund_pending"},
    "captured": {"refund_pending", "partially_refunded", "refunded"},
    "refund_pending": {"partially_refunded", "refunded", "failed"},
    "partially_refunded": {"refund_pending", "refunded"},
    "failed": set(),
    "refunded": set(),
}

REFUND_TRANSITIONS: dict[str, set[str]] = {
    "requested": {"processing", "succeeded", "failed", "uncertain"},
    "processing": {"succeeded", "failed", "uncertain"},
    "uncertain": {"succeeded", "failed"},
    "succeeded": set(),
    "failed": set(),
}


class BookingError(Exception):
    """Structured domain error for booking transaction operations."""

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


def compute_proposal_hash(
    *,
    candidate_ref: str,
    candidate_category: str,
    provider_id: str,
    provider_product_id: str | None,
    currency: str,
    total_payable_paise: int,
    proposal_payload: dict,
) -> str:
    canonical = json.dumps(
        {
            "candidate_ref": candidate_ref,
            "candidate_category": candidate_category,
            "provider_id": provider_id,
            "provider_product_id": provider_product_id,
            "currency": currency,
            "total_payable_paise": total_payable_paise,
            "proposal_payload": proposal_payload,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def assert_transition(
    table: dict[str, set[str]], current: str, target: str, entity: str
) -> None:
    if target not in table.get(current, set()):
        raise BookingError(
            "invalid_state_transition",
            f"Cannot transition {entity} from '{current}' to '{target}'.",
            409,
        )


async def record_audit_event(
    session: AsyncSession,
    *,
    trip_id: UUID,
    entity_type: str,
    entity_id: UUID,
    actor: str,
    action: str,
    metadata: dict | None = None,
) -> BookingAuditEvent:
    meta = metadata or {}
    assert_no_sensitive_payment_data(meta)
    ev = BookingAuditEvent(
        id=uuid4(),
        trip_id=trip_id,
        entity_type=entity_type,
        entity_id=entity_id,
        actor=actor,
        action=action,
        metadata_json=meta,
        created_at=_utcnow(),
    )
    session.add(ev)
    return ev


async def create_booking_proposal(
    session: AsyncSession,
    trip_id: UUID,
    req: BookingProposalCreateRequest,
    *,
    actor: str = "user",
) -> BookingProposal:
    trip = await session.get(Trip, trip_id)
    if trip is None:
        raise BookingError("trip_not_found", "Trip not found", 404)

    now = _utcnow()
    p_hash = compute_proposal_hash(
        candidate_ref=req.candidate_ref,
        candidate_category=req.candidate_category,
        provider_id=req.provider_id,
        provider_product_id=req.provider_product_id,
        currency=req.currency,
        total_payable_paise=req.total_payable_paise,
        proposal_payload=req.proposal_payload,
    )
    proposal = BookingProposal(
        id=uuid4(),
        trip_id=trip_id,
        candidate_ref=req.candidate_ref,
        candidate_category=req.candidate_category,
        provider_id=req.provider_id,
        provider_product_id=req.provider_product_id,
        proposal_payload=req.proposal_payload,
        proposal_hash=p_hash,
        currency=req.currency,
        total_payable_paise=req.total_payable_paise,
        price_verification_status=req.price_verification_status,
        inventory_verification_status=req.inventory_verification_status,
        status="pending_authorization",
        created_at=now,
        expires_at=now + timedelta(seconds=req.ttl_seconds),
    )
    session.add(proposal)
    await session.flush()
    await record_audit_event(
        session,
        trip_id=trip_id,
        entity_type="booking_proposal",
        entity_id=proposal.id,
        actor=actor,
        action="proposal_created",
        metadata={"proposal_hash": p_hash, "total_payable_paise": req.total_payable_paise},
    )
    await session.flush()
    return proposal


async def invalidate_proposal_on_change(
    session: AsyncSession,
    trip_id: UUID,
    proposal_id: UUID,
    *,
    reason_status: str = "price_changed",
    new_total_payable_paise: int | None = None,
    actor: str = "system",
) -> BookingProposal:
    proposal = await session.scalar(
        select(BookingProposal)
        .where(BookingProposal.id == proposal_id, BookingProposal.trip_id == trip_id)
        .with_for_update()
    )
    if proposal is None:
        raise BookingError("proposal_not_found", "Booking proposal not found", 404)
    assert_transition(PROPOSAL_TRANSITIONS, proposal.status, reason_status, "booking_proposal")
    if new_total_payable_paise is not None:
        proposal.total_payable_paise = new_total_payable_paise
        proposal.proposal_hash = compute_proposal_hash(
            candidate_ref=proposal.candidate_ref,
            candidate_category=proposal.candidate_category,
            provider_id=proposal.provider_id,
            provider_product_id=proposal.provider_product_id,
            currency=proposal.currency,
            total_payable_paise=new_total_payable_paise,
            proposal_payload=proposal.proposal_payload,
        )
    proposal.status = reason_status

    auths = (
        await session.scalars(
            select(BookingAuthorization)
            .where(BookingAuthorization.booking_proposal_id == proposal.id)
            .with_for_update()
        )
    ).all()
    for auth in auths:
        if auth.status in ("pending", "authorized"):
            auth.status = "revoked"

    await record_audit_event(
        session,
        trip_id=trip_id,
        entity_type="booking_proposal",
        entity_id=proposal.id,
        actor=actor,
        action=f"proposal_{reason_status}",
    )
    await session.flush()
    return proposal


async def authorize_booking_proposal(
    session: AsyncSession,
    trip_id: UUID,
    proposal_id: UUID,
    req: BookingAuthorizationRequest,
    *,
    actor: str = "user",
) -> tuple[BookingProposal, BookingAuthorization, BookingAttempt]:
    """Explicitly authorize a BookingProposal and atomically create execution intent."""
    proposal = await session.scalar(
        select(BookingProposal)
        .where(BookingProposal.id == proposal_id, BookingProposal.trip_id == trip_id)
        .with_for_update()
    )
    if proposal is None:
        raise BookingError("proposal_not_found", "Booking proposal not found", 404)

    existing_auth = await session.scalar(
        select(BookingAuthorization).where(
            BookingAuthorization.booking_proposal_id == proposal.id,
            BookingAuthorization.idempotency_key == req.idempotency_key,
        )
    )
    if existing_auth is not None:
        if (
            existing_auth.proposal_hash == req.proposal_hash
            and existing_auth.user_authorization_ref == req.user_authorization_ref
        ):
            attempt = await session.scalar(
                select(BookingAttempt).where(
                    BookingAttempt.booking_proposal_id == proposal.id,
                    BookingAttempt.internal_idempotency_key == f"auth-{existing_auth.id}",
                )
            )
            assert attempt is not None
            return proposal, existing_auth, attempt
        raise BookingError(
            "idempotency_key_conflict",
            "Authorization idempotency key was already used with different parameters.",
            409,
        )

    now = _utcnow()
    if proposal.expires_at <= now:
        if proposal.status in ("pending_authorization", "authorized"):
            proposal.status = "expired"
            await session.flush()
        raise BookingError("proposal_expired", "Booking proposal has expired.", 409)

    if proposal.status != "pending_authorization":
        raise BookingError(
            "invalid_proposal_state",
            f"Booking proposal cannot be authorized in state '{proposal.status}'.",
            409,
        )

    if req.proposal_hash != proposal.proposal_hash:
        raise BookingError(
            "proposal_hash_mismatch",
            "Authorization proposal_hash does not match the current proposal.",
            409,
        )

    # Atomic: pending_authorization -> authorized -> executing, auth consumed, attempt + outbox created
    auth = BookingAuthorization(
        id=uuid4(),
        booking_proposal_id=proposal.id,
        proposal_hash=req.proposal_hash,
        status="consumed",
        authorized_at=now,
        expires_at=proposal.expires_at,
        consumed_at=now,
        user_authorization_ref=req.user_authorization_ref,
        idempotency_key=req.idempotency_key,
        created_at=now,
    )
    session.add(auth)
    await session.flush()

    proposal.status = "executing"

    attempt_key = f"auth-{auth.id}"
    attempt = BookingAttempt(
        id=uuid4(),
        booking_proposal_id=proposal.id,
        provider=proposal.provider_id,
        provider_idempotency_key=attempt_key,
        internal_idempotency_key=attempt_key,
        attempt_number=1,
        execution_status="created",
        request_hash=proposal.proposal_hash,
        created_at=now,
        updated_at=now,
    )
    session.add(attempt)
    await session.flush()

    outbox = BookingOutboxEvent(
        id=uuid4(),
        booking_proposal_id=proposal.id,
        event_type="booking.execute_intent",
        idempotency_key=attempt_key,
        payload={
            "attempt_id": str(attempt.id),
            "authorization_id": str(auth.id),
            "proposal_hash": proposal.proposal_hash,
        },
        status="pending",
        attempts=0,
        created_at=now,
    )
    if proposal.provider_id != "hotelbeds_test":  # Hotel fulfillment starts after verified capture.
        session.add(outbox)
    await record_audit_event(
        session,
        trip_id=trip_id,
        entity_type="booking_authorization",
        entity_id=auth.id,
        actor=actor,
        action="authorization_consumed_and_intent_queued",
        metadata={"proposal_id": str(proposal.id), "attempt_id": str(attempt.id)},
    )
    await session.flush()
    return proposal, auth, attempt


async def revoke_booking_proposal(
    session: AsyncSession,
    trip_id: UUID,
    proposal_id: UUID,
    reason: str,
    *,
    actor: str = "user",
) -> BookingProposal:
    proposal = await session.scalar(
        select(BookingProposal)
        .where(BookingProposal.id == proposal_id, BookingProposal.trip_id == trip_id)
        .with_for_update()
    )
    if proposal is None:
        raise BookingError("proposal_not_found", "Booking proposal not found", 404)
    assert_transition(PROPOSAL_TRANSITIONS, proposal.status, "rejected", "booking_proposal")
    proposal.status = "rejected"
    await record_audit_event(
        session,
        trip_id=trip_id,
        entity_type="booking_proposal",
        entity_id=proposal.id,
        actor=actor,
        action="proposal_rejected",
        metadata={"reason": reason},
    )
    await session.flush()
    return proposal


async def get_booking_status_summary(
    session: AsyncSession, trip_id: UUID, proposal_id: UUID
) -> dict:
    proposal = await session.scalar(
        select(BookingProposal).where(
            BookingProposal.id == proposal_id, BookingProposal.trip_id == trip_id
        )
    )
    if proposal is None:
        raise BookingError("proposal_not_found", "Booking proposal not found", 404)
    auths = list(
        (
            await session.scalars(
                select(BookingAuthorization).where(
                    BookingAuthorization.booking_proposal_id == proposal.id
                )
            )
        ).all()
    )
    attempts = list(
        (
            await session.scalars(
                select(BookingAttempt).where(
                    BookingAttempt.booking_proposal_id == proposal.id
                )
            )
        ).all()
    )
    record = await session.scalar(
        select(BookingRecord).where(BookingRecord.booking_proposal_id == proposal.id)
    )
    payments = list(
        (
            await session.scalars(
                select(PaymentAttempt).where(
                    PaymentAttempt.booking_proposal_id == proposal.id
                )
            )
        ).all()
    )
    pay_ids = [p.id for p in payments]
    refunds: list[RefundRecord] = []
    if pay_ids:
        refunds = list(
            (
                await session.scalars(
                    select(RefundRecord).where(
                        RefundRecord.payment_attempt_id.in_(pay_ids)
                    )
                )
            ).all()
        )
    return {
        "proposal": proposal,
        "authorizations": auths,
        "attempts": attempts,
        "record": record,
        "payments": payments,
        "refunds": refunds,
    }
