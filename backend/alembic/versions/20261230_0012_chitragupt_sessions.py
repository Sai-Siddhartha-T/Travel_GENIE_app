"""0012 chitragupt live sessions and tool audit logs

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-30

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chitragupt_sessions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "trip_id",
            UUID(as_uuid=True),
            sa.ForeignKey("trips.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "conversation_id",
            UUID(as_uuid=True),
            sa.ForeignKey("conversations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("interaction_id", sa.String(255), nullable=True),
        sa.Column("model", sa.String(64), nullable=False, server_default="gemini-live-1"),
        sa.Column("voice", sa.String(64), nullable=False, server_default="Fola"),
        sa.Column("language_code", sa.String(16), nullable=False, server_default="en"),
        sa.Column("current_page", sa.String(255), nullable=False, server_default="/"),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("session_token_hash", sa.String(64), nullable=False),
        sa.Column("client_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_chitragupt_sessions_trip_id", "chitragupt_sessions", ["trip_id"])
    op.create_index("ix_chitragupt_sessions_status", "chitragupt_sessions", ["status"])

    op.create_table(
        "chitragupt_tool_audit_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "session_id",
            UUID(as_uuid=True),
            sa.ForeignKey("chitragupt_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "trip_id",
            UUID(as_uuid=True),
            sa.ForeignKey("trips.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("tool_name", sa.String(80), nullable=False),
        sa.Column("tool_call_id", sa.String(128), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=True),
        sa.Column("arguments_json", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("requires_confirmation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "confirmation_status",
            sa.String(32),
            nullable=False,
            server_default="not_required",
        ),
        sa.Column("confirmation_token_hash", sa.String(64), nullable=True),
        sa.Column("execution_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("result_summary", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    op.create_index("ix_chitragupt_audit_session_id", "chitragupt_tool_audit_logs", ["session_id"])
    op.create_index("ix_chitragupt_audit_trip_id", "chitragupt_tool_audit_logs", ["trip_id"])


def downgrade() -> None:
    op.drop_index("ix_chitragupt_audit_trip_id", table_name="chitragupt_tool_audit_logs")
    op.drop_index("ix_chitragupt_audit_session_id", table_name="chitragupt_tool_audit_logs")
    op.drop_table("chitragupt_tool_audit_logs")
    op.drop_index("ix_chitragupt_sessions_status", table_name="chitragupt_sessions")
    op.drop_index("ix_chitragupt_sessions_trip_id", table_name="chitragupt_sessions")
    op.drop_table("chitragupt_sessions")
