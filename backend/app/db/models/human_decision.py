"""Human decision persistence model."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class HumanDecision(Base):
    """Append-only human approval / rejection / modification ledger entry."""

    __tablename__ = "human_decisions"

    workflow_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "workflow_runs.workflow_id",
            name="fk_human_decisions_workflow",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )
    itinerary_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    decision: Mapped[dict] = mapped_column(JSONB, nullable=False)
    resume_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    resume_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_resume_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resume_error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    workflow_run: Mapped["WorkflowRun"] = relationship(back_populates="human_decisions")

    __table_args__ = (
        CheckConstraint(
            "resume_status IN ('pending', 'resumed', 'error')",
            name="ck_human_decisions_resume_status",
        ),
        CheckConstraint(
            "resume_attempts >= 0",
            name="ck_human_decisions_resume_attempts",
        ),
        Index("ix_human_decisions_workflow_version", "workflow_id", "itinerary_version"),
        Index(
            "ix_human_decisions_resume_status_decided_at",
            "resume_status",
            "decided_at",
        ),
    )
