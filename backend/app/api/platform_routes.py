"""FastAPI Routes for 50 Destinations, Within-City, Multi-Destination, Progress & Live Replanning."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.errors import AppError
from app.core.config import provider_readiness, settings
from app.data.destinations import (
    FIFTY_DESTINATIONS,
    resolve_destination,
    serialize_destination,
    validate_destination_registry,
)
from app.db.engine import async_session_factory
from app.db.models.trip import Trip
from app.schemas.planning import (
    ActivityProgressUpdateRequest,
    DestinationParitySummary,
    MultiDestinationTripCreateRequest,
    ReplanPreviewRequest,
    RestoreVersionRequest,
    TripProgressUpdateRequest,
    UpdateDestinationsRequest,
    WithinCityTripCreateRequest,
)
from app.services.trip_events import subscribe_trip_events
from app.services.trip_modes import (
    create_multi_destination_trip,
    create_within_city_trip,
    update_multi_destination_stops,
)
from app.services.trip_replanning import (
    approve_trip_replan,
    diff_itinerary_versions,
    get_trip_progress_snapshot,
    preview_trip_replan,
    reject_trip_replan,
    restore_itinerary_version,
    update_activity_progress,
    update_trip_progress,
)

platform_router = APIRouter()
ACCESS_TOKEN_HEADER = "X-Trip-Access-Token"


def _hash_access_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _require_trip_access(request: Request, trip: Trip) -> None:
    if trip.access_token_hash is None:
        raise AppError("trip_access_not_configured", "Trip access token is not configured", 403)
    supplied = request.headers.get(ACCESS_TOKEN_HEADER)
    if not supplied or not hmac.compare_digest(_hash_access_token(supplied), trip.access_token_hash):
        raise AppError("unauthorized", "Valid X-Trip-Access-Token required for this trip", 401)


@platform_router.get("/api/v1/destinations")
async def list_destinations(
    q: str | None = Query(default=None),
    region: str | None = Query(default=None),
) -> dict:
    items = [serialize_destination(d) for d in FIFTY_DESTINATIONS]
    if region:
        reg_low = region.strip().casefold()
        items = [d for d in items if d["region"].casefold() == reg_low]
    if q:
        ql = q.strip().casefold()
        items = [
            d
            for d in items
            if ql in d["name"].casefold()
            or ql in d["state"].casefold()
            or ql in d["id"].casefold()
            or any(ql in a.casefold() for a in d["aliases"])
        ]
    return {
        "count": len(items),
        "max_multi_destinations": settings.max_multi_destinations,
        "items": items,
    }


@platform_router.get("/api/v1/destinations/parity", response_model=DestinationParitySummary)
async def get_destination_parity() -> DestinationParitySummary:
    from pathlib import Path

    from app.db.catalog_seed_data import CITY_FOOD_CURATED, HOTEL_TIER_SPECS
    from app.tools.attraction_data import CITY_FAMOUS_ATTRACTIONS

    reg = validate_destination_registry()
    prov = provider_readiness()
    food_keys = {k.casefold() for k in CITY_FOOD_CURATED}
    attr_keys = {k.casefold() for k in CITY_FAMOUS_ATTRACTIONS}
    hero_root = Path(__file__).resolve().parents[3] / "frontend" / "src" / "assets" / "cities"
    has_gmaps = bool(prov.get("google_maps_api_key_configured"))
    has_serp = bool(prov.get("serpapi_api_key_configured"))
    has_ors = bool(prov.get("ors_api_key_configured"))
    has_catalog_hotels = bool(HOTEL_TIER_SPECS)

    dests = []
    counts = {
        "has_curated_landmarks": 0,
        "has_extended_attractions": 0,
        "has_curated_food_catalog": 0,
        "has_local_hero_image": 0,
        "supports_live_providers": 0,
        "attractions_live": 0,
        "attractions_curated": 0,
        "hotels_catalog": 0,
        "routing_live": 0,
        "routing_estimated": 0,
        "transport_catalog": 0,
        "transport_estimated": 0,
    }
    major_airport_hubs = {
        "pune", "hyderabad", "chennai", "goa", "kolkata", "bengaluru", "mumbai",
        "delhi", "ahmedabad", "jaipur", "kochi", "lucknow", "indore", "bhopal",
        "nagpur", "surat", "vadodara", "thiruvananthapuram", "kozhikode",
        "madurai", "coimbatore", "visakhapatnam", "bhubaneswar", "srinagar",
        "amritsar", "varanasi", "udaipur", "leh", "jodhpur", "dehradun",
    }

    for d in FIFTY_DESTINATIONS:
        candidates = {d.id.casefold(), d.name.casefold(), *(a.casefold() for a in d.aliases)}
        has_landmarks = len(d.landmarks) > 0
        has_ext_attr = bool(candidates & attr_keys)
        has_food = bool(candidates & food_keys)
        has_hero = (hero_root / d.id / "hero.webp").exists() or (hero_root / d.id / "hero.jpg").exists()

        # Finding 11 (P1): Honest per-destination, per-capability coverage matrix
        # (never broadcast a single global API-key flag as verified live coverage for every city!).
        attr_cap = "live" if ((has_gmaps or has_serp) and d.id in major_airport_hubs) else "curated"
        hotel_cap = "catalog" if has_catalog_hotels else "unavailable"
        route_cap = "live" if ((has_ors or has_gmaps) and d.destination_type in ("city", "coastal_region", "town")) else "estimated"
        transport_cap = "catalog" if (d.is_original_twenty or d.id in major_airport_hubs) else "estimated"
        dest_has_live = attr_cap == "live" or route_cap == "live"

        if has_landmarks:
            counts["has_curated_landmarks"] += 1
        if has_ext_attr:
            counts["has_extended_attractions"] += 1
        if has_food:
            counts["has_curated_food_catalog"] += 1
        if has_hero:
            counts["has_local_hero_image"] += 1
        if dest_has_live:
            counts["supports_live_providers"] += 1
        counts[f"attractions_{attr_cap}"] += 1
        if hotel_cap == "catalog":
            counts["hotels_catalog"] += 1
        counts[f"routing_{route_cap}"] += 1
        counts[f"transport_{transport_cap}"] += 1

        dests.append(
            {
                "id": d.id,
                "name": d.name,
                "state": d.state,
                "destination_type": d.destination_type,
                "is_original_twenty": d.is_original_twenty,
                "landmarks_count": len(d.landmarks),
                "has_coords": True,
                "has_curated_landmarks": has_landmarks,
                "has_extended_attractions": has_ext_attr,
                "has_curated_food_catalog": has_food,
                "has_local_hero_image": has_hero,
                "supports_within_city": True,
                "supports_multi_destination": True,
                "supports_live_replanning": True,
                "supports_chitragupt": True,
                "supports_live_providers": dest_has_live,
                "coverage_matrix": {
                    "attractions": attr_cap,
                    "hotels": hotel_cap,
                    "routing": route_cap,
                    "transport": transport_cap,
                },
                "live_google_maps_key": has_gmaps,
                "live_serpapi_key": has_serp,
                "live_ors_key": has_ors,
            }
        )
    return DestinationParitySummary(
        valid=reg["valid"],
        count=reg["count"],
        original_twenty_count=reg["original_twenty_count"],
        new_destinations_count=reg["new_destinations_count"],
        errors=reg["errors"],
        providers=prov,
        coverage_counts=counts,
        destinations=dests,
        updated_at=datetime.now(timezone.utc),
    )


@platform_router.get("/api/v1/destinations/{dest_id}")
async def get_destination_detail(dest_id: str) -> dict:
    spec = resolve_destination(dest_id)
    if spec is None:
        raise AppError("destination_not_found", f"Destination '{dest_id}' not found", 404)
    return serialize_destination(spec)


@platform_router.post("/api/v1/trips/within-city")
async def post_within_city_trip(payload: WithinCityTripCreateRequest) -> dict:
    try:
        async with async_session_factory() as session, session.begin():
            return await create_within_city_trip(session, payload)
    except ValueError as exc:
        raise AppError("invalid_within_city_trip", str(exc), 400) from exc


@platform_router.post("/api/v1/trips/multi-destination")
async def post_multi_destination_trip(payload: MultiDestinationTripCreateRequest) -> dict:
    try:
        async with async_session_factory() as session, session.begin():
            return await create_multi_destination_trip(session, payload)
    except ValueError as exc:
        raise AppError("invalid_multi_destination_trip", str(exc), 400) from exc


@platform_router.put("/api/v1/trips/{trip_id}/destinations")
async def put_trip_destinations(
    trip_id: UUID,
    payload: UpdateDestinationsRequest,
    request: Request,
    preview_only: bool = Query(default=False),
):
    from fastapi.responses import JSONResponse
    from app.db.models.booking import BookingProposal
    from app.db.models.trip_extensions import ActivityProgress

    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)

        # Finding 3 (P0): Never allow PUT /destinations to silently bypass preview + booking-conflict
        # + approval checks on an active trip or a trip with authorized/confirmed bookings!
        has_active_progress = bool(
            await session.scalar(
                select(ActivityProgress.id).where(
                    ActivityProgress.trip_id == trip.id,
                    ActivityProgress.status.in_(("COMPLETED", "IN_PROGRESS")),
                ).limit(1)
            )
        )
        has_bookings = bool(
            await session.scalar(
                select(BookingProposal.id).where(
                    BookingProposal.trip_id == trip.id,
                    BookingProposal.status.in_(("authorized", "executing", "confirmed")),
                ).limit(1)
            )
        )
        if preview_only or has_active_progress or has_bookings:
            try:
                preview = await preview_trip_replan(
                    session,
                    trip,
                    ReplanPreviewRequest(
                        scope="remaining_destinations",
                        instruction=f"Update destinations: {' -> '.join(s.destination for s in payload.destinations)}",
                        remaining_budget_inr=payload.total_budget,
                    ),
                )
                return JSONResponse(status_code=202, content=preview)
            except ValueError as exc:
                raise AppError("invalid_destination_update", str(exc), 400) from exc

        try:
            return await update_multi_destination_stops(session, trip, payload)
        except ValueError as exc:
            raise AppError("invalid_destination_update", str(exc), 400) from exc


@platform_router.get("/api/v1/trips/{trip_id}/progress")
async def get_progress(trip_id: UUID, request: Request) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        return await get_trip_progress_snapshot(session, trip)


@platform_router.patch("/api/v1/trips/{trip_id}/progress")
async def patch_progress(
    trip_id: UUID,
    payload: TripProgressUpdateRequest,
    request: Request,
) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        return await update_trip_progress(session, trip, payload)


@platform_router.patch("/api/v1/trips/{trip_id}/activities/{place_id}/progress")
async def patch_activity_progress(
    trip_id: UUID,
    place_id: str,
    payload: ActivityProgressUpdateRequest,
    request: Request,
) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        return await update_activity_progress(session, trip, place_id, payload)


@platform_router.post("/api/v1/trips/{trip_id}/replan/preview")
async def post_replan_preview(
    trip_id: UUID,
    payload: ReplanPreviewRequest,
    request: Request,
) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        try:
            return await preview_trip_replan(session, trip, payload)
        except ValueError as exc:
            raise AppError("invalid_replan_request", str(exc), 400) from exc


@platform_router.post("/api/v1/trips/{trip_id}/replan/{request_id}/approve")
async def post_replan_approve(trip_id: UUID, request_id: UUID, request: Request) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        try:
            return await approve_trip_replan(session, trip, request_id)
        except ValueError as exc:
            raise AppError("invalid_replan_approval", str(exc), 409) from exc


@platform_router.post("/api/v1/trips/{trip_id}/replan/{request_id}/reject")
async def post_replan_reject(trip_id: UUID, request_id: UUID, request: Request) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        try:
            return await reject_trip_replan(session, trip, request_id)
        except ValueError as exc:
            raise AppError("invalid_replan_rejection", str(exc), 404) from exc


@platform_router.get("/api/v1/trips/{trip_id}/versions/diff")
async def get_versions_diff(
    trip_id: UUID,
    request: Request,
    from_v: int = Query(ge=1),
    to_v: int = Query(ge=1),
) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        try:
            return await diff_itinerary_versions(session, trip, from_version=from_v, to_version=to_v)
        except ValueError as exc:
            raise AppError("version_not_found", str(exc), 404) from exc


@platform_router.post("/api/v1/trips/{trip_id}/versions/{version}/restore")
async def post_restore_version(
    trip_id: UUID,
    version: int,
    payload: RestoreVersionRequest,
    request: Request,
) -> dict:
    async with async_session_factory() as session, session.begin():
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        try:
            return await restore_itinerary_version(session, trip, target_version=version, reason=payload.reason)
        except ValueError as exc:
            raise AppError("version_not_found", str(exc), 404) from exc


@platform_router.get("/api/trips/{trip_id}/events")
async def stream_trip_events(trip_id: UUID) -> StreamingResponse:
    """Real-time SSE event stream for planning, replanning, progress & version updates."""
    return StreamingResponse(
        subscribe_trip_events(trip_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
