"""0013 chitragupt persistent semantic memory and behavior events

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-30

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chitragupt_user_memories",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("profile_id", sa.String(80), nullable=False, server_default="default"),
        sa.Column(
            "trip_id",
            UUID(as_uuid=True),
            sa.ForeignKey("trips.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("memory_type", sa.String(40), nullable=False, server_default="preference"),
        sa.Column("memory_key", sa.String(120), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.9"),
        sa.Column("embedding_vec", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("source", sa.String(24), nullable=False, server_default="text"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    op.create_index("ix_cg_memories_profile_type", "chitragupt_user_memories", ["profile_id", "memory_type"])
    op.create_unique_constraint(
        "uq_cg_memories_profile_key",
        "chitragupt_user_memories",
        ["profile_id", "memory_key"],
    )

    op.create_table(
        "chitragupt_behavior_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("profile_id", sa.String(80), nullable=False, server_default="default"),
        sa.Column(
            "session_id",
            UUID(as_uuid=True),
            sa.ForeignKey("chitragupt_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "trip_id",
            UUID(as_uuid=True),
            sa.ForeignKey("trips.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("emotion_label", sa.String(32), nullable=True),
        sa.Column("urgency_level", sa.String(16), nullable=True),
        sa.Column("payload_json", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    op.create_index("ix_cg_behavior_profile_created", "chitragupt_behavior_events", ["profile_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_cg_behavior_profile_created", table_name="chitragupt_behavior_events")
    op.drop_table("chitragupt_behavior_events")
    op.drop_constraint("uq_cg_memories_profile_key", "chitragupt_user_memories", type_="unique")
    op.drop_index("ix_cg_memories_profile_type", table_name="chitragupt_user_memories")
    op.drop_table("chitragupt_user_memories")
