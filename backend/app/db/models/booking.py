"""Provider-independent booking transaction foundation models (Milestone 8.0)."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BookingProposal(Base):
    __tablename__ = "booking_proposals"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    candidate_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    candidate_category: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_product_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    proposal_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    proposal_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    total_payable_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    price_verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    inventory_verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("total_payable_paise >= 0", name="ck_booking_proposals_amount"),
        CheckConstraint(
            "status IN ('draft','pending_authorization','authorized','executing','confirmed','rejected','expired','price_changed','inventory_unavailable','failed','uncertain','cancelled')",
            name="ck_booking_proposals_status",
        ),
        Index("ix_booking_proposals_trip_status", "trip_id", "status"),
    )


class BookingAuthorization(Base):
    __tablename__ = "booking_authorizations"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    booking_proposal_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False
    )
    proposal_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user_authorization_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','authorized','consumed','rejected','expired','revoked')",
            name="ck_booking_authorizations_status",
        ),
        UniqueConstraint("booking_proposal_id", "idempotency_key", name="uq_booking_auth_idempotency"),
        Index("ix_booking_auth_proposal_status", "booking_proposal_id", "status"),
    )


class BookingAttempt(Base):
    __tablename__ = "booking_attempts"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    booking_proposal_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    internal_idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    provider_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    error_classification: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        CheckConstraint("attempt_number >= 1", name="ck_booking_attempts_num"),
        CheckConstraint(
            "execution_status IN ('created','submitted','processing','confirmed','failed','uncertain_timeout','reconciliation_required')",
            name="ck_booking_attempts_status",
        ),
        UniqueConstraint("booking_proposal_id", "internal_idempotency_key", name="uq_booking_attempts_idempotency"),
        Index("ix_booking_attempts_proposal_status", "booking_proposal_id", "execution_status"),
    )


class BookingRecord(Base):
    __tablename__ = "booking_records"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    booking_proposal_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False
    )
    provider_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    booking_status: Mapped[str] = mapped_column(String(32), nullable=False, default="confirmed")
    confirmation_details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    provider_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        UniqueConstraint("booking_proposal_id", name="uq_booking_records_proposal"),
        Index("ix_booking_records_provider_ref", "provider_reference"),
    )


class PaymentAttempt(Base):
    __tablename__ = "payment_attempts"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    booking_proposal_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False
    )
    booking_attempt_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("booking_attempts.id", ondelete="SET NULL"), nullable=True
    )
    payment_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_payment_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    payment_status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_response_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        CheckConstraint("amount_paise >= 0", name="ck_payment_attempts_amount"),
        CheckConstraint(
            "payment_status IN ('created','pending','authorized','captured','failed','uncertain','refund_pending','partially_refunded','refunded')",
            name="ck_payment_attempts_status",
        ),
        UniqueConstraint("booking_proposal_id", "idempotency_key", name="uq_payment_attempts_idempotency"),
        Index("ix_payment_attempts_proposal", "booking_proposal_id"),
    )


class RefundRecord(Base):
    __tablename__ = "refund_records"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    payment_attempt_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("payment_attempts.id", ondelete="CASCADE"), nullable=False
    )
    provider_refund_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    refund_amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    refund_status: Mapped[str] = mapped_column(String(24), nullable=False, default="requested")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        CheckConstraint("refund_amount_paise >= 0", name="ck_refund_records_amount"),
        CheckConstraint(
            "refund_status IN ('requested','processing','succeeded','failed','uncertain')",
            name="ck_refund_records_status",
        ),
        UniqueConstraint("payment_attempt_id", "idempotency_key", name="uq_refund_records_idempotency"),
    )


class ProviderWebhookEvent(Base):
    __tablename__ = "provider_webhook_events"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    signature_verification_status: Mapped[str] = mapped_column(String(24), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    sanitized_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_provider_webhook_event"),
        Index("ix_provider_webhook_events_status", "processing_status"),
    )


class BookingOutboxEvent(Base):
    __tablename__ = "booking_outbox_events"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    booking_proposal_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lease_owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','processing','completed','failed','manual_reconciliation')",
            name="ck_booking_outbox_status",
        ),
        UniqueConstraint("event_type", "idempotency_key", name="uq_booking_outbox_idempotency"),
        Index("ix_booking_outbox_status_created", "status", "created_at"),
    )


class BookingAuditEvent(Base):
    __tablename__ = "booking_audit_events"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        Index("ix_booking_audit_events_trip_created", "trip_id", "created_at"),
    )
