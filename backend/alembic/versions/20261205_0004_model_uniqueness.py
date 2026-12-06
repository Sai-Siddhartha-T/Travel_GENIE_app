"""0004 enforce model-declared uniqueness

The ORM models declare unique keys that were missing from the initial schema.
Add them explicitly and remove the redundant non-unique trip index.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint("uq_users_email", "users", ["email"])
    op.create_unique_constraint("uq_trips_workflow_id", "trips", ["workflow_id"])
    op.create_unique_constraint(
        "uq_workflow_runs_trip_id", "workflow_runs", ["trip_id"]
    )
    # The unique constraint above provides the lookup index.
    op.drop_index("ix_workflow_runs_trip_id", table_name="workflow_runs")


def downgrade() -> None:
    op.create_index(
        "ix_workflow_runs_trip_id", "workflow_runs", ["trip_id"], unique=False
    )
    op.drop_constraint(
        "uq_workflow_runs_trip_id", "workflow_runs", type_="unique"
    )
    op.drop_constraint("uq_trips_workflow_id", "trips", type_="unique")
    op.drop_constraint("uq_users_email", "users", type_="unique")
