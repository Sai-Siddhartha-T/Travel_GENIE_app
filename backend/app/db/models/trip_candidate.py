"""Persisted hotel and restaurant discovery candidates (Milestone 7.6)."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TripHospitalityCandidate(Base):
    """Persisted hotel or restaurant candidate bound to a trip and workflow."""

    __tablename__ = "trip_hospitality_candidates"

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
    candidate_type: Mapped[str] = mapped_column(String(24), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="discovered"
    )
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    provenance: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        CheckConstraint(
            "candidate_type IN ('hotel', 'restaurant')",
            name="ck_trip_hospitality_candidates_type",
        ),
        CheckConstraint(
            "status IN ('discovered', 'compared', 'recommended', 'selected', 'rejected', 'expired')",
            name="ck_trip_hospitality_candidates_status",
        ),
        UniqueConstraint(
            "trip_id",
            "candidate_type",
            "external_id",
            name="uq_trip_hospitality_candidates_ext",
        ),
        Index(
            "ix_trip_hospitality_candidates_trip_type",
            "trip_id",
            "candidate_type",
        ),
    )
