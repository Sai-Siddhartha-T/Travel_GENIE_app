"""0006 durable workflow registry and recovery metadata

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    orphaned_trips = connection.scalar(
        sa.text(
            """
            SELECT count(*)
            FROM trips AS t
            WHERE NOT EXISTS (
                SELECT 1
                FROM workflow_runs AS w
                WHERE w.workflow_id = t.workflow_id
                  AND w.trip_id = t.id
            )
            """
        )
    )
    orphaned_workflows = connection.scalar(
        sa.text(
            """
            SELECT count(*)
            FROM workflow_runs AS w
            WHERE NOT EXISTS (
                SELECT 1
                FROM trips AS t
                WHERE t.id = w.trip_id
                  AND t.workflow_id = w.workflow_id
            )
            """
        )
    )
    if orphaned_trips or orphaned_workflows:
        raise RuntimeError(
            "Cannot add the trip/workflow foreign key: "
            f"{orphaned_trips} unmatched trips and "
            f"{orphaned_workflows} unmatched workflow runs require reconciliation"
        )

    op.create_foreign_key(
        "fk_trips_workflow_id",
        "trips",
        "workflow_runs",
        ["workflow_id"],
        ["workflow_id"],
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "workflow_registry",
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("trip_id", sa.Uuid(), nullable=True),
        sa.Column("checkpoint_thread_id", sa.String(length=128), nullable=False),
        sa.Column("lifecycle_status", sa.String(length=64), nullable=False),
        sa.Column("recovery_status", sa.String(length=16), nullable=False),
        sa.Column("initial_state", JSONB(), nullable=False),
        sa.Column(
            "recovery_metadata",
            JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("execution_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_reconciled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"],
            ["trips.id"],
            name="fk_workflow_registry_trip_id",
        ),
        sa.PrimaryKeyConstraint("workflow_id"),
        sa.UniqueConstraint("trip_id", name="uq_workflow_registry_trip_id"),
        sa.CheckConstraint(
            "recovery_status IN ('pending', 'healthy', 'error')",
            name="ck_workflow_registry_recovery_status",
        ),
    )
    op.create_index(
        "ix_workflow_registry_recovery_lifecycle",
        "workflow_registry",
        ["recovery_status", "lifecycle_status"],
    )

    op.execute(
        """
        INSERT INTO workflow_registry (
            workflow_id,
            trip_id,
            checkpoint_thread_id,
            lifecycle_status,
            recovery_status,
            initial_state,
            recovery_metadata,
            execution_started_at,
            created_at,
            updated_at
        )
        SELECT
            w.workflow_id,
            t.id,
            w.workflow_id::text,
            w.status,
            CASE
                WHEN w.status IN ('created', 'research_completed', 'awaiting_review')
                    OR EXISTS (
                        SELECT 1 FROM human_decisions AS d
                        WHERE d.workflow_id = w.workflow_id
                          AND d.resume_status = 'pending'
                    )
                THEN 'pending'
                ELSE 'healthy'
            END,
            jsonb_build_object(
                'workflow_id', w.workflow_id::text,
                'trip_id', t.id::text,
                'access_token_hash', t.access_token_hash,
                'request', jsonb_build_object(
                    'origin', t.origin,
                    'destination', t.destination,
                    'departure_date', t.departure_date::text,
                    'return_date', t.return_date::text,
                    'travellers', t.travellers,
                    'interests', t.interests,
                    'budget', t.budget,
                    'currency', t.currency
                ),
                'workflow_status', 'received',
                'approval_status', 'pending',
                'itinerary_version', 0,
                'feedback', '[]'::jsonb
            ),
            jsonb_build_object('source', 'migration_backfill'),
            w.created_at,
            w.created_at,
            w.updated_at
        FROM workflow_runs AS w
        JOIN trips AS t
          ON t.id = w.trip_id
         AND t.workflow_id = w.workflow_id
        """
    )

    op.add_column(
        "human_decisions",
        sa.Column("resume_attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "human_decisions",
        sa.Column("last_resume_attempt_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "human_decisions",
        sa.Column("resume_error_code", sa.Text(), nullable=True),
    )
    op.create_check_constraint(
        "ck_human_decisions_resume_status",
        "human_decisions",
        "resume_status IN ('pending', 'resumed', 'error')",
    )
    op.create_check_constraint(
        "ck_human_decisions_resume_attempts",
        "human_decisions",
        "resume_attempts >= 0",
    )
    op.drop_index("ix_human_decisions_resume_status", table_name="human_decisions")
    op.create_index(
        "ix_human_decisions_resume_status_decided_at",
        "human_decisions",
        ["resume_status", "decided_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_human_decisions_resume_status_decided_at",
        table_name="human_decisions",
    )
    op.create_index(
        "ix_human_decisions_resume_status",
        "human_decisions",
        ["resume_status"],
    )
    op.drop_constraint(
        "ck_human_decisions_resume_attempts",
        "human_decisions",
        type_="check",
    )
    op.drop_constraint(
        "ck_human_decisions_resume_status",
        "human_decisions",
        type_="check",
    )
    op.drop_column("human_decisions", "resume_error_code")
    op.drop_column("human_decisions", "last_resume_attempt_at")
    op.drop_column("human_decisions", "resume_attempts")
    op.drop_index(
        "ix_workflow_registry_recovery_lifecycle",
        table_name="workflow_registry",
    )
    op.drop_table("workflow_registry")
    op.drop_constraint("fk_trips_workflow_id", "trips", type_="foreignkey")
