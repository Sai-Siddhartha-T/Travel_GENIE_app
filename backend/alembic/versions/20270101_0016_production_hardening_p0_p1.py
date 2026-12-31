"""Add owner_profile_id tenant isolation, outbox lease columns, and stable visit_id.

Revision ID: 0016
Revises: 0015
Create Date: 2027-01-01
"""

from alembic import op
import sqlalchemy as sa

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chitragupt_sessions",
        sa.Column("owner_profile_id", sa.String(length=120), nullable=True),
    )
    op.create_index(
        "ix_chitragupt_sessions_owner_profile",
        "chitragupt_sessions",
        ["owner_profile_id"],
    )

    op.add_column(
        "trips",
        sa.Column("owner_profile_id", sa.String(length=120), nullable=True),
    )
    op.create_index(
        "ix_trips_owner_profile_id",
        "trips",
        ["owner_profile_id"],
    )

    op.add_column(
        "booking_outbox_events",
        sa.Column("lease_owner", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "booking_outbox_events",
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_booking_outbox_lease_expires",
        "booking_outbox_events",
        ["status", "lease_expires_at"],
    )

    op.add_column(
        "activity_progress",
        sa.Column("visit_id", sa.String(length=128), nullable=True),
    )
    op.create_index(
        "ix_activity_progress_visit_id",
        "activity_progress",
        ["trip_id", "visit_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_activity_progress_visit_id", table_name="activity_progress")
    op.drop_column("activity_progress", "visit_id")

    op.drop_index("ix_booking_outbox_lease_expires", table_name="booking_outbox_events")
    op.drop_column("booking_outbox_events", "lease_expires_at")
    op.drop_column("booking_outbox_events", "lease_owner")

    op.drop_index("ix_trips_owner_profile_id", table_name="trips")
    op.drop_column("trips", "owner_profile_id")

    op.drop_index("ix_chitragupt_sessions_owner_profile", table_name="chitragupt_sessions")
    op.drop_column("chitragupt_sessions", "owner_profile_id")
