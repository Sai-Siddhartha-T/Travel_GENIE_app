"""0003 operational indexes

Adds indexes used by crash recovery, readiness diagnostics and per-workflow
execution lookups.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_agent_executions_workflow_id", "agent_executions", ["workflow_id"]
    )
    op.create_index(
        "ix_human_decisions_resume_status", "human_decisions", ["resume_status"]
    )
    op.create_index("ix_workflow_runs_status", "workflow_runs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_workflow_runs_status", table_name="workflow_runs")
    op.drop_index("ix_human_decisions_resume_status", table_name="human_decisions")
    op.drop_index("ix_agent_executions_workflow_id", table_name="agent_executions")
