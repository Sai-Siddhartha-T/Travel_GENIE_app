"""Durable PendingModification SQLAlchemy model (Milestone 7.5.1)."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PendingModification(Base):
    """Authoritative persisted pending itinerary modification proposal."""

    __tablename__ = "pending_modifications"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    conversation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    workflow_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workflow_runs.workflow_id", ondelete="CASCADE"),
        nullable=False,
    )
    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trips.id", ondelete="CASCADE"),
        nullable=False,
    )
    operations: Mapped[list] = mapped_column(JSONB, nullable=False)
    proposal_summary: Mapped[str] = mapped_column(Text, nullable=False)
    itinerary_version: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    result_itinerary_version: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    result_content_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'cancelled', 'stale', 'expired', 'executed', 'failed')",
            name="ck_pending_modifications_status",
        ),
        CheckConstraint(
            "itinerary_version >= 1",
            name="ck_pending_modifications_version",
        ),
        UniqueConstraint(
            "conversation_id",
            "idempotency_key",
            name="uq_pending_modifications_conv_idempotency",
        ),
        Index(
            "ix_pending_modifications_conv_status_created",
            "conversation_id",
            "status",
            "created_at",
        ),
        Index(
            "ix_pending_modifications_workflow_status",
            "workflow_id",
            "status",
        ),
    )
