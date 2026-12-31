"""SQLAlchemy models for GENIE — CHITRAGUPT live sessions and tool audit logs."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ChitraguptSession(Base):
    __tablename__ = "chitragupt_sessions"
    __table_args__ = (
        Index("ix_chitragupt_sessions_trip_id", "trip_id"),
        Index("ix_chitragupt_sessions_status", "status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    trip_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trips.id", ondelete="SET NULL"),
        nullable=True,
    )
    owner_profile_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    conversation_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="SET NULL"),
        nullable=True,
    )
    interaction_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    model: Mapped[str] = mapped_column(String(64), nullable=False, default="gemini-live-1")
    voice: Mapped[str] = mapped_column(String(64), nullable=False, default="Fola")
    language_code: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    current_page: Mapped[str] = mapped_column(String(255), nullable=False, default="/")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    session_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    conversation_turns_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    plan_draft_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    client_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ChitraguptToolAuditLog(Base):
    __tablename__ = "chitragupt_tool_audit_logs"
    __table_args__ = (
        Index("ix_chitragupt_audit_session_id", "session_id"),
        Index("ix_chitragupt_audit_trip_id", "trip_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("chitragupt_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    trip_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trips.id", ondelete="SET NULL"),
        nullable=True,
    )
    tool_name: Mapped[str] = mapped_column(String(80), nullable=False)
    tool_call_id: Mapped[str] = mapped_column(String(128), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    arguments_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confirmation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_required"
    )
    confirmation_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
