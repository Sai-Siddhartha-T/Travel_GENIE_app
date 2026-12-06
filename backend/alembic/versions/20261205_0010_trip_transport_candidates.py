"""0010 trip_transport_candidates table

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "trip_transport_candidates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "trip_id",
            UUID(as_uuid=True),
            sa.ForeignKey("trips.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workflow_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workflow_runs.workflow_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=False),
        sa.Column(
            "status", sa.String(length=24), nullable=False, server_default="discovered"
        ),
        sa.Column("payload", JSONB(), nullable=False),
        sa.Column("transfer_estimate", JSONB(), nullable=True),
        sa.Column(
            "provenance", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "mode IN ('flight', 'train', 'bus')",
            name="ck_trip_transport_candidates_mode",
        ),
        sa.CheckConstraint(
            "status IN ('discovered', 'compared', 'recommended', 'selected', 'rejected', 'expired')",
            name="ck_trip_transport_candidates_status",
        ),
        sa.UniqueConstraint(
            "trip_id",
            "mode",
            "external_id",
            name="uq_trip_transport_candidates_ext",
        ),
    )
    op.create_index(
        "ix_trip_transport_candidates_trip_mode",
        "trip_transport_candidates",
        ["trip_id", "mode"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_trip_transport_candidates_trip_mode",
        table_name="trip_transport_candidates",
    )
    op.drop_table("trip_transport_candidates")
