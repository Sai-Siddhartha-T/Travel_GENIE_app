"""Trip persistence model."""

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Trip(Base):
    """Authoritative trip record owned by the LangGraph workflow."""

    __tablename__ = "trips"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_trips_user_id"),
        nullable=False,
    )
    owner_profile_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    workflow_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "workflow_runs.workflow_id",
            name="fk_trips_workflow_id",
            use_alter=True,
            deferrable=True,
            initially="DEFERRED",
        ),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    trip_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="city_to_city")
    origin: Mapped[str | None] = mapped_column(String(255), nullable=True)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    current_itinerary_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_approved_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    departure_date: Mapped[date] = mapped_column(Date, nullable=False)
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    travellers: Mapped[int] = mapped_column(Integer, nullable=False)
    interests: Mapped[dict] = mapped_column(JSONB, nullable=False, default=list)
    budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    # SHA-256 of the guest access token returned once at creation. Nullable for
    # legacy/internal trips created before guest access was introduced.
    access_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    user: Mapped["User"] = relationship(back_populates="trips")
    workflow_run: Mapped["WorkflowRun"] = relationship(
        "WorkflowRun",
        primaryjoin="Trip.workflow_id == WorkflowRun.workflow_id",
        foreign_keys="Trip.workflow_id",
        uselist=False,
    )

    __table_args__ = (
        UniqueConstraint("workflow_id", name="uq_trips_workflow_id"),
        UniqueConstraint("access_token_hash", name="uq_trips_access_token_hash"),
        Index("ix_trips_user_id_created_at", "user_id", "created_at"),
    )
