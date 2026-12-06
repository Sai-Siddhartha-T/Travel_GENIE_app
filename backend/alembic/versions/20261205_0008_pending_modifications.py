"""0008 durable pending_modifications table

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pending_modifications",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "conversation_id",
            UUID(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workflow_runs.workflow_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "trip_id",
            UUID(as_uuid=True),
            sa.ForeignKey("trips.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("operations", JSONB(), nullable=False),
        sa.Column("proposal_summary", sa.Text(), nullable=False),
        sa.Column("itinerary_version", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "status", sa.String(length=24), nullable=False, server_default="pending"
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_itinerary_version", sa.Integer(), nullable=True),
        sa.Column("result_content_hash", sa.String(length=64), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'confirmed', 'cancelled', 'stale', 'expired', 'executed', 'failed')",
            name="ck_pending_modifications_status",
        ),
        sa.CheckConstraint(
            "itinerary_version >= 1",
            name="ck_pending_modifications_version",
        ),
        sa.UniqueConstraint(
            "conversation_id",
            "idempotency_key",
            name="uq_pending_modifications_conv_idempotency",
        ),
    )
    op.create_index(
        "ix_pending_modifications_conv_status_created",
        "pending_modifications",
        ["conversation_id", "status", "created_at"],
    )
    op.create_index(
        "ix_pending_modifications_workflow_status",
        "pending_modifications",
        ["workflow_id", "status"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_pending_modifications_workflow_status",
        table_name="pending_modifications",
    )
    op.drop_index(
        "ix_pending_modifications_conv_status_created",
        table_name="pending_modifications",
    )
    op.drop_table("pending_modifications")
