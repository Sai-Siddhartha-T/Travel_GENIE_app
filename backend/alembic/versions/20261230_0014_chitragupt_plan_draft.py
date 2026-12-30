"""0014 chitragupt multi-turn conversation history and plan draft state

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-30

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "chitragupt_sessions",
        sa.Column(
            "conversation_turns_json",
            JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column(
        "chitragupt_sessions",
        sa.Column(
            "plan_draft_json",
            JSONB,
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("chitragupt_sessions", "plan_draft_json")
    op.drop_column("chitragupt_sessions", "conversation_turns_json")
