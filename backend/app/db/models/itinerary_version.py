"""Itinerary version persistence model."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import DateTime, ForeignKeyConstraint, Index, Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ItineraryVersion(Base):
    """Immutable itinerary proposal version produced for a workflow."""

    __tablename__ = "itinerary_versions"

    workflow_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    proposal: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        ForeignKeyConstraint(
            ["workflow_id"],
            ["workflow_runs.workflow_id"],
            name="fk_itinerary_versions_workflow",
            ondelete="CASCADE",
        ),
        Index("ix_itinerary_versions_workflow_version", "workflow_id", "version"),
    )

    workflow_run: Mapped["WorkflowRun"] = relationship(back_populates="versions")
    planned_visits: Mapped[list["PlannedVisit"]] = relationship(back_populates="itinerary_version")
