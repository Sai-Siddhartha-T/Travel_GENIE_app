"""Trip attraction persistence model."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TripAttraction(Base):
    """Discovered attraction evidence for a workflow."""

    __tablename__ = "trip_attractions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    workflow_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "workflow_runs.workflow_id",
            name="fk_trip_attractions_workflow",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    place_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False)
    opening_status: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    workflow_run: Mapped["WorkflowRun"] = relationship(back_populates="attractions")

    __table_args__ = (
        UniqueConstraint("workflow_id", "place_id", name="uq_trip_attractions_workflow_place"),
        Index("ix_trip_attractions_workflow", "workflow_id"),
    )
