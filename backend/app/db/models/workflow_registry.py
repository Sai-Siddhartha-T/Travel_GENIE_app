"""Durable registry for workflows before LangGraph execution starts."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WorkflowRegistry(Base):
    """Pre-execution workflow identity and recovery state."""

    __tablename__ = "workflow_registry"

    workflow_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    trip_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("trips.id", name="fk_workflow_registry_trip_id"),
        nullable=True,
    )
    checkpoint_thread_id: Mapped[str] = mapped_column(String(128), nullable=False)
    lifecycle_status: Mapped[str] = mapped_column(String(64), nullable=False)
    recovery_status: Mapped[str] = mapped_column(String(16), nullable=False)
    initial_state: Mapped[dict] = mapped_column(JSONB, nullable=False)
    recovery_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    execution_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_reconciled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        UniqueConstraint("trip_id", name="uq_workflow_registry_trip_id"),
        Index(
            "ix_workflow_registry_recovery_lifecycle",
            "recovery_status",
            "lifecycle_status",
        ),
    )
