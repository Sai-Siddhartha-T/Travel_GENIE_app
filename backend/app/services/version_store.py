"""Immutable itinerary-version persistence.

The JSONB proposal is the canonical content used for hashing; the normalized
``planned_visits`` rows mirror it for later querying and optimization.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.planned_visit import PlannedVisit
from app.schemas.itinerary import ItineraryProposal
from app.services.opening_windows import INDIA_TZ


class ImmutableVersionError(RuntimeError):
    """Raised when an existing version would be overwritten with new content."""


async def store_itinerary_version(
    session: AsyncSession, proposal: dict, digest: str
) -> None:
    """Persist a new immutable version, or verify an identical replay.

    The caller owns the transaction. A version that already exists with a
    different hash is never overwritten.
    """
    parsed = ItineraryProposal.model_validate(proposal)
    existing = await session.get(
        ItineraryVersion, (parsed.workflow_id, parsed.itinerary_version)
    )
    if existing is not None:
        if existing.content_hash != digest:
            raise ImmutableVersionError(
                f"Itinerary version {parsed.itinerary_version} already exists with "
                "different content; versions are immutable"
            )
        return

    session.add(
        ItineraryVersion(
            workflow_id=parsed.workflow_id,
            version=parsed.itinerary_version,
            content_hash=digest,
            proposal=proposal,
        )
    )
    for visit in parsed.visits:
        if visit.arrival is not None:
            local_arrival = (
                visit.arrival.replace(tzinfo=INDIA_TZ)
                if visit.arrival.tzinfo is None
                else visit.arrival.astimezone(INDIA_TZ)
            )
            start_time = local_arrival.time()
        else:
            start_time = None
        session.add(
            PlannedVisit(
                workflow_id=parsed.workflow_id,
                version=parsed.itinerary_version,
                day=visit.day,
                place_id=visit.place_id,
                start_time=start_time,
                duration_minutes=visit.visit_minutes,
                estimated_cost=visit.estimated_cost,
            )
        )
