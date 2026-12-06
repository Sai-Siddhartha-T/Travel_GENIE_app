"""Planned visit persistence model."""

from datetime import time
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Integer, Numeric, String, Time, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PlannedVisit(Base):
    """Immutable planned visit within an itinerary version."""

    __tablename__ = "planned_visits"

    workflow_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    day: Mapped[int] = mapped_column(Integer, primary_key=True)
    place_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=True)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["workflow_id", "version"],
            ["itinerary_versions.workflow_id", "itinerary_versions.version"],
            name="fk_planned_visits_version",
            ondelete="CASCADE",
        ),
    )

    itinerary_version: Mapped["ItineraryVersion"] = relationship(back_populates="planned_visits")
