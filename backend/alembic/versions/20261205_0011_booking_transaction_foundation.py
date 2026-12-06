"""0011 booking transaction foundation tables

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "booking_proposals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("trip_id", UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("candidate_ref", sa.String(255), nullable=False),
        sa.Column("candidate_category", sa.String(32), nullable=False),
        sa.Column("provider_id", sa.String(64), nullable=False),
        sa.Column("provider_product_id", sa.String(255), nullable=True),
        sa.Column("proposal_payload", JSONB(), nullable=False),
        sa.Column("proposal_hash", sa.String(64), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("total_payable_paise", sa.BigInteger(), nullable=False),
        sa.Column("price_verification_status", sa.String(32), nullable=False),
        sa.Column("inventory_verification_status", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("total_payable_paise >= 0", name="ck_booking_proposals_amount"),
        sa.CheckConstraint(
            "status IN ('draft','pending_authorization','authorized','executing','confirmed','rejected','expired','price_changed','inventory_unavailable','failed','uncertain','cancelled')",
            name="ck_booking_proposals_status",
        ),
    )
    op.create_index("ix_booking_proposals_trip_status", "booking_proposals", ["trip_id", "status"])

    op.create_table(
        "booking_authorizations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("booking_proposal_id", UUID(as_uuid=True), sa.ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("proposal_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("authorized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_authorization_ref", sa.String(255), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending','authorized','consumed','rejected','expired','revoked')", name="ck_booking_authorizations_status"),
        sa.UniqueConstraint("booking_proposal_id", "idempotency_key", name="uq_booking_auth_idempotency"),
    )
    op.create_index("ix_booking_auth_proposal_status", "booking_authorizations", ["booking_proposal_id", "status"])

    op.create_table(
        "booking_attempts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("booking_proposal_id", UUID(as_uuid=True), sa.ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("provider_idempotency_key", sa.String(128), nullable=True),
        sa.Column("internal_idempotency_key", sa.String(128), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("execution_status", sa.String(32), nullable=False, server_default="created"),
        sa.Column("provider_reference", sa.String(255), nullable=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("error_classification", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("attempt_number >= 1", name="ck_booking_attempts_num"),
        sa.CheckConstraint("execution_status IN ('created','submitted','processing','confirmed','failed','uncertain_timeout','reconciliation_required')", name="ck_booking_attempts_status"),
        sa.UniqueConstraint("booking_proposal_id", "internal_idempotency_key", name="uq_booking_attempts_idempotency"),
    )
    op.create_index("ix_booking_attempts_proposal_status", "booking_attempts", ["booking_proposal_id", "execution_status"])

    op.create_table(
        "booking_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("booking_proposal_id", UUID(as_uuid=True), sa.ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider_reference", sa.String(255), nullable=False),
        sa.Column("booking_status", sa.String(32), nullable=False, server_default="confirmed"),
        sa.Column("confirmation_details", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("provider_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_status", sa.String(32), nullable=False, server_default="none"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("booking_proposal_id", name="uq_booking_records_proposal"),
    )
    op.create_index("ix_booking_records_provider_ref", "booking_records", ["provider_reference"])

    op.create_table(
        "payment_attempts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("booking_proposal_id", UUID(as_uuid=True), sa.ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("booking_attempt_id", UUID(as_uuid=True), sa.ForeignKey("booking_attempts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("payment_provider", sa.String(64), nullable=False),
        sa.Column("provider_payment_ref", sa.String(255), nullable=True),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("payment_status", sa.String(32), nullable=False, server_default="created"),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("provider_response_metadata", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount_paise >= 0", name="ck_payment_attempts_amount"),
        sa.CheckConstraint("payment_status IN ('created','pending','authorized','captured','failed','uncertain','refund_pending','partially_refunded','refunded')", name="ck_payment_attempts_status"),
        sa.UniqueConstraint("booking_proposal_id", "idempotency_key", name="uq_payment_attempts_idempotency"),
    )
    op.create_index("ix_payment_attempts_proposal", "payment_attempts", ["booking_proposal_id"])

    op.create_table(
        "refund_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("payment_attempt_id", UUID(as_uuid=True), sa.ForeignKey("payment_attempts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider_refund_ref", sa.String(255), nullable=True),
        sa.Column("refund_amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("refund_status", sa.String(24), nullable=False, server_default="requested"),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("refund_amount_paise >= 0", name="ck_refund_records_amount"),
        sa.CheckConstraint("refund_status IN ('requested','processing','succeeded','failed','uncertain')", name="ck_refund_records_status"),
        sa.UniqueConstraint("payment_attempt_id", "idempotency_key", name="uq_refund_records_idempotency"),
    )

    op.create_table(
        "provider_webhook_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("provider_event_id", sa.String(255), nullable=False),
        sa.Column("event_type", sa.String(128), nullable=False),
        sa.Column("signature_verification_status", sa.String(24), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("processing_status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("sanitized_metadata", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("provider", "provider_event_id", name="uq_provider_webhook_event"),
    )
    op.create_index("ix_provider_webhook_events_status", "provider_webhook_events", ["processing_status"])

    op.create_table(
        "booking_outbox_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("booking_proposal_id", UUID(as_uuid=True), sa.ForeignKey("booking_proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("payload", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error_code", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending','processing','completed','failed','manual_reconciliation')", name="ck_booking_outbox_status"),
        sa.UniqueConstraint("event_type", "idempotency_key", name="uq_booking_outbox_idempotency"),
    )
    op.create_index("ix_booking_outbox_status_created", "booking_outbox_events", ["status", "created_at"])

    op.create_table(
        "booking_audit_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("trip_id", UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", UUID(as_uuid=True), nullable=False),
        sa.Column("actor", sa.String(128), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("metadata_json", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_booking_audit_events_trip_created", "booking_audit_events", ["trip_id", "created_at"])


def downgrade() -> None:
    op.drop_table("booking_audit_events")
    op.drop_table("booking_outbox_events")
    op.drop_table("provider_webhook_events")
    op.drop_table("refund_records")
    op.drop_table("payment_attempts")
    op.drop_table("booking_records")
    op.drop_table("booking_attempts")
    op.drop_table("booking_authorizations")
    op.drop_table("booking_proposals")
