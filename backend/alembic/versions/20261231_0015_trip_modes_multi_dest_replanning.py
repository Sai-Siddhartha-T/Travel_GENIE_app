"""Add trip_mode, nullable origin, trip_destinations, trip_progress, activity_progress & replanning tables.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-31
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

_TRIPS_ID_FK = "trips.id"
_EMPTY_JSON_OBJ = "'{}'::jsonb"
_SQL_NOW = "now()"


def upgrade() -> None:
    op.add_column(
        "trips",
        sa.Column("trip_mode", sa.String(length=32), nullable=False, server_default="city_to_city"),
    )
    op.alter_column("trips", "origin", existing_type=sa.String(length=255), nullable=True)
    op.add_column(
        "trips",
        sa.Column("current_itinerary_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "trips",
        sa.Column("last_approved_version", sa.Integer(), nullable=True),
    )

    op.create_table(
        "trip_destinations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trip_id", sa.Uuid(), sa.ForeignKey(_TRIPS_ID_FK, ondelete="CASCADE"), nullable=False),
        sa.Column("sequence_order", sa.Integer(), nullable=False),
        sa.Column("destination_id", sa.String(length=80), nullable=False),
        sa.Column("destination_name", sa.String(length=255), nullable=False),
        sa.Column("arrival_date", sa.Date(), nullable=False),
        sa.Column("departure_date", sa.Date(), nullable=False),
        sa.Column("stay_days", sa.Integer(), nullable=False),
        sa.Column("allocated_budget", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("transport_from_name", sa.String(length=255), nullable=True),
        sa.Column("transport_mode_in", sa.String(length=32), nullable=True),
        sa.Column("transport_summary_json", postgresql.JSONB(), nullable=False, server_default=sa.text(_EMPTY_JSON_OBJ)),
        sa.Column("hotel_summary_json", postgresql.JSONB(), nullable=False, server_default=sa.text(_EMPTY_JSON_OBJ)),
        sa.Column("local_schedule_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="upcoming"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text(_SQL_NOW)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text(_SQL_NOW)),
        sa.UniqueConstraint("trip_id", "sequence_order", name="uq_trip_destinations_order"),
        sa.CheckConstraint(
            "status IN ('upcoming','active','completed','skipped','cancelled')",
            name="ck_trip_destinations_status",
        ),
        sa.CheckConstraint("sequence_order >= 0", name="ck_trip_destinations_seq_nonneg"),
        sa.CheckConstraint("stay_days >= 1", name="ck_trip_destinations_days_pos"),
    )
    op.create_index("ix_trip_destinations_trip_seq", "trip_destinations", ["trip_id", "sequence_order"])

    op.create_table(
        "trip_progress",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trip_id", sa.Uuid(), sa.ForeignKey(_TRIPS_ID_FK, ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="NOT_STARTED"),
        sa.Column("current_day", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("current_destination_id", sa.String(length=80), nullable=True),
        sa.Column("last_known_lat", sa.Float(), nullable=True),
        sa.Column("last_known_lng", sa.Float(), nullable=True),
        sa.Column("last_approved_version", sa.Integer(), nullable=True),
        sa.Column("current_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text(_SQL_NOW)),
        sa.CheckConstraint(
            "status IN ('NOT_STARTED','IN_PROGRESS','COMPLETED','SKIPPED','CANCELLED','RESCHEDULED')",
            name="ck_trip_progress_status",
        ),
        sa.CheckConstraint("current_day >= 1", name="ck_trip_progress_day_pos"),
    )

    op.create_table(
        "activity_progress",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trip_id", sa.Uuid(), sa.ForeignKey(_TRIPS_ID_FK, ondelete="CASCADE"), nullable=False),
        sa.Column("itinerary_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("place_id", sa.String(length=128), nullable=False),
        sa.Column("place_name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="NOT_STARTED"),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text(_SQL_NOW)),
        sa.UniqueConstraint("trip_id", "itinerary_version", "day", "place_id", name="uq_activity_progress_key"),
        sa.CheckConstraint(
            "status IN ('NOT_STARTED','IN_PROGRESS','COMPLETED','SKIPPED','CANCELLED','RESCHEDULED')",
            name="ck_activity_progress_status",
        ),
    )
    op.create_index("ix_activity_progress_trip_ver_day", "activity_progress", ["trip_id", "itinerary_version", "day"])

    op.create_table(
        "replanning_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trip_id", sa.Uuid(), sa.ForeignKey(_TRIPS_ID_FK, ondelete="CASCADE"), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("proposed_version", sa.Integer(), nullable=True),
        sa.Column("scope", sa.String(length=40), nullable=False),
        sa.Column("target_day", sa.Integer(), nullable=True),
        sa.Column("instruction", sa.Text(), nullable=False),
        sa.Column("constraints_json", postgresql.JSONB(), nullable=False, server_default=sa.text(_EMPTY_JSON_OBJ)),
        sa.Column("proposed_proposal_json", postgresql.JSONB(), nullable=False, server_default=sa.text(_EMPTY_JSON_OBJ)),
        sa.Column("diff_summary_json", postgresql.JSONB(), nullable=False, server_default=sa.text(_EMPTY_JSON_OBJ)),
        sa.Column("booking_conflicts_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="awaiting_approval"),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text(_SQL_NOW)),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("trip_id", "idempotency_key", name="uq_replanning_req_idempotency"),
        sa.CheckConstraint(
            "scope IN ('remaining_days','selected_day','remaining_destinations','extend_trip','shorten_trip','restore_version')",
            name="ck_replanning_requests_scope",
        ),
        sa.CheckConstraint(
            "status IN ('draft','awaiting_approval','approved','rejected','failed')",
            name="ck_replanning_requests_status",
        ),
    )
    op.create_index("ix_replanning_requests_trip_created", "replanning_requests", ["trip_id", "created_at"])

    op.create_table(
        "replanning_changes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("replanning_request_id", sa.Uuid(), sa.ForeignKey("replanning_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("change_type", sa.String(length=32), nullable=False),
        sa.Column("day", sa.Integer(), nullable=True),
        sa.Column("destination_id", sa.String(length=80), nullable=True),
        sa.Column("place_id", sa.String(length=128), nullable=True),
        sa.Column("before_json", postgresql.JSONB(), nullable=True),
        sa.Column("after_json", postgresql.JSONB(), nullable=True),
        sa.Column("requires_booking_auth", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.CheckConstraint(
            "change_type IN ('added','removed','rescheduled','leg_updated','hotel_impact','budget_updated')",
            name="ck_replanning_changes_type",
        ),
    )
    op.create_index("ix_replanning_changes_req", "replanning_changes", ["replanning_request_id"])


def downgrade() -> None:
    op.drop_table("replanning_changes")
    op.drop_table("replanning_requests")
    op.drop_table("activity_progress")
    op.drop_table("trip_progress")
    op.drop_table("trip_destinations")
    op.drop_column("trips", "last_approved_version")
    op.drop_column("trips", "current_itinerary_version")
    op.alter_column("trips", "origin", existing_type=sa.String(length=255), nullable=False)
    op.drop_column("trips", "trip_mode")
