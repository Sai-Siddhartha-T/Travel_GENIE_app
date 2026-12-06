"""2026-12-04_0001_initial_schema

Initial Travel-Genie production persistence schema.

Revision ID: 0001
Revises:
Create Date: 2026-12-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "trips",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("origin", sa.String(length=255), nullable=False),
        sa.Column("destination", sa.String(length=255), nullable=False),
        sa.Column("departure_date", sa.Date(), nullable=False),
        sa.Column("return_date", sa.Date(), nullable=False),
        sa.Column("travellers", sa.Integer(), nullable=False),
        sa.Column("interests", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("budget", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_trips_user_id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "workflow_runs",
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("trip_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("itinerary_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("proposal", JSONB(), nullable=True),
        sa.Column("final_itinerary", JSONB(), nullable=True),
        sa.Column("approval_status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("human_feedback", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"], name="fk_workflow_runs_trip_id"),
        sa.PrimaryKeyConstraint("workflow_id"),
    )
    op.create_table(
        "itinerary_versions",
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("proposal", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflow_runs.workflow_id"], name="fk_itinerary_versions_workflow", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("workflow_id", "version"),
    )
    op.create_table(
        "trip_attractions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("destination", sa.String(length=255), nullable=False),
        sa.Column("place_id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("category", sa.String(length=128), nullable=False),
        sa.Column("opening_status", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflow_runs.workflow_id"], name="fk_trip_attractions_workflow", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "planned_visits",
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("place_id", sa.String(length=128), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("estimated_cost", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.ForeignKeyConstraint(["workflow_id", "version"], ["itinerary_versions.workflow_id", "itinerary_versions.version"], name="fk_planned_visits_version", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("workflow_id", "version", "day", "place_id"),
    )
    op.create_table(
        "human_decisions",
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("itinerary_version", sa.Integer(), nullable=False),
        sa.Column("decision", JSONB(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflow_runs.workflow_id"], name="fk_human_decisions_workflow", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("workflow_id", "itinerary_version"),
    )
    op.create_table(
        "agent_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("node", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("input", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("output", JSONB(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("model", sa.String(length=255), nullable=True),
        sa.Column("request_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workflow_id"], ["workflow_runs.workflow_id"], name="fk_agent_executions_workflow", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index("ix_trips_user_id_created_at", "trips", ["user_id", "created_at"], unique=False)
    op.create_index("ix_workflow_runs_trip_id", "workflow_runs", ["trip_id"], unique=False)
    op.create_index("ix_itinerary_versions_workflow_version", "itinerary_versions", ["workflow_id", "version"], unique=False)
    op.create_index("ix_human_decisions_workflow_version", "human_decisions", ["workflow_id", "itinerary_version"], unique=False)
    op.create_index("ix_trip_attractions_workflow", "trip_attractions", ["workflow_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_trip_attractions_workflow", table_name="trip_attractions")
    op.drop_index("ix_human_decisions_workflow_version", table_name="human_decisions")
    op.drop_index("ix_itinerary_versions_workflow_version", table_name="itinerary_versions")
    op.drop_index("ix_workflow_runs_trip_id", table_name="workflow_runs")
    op.drop_index("ix_trips_user_id_created_at", table_name="trips")
    op.drop_table("agent_executions")
    op.drop_table("human_decisions")
    op.drop_table("planned_visits")
    op.drop_table("trip_attractions")
    op.drop_table("itinerary_versions")
    op.drop_table("workflow_runs")
    op.drop_table("trips")
    op.drop_table("users")
