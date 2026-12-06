"""Workflow run persistence model."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class WorkflowRun(Base):
    """LangGraph-owned workflow execution state."""

    __tablename__ = "workflow_runs"

    workflow_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    trip_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("trips.id", name="fk_workflow_runs_trip_id"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    itinerary_version: Mapped[int] = mapped_column(nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=True)
    proposal: Mapped[dict] = mapped_column(JSONB, nullable=True)
    final_itinerary: Mapped[dict] = mapped_column(JSONB, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    human_feedback: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    trip: Mapped["Trip"] = relationship("Trip", foreign_keys=[trip_id])
    versions: Mapped[list["ItineraryVersion"]] = relationship(back_populates="workflow_run")
    human_decisions: Mapped[list["HumanDecision"]] = relationship(back_populates="workflow_run")
    agent_executions: Mapped[list["AgentExecution"]] = relationship(back_populates="workflow_run")
    attractions: Mapped[list["TripAttraction"]] = relationship(back_populates="workflow_run")

    __table_args__ = (
        UniqueConstraint("trip_id", name="uq_workflow_runs_trip_id"),
    )
