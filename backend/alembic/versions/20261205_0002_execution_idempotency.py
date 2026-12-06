"""0002 execution idempotency and decision resume tracking

Adds durable idempotency keys for bounded AutoGen executions, uniqueness for
discovered attractions per workflow, and resume tracking for human decisions.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add the key as nullable first so existing rows can be backfilled safely.
    op.add_column(
        "agent_executions", sa.Column("execution_key", sa.String(length=160), nullable=True)
    )
    op.execute(
        """
        UPDATE agent_executions
        SET execution_key = workflow_id::text || ':' || COALESCE(node, 'legacy') || ':' || id::text
        WHERE execution_key IS NULL
        """
    )
    op.alter_column("agent_executions", "execution_key", nullable=False)
    op.add_column(
        "agent_executions",
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_unique_constraint(
        "uq_agent_executions_execution_key", "agent_executions", ["execution_key"]
    )
    op.create_unique_constraint(
        "uq_trip_attractions_workflow_place", "trip_attractions", ["workflow_id", "place_id"]
    )
    op.add_column(
        "human_decisions",
        sa.Column("resume_status", sa.String(length=16), server_default="pending", nullable=False),
    )
    op.add_column(
        "human_decisions",
        sa.Column("resumed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("human_decisions", "resumed_at")
    op.drop_column("human_decisions", "resume_status")
    op.drop_constraint("uq_trip_attractions_workflow_place", "trip_attractions", type_="unique")
    op.drop_constraint("uq_agent_executions_execution_key", "agent_executions", type_="unique")
    op.drop_column("agent_executions", "attempts")
    op.drop_column("agent_executions", "execution_key")
