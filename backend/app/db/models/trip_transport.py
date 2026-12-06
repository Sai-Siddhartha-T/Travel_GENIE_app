"""Persisted intercity transport candidate SQLAlchemy model (Milestone 7.7)."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TripTransportCandidate(Base):
    """Persisted flight, train, or bus candidate bound to a trip."""

    __tablename__ = "trip_transport_candidates"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("trips.id", ondelete="CASCADE"),
        nullable=False,
    )
    workflow_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workflow_runs.workflow_id", ondelete="CASCADE"),
        nullable=False,
    )
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="discovered"
    )
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    transfer_estimate: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    provenance: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        CheckConstraint(
            "mode IN ('flight', 'train', 'bus')",
            name="ck_trip_transport_candidates_mode",
        ),
        CheckConstraint(
            "status IN ('discovered', 'compared', 'recommended', 'selected', 'rejected', 'expired')",
            name="ck_trip_transport_candidates_status",
        ),
        UniqueConstraint(
            "trip_id",
            "mode",
            "external_id",
            name="uq_trip_transport_candidates_ext",
        ),
        Index(
            "ix_trip_transport_candidates_trip_mode",
            "trip_id",
            "mode",
        ),
    )
