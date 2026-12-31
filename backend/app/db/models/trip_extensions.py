"""Extended trip persistence models: Multi-Destination, Progress & Live Replanning."""

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TripDestination(Base):
    """Ordered destination stop inside a single- or multi-destination trip."""

    __tablename__ = "trip_destinations"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    trip_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False)
    destination_id: Mapped[str] = mapped_column(String(80), nullable=False)
    destination_name: Mapped[str] = mapped_column(String(255), nullable=False)
    arrival_date: Mapped[date] = mapped_column(Date, nullable=False)
    departure_date: Mapped[date] = mapped_column(Date, nullable=False)
    stay_days: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    transport_from_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    transport_mode_in: Mapped[str | None] = mapped_column(String(32), nullable=True)
    transport_summary_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    hotel_summary_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    local_schedule_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="upcoming")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        UniqueConstraint("trip_id", "sequence_order", name="uq_trip_destinations_order"),
        CheckConstraint(
            "status IN ('upcoming','active','completed','skipped','cancelled')",
            name="ck_trip_destinations_status",
        ),
        CheckConstraint("sequence_order >= 0", name="ck_trip_destinations_seq_nonneg"),
        CheckConstraint("stay_days >= 1", name="ck_trip_destinations_days_pos"),
        Index("ix_trip_destinations_trip_seq", "trip_id", "sequence_order"),
    )


class TripProgress(Base):
    """Authoritative active-trip progress state."""

    __tablename__ = "trip_progress"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    trip_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_STARTED")
    current_day: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_destination_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_known_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_known_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_approved_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        CheckConstraint(
            "status IN ('NOT_STARTED','IN_PROGRESS','COMPLETED','SKIPPED','CANCELLED','RESCHEDULED')",
            name="ck_trip_progress_status",
        ),
        CheckConstraint("current_day >= 1", name="ck_trip_progress_day_pos"),
    )


class ActivityProgress(Base):
    """Per-activity execution status and manual pin state."""

    __tablename__ = "activity_progress"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    trip_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    itinerary_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    visit_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    place_id: Mapped[str] = mapped_column(String(128), nullable=False)
    place_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_STARTED")
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        UniqueConstraint("trip_id", "itinerary_version", "day", "place_id", name="uq_activity_progress_key"),
        CheckConstraint(
            "status IN ('NOT_STARTED','IN_PROGRESS','COMPLETED','SKIPPED','CANCELLED','RESCHEDULED')",
            name="ck_activity_progress_status",
        ),
        Index("ix_activity_progress_trip_ver_day", "trip_id", "itinerary_version", "day"),
    )


class ReplanningRequest(Base):
    """Draft or applied active-trip replanning request with diff & booking conflict checks."""

    __tablename__ = "replanning_requests"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    trip_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    base_version: Mapped[int] = mapped_column(Integer, nullable=False)
    proposed_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scope: Mapped[str] = mapped_column(String(40), nullable=False)
    target_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    constraints_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    proposed_proposal_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    diff_summary_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    booking_conflicts_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="awaiting_approval")
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "scope IN ('remaining_days','selected_day','remaining_destinations','extend_trip','shorten_trip','restore_version')",
            name="ck_replanning_requests_scope",
        ),
        CheckConstraint(
            "status IN ('draft','awaiting_approval','approved','rejected','failed')",
            name="ck_replanning_requests_status",
        ),
        UniqueConstraint("trip_id", "idempotency_key", name="uq_replanning_req_idempotency"),
        Index("ix_replanning_requests_trip_created", "trip_id", "created_at"),
    )


class ReplanningChange(Base):
    """Granular auditable change item belonging to a ReplanningRequest."""

    __tablename__ = "replanning_changes"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    replanning_request_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("replanning_requests.id", ondelete="CASCADE"), nullable=False
    )
    change_type: Mapped[str] = mapped_column(String(32), nullable=False)
    day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    destination_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    place_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    before_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    requires_booking_auth: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    __table_args__ = (
        CheckConstraint(
            "change_type IN ('added','removed','rescheduled','leg_updated','hotel_impact','budget_updated')",
            name="ck_replanning_changes_type",
        ),
        Index("ix_replanning_changes_req", "replanning_request_id"),
    )
