"""Ground transfer estimation between transport terminals and hotel (Milestone 7.7)."""

from app.schemas.route import Point
from app.schemas.transport import (
    BusCandidate,
    FlightCandidate,
    TrainCandidate,
    TransferEstimate,
    TransferLegSummary,
    TransportCandidate,
)
from app.schemas.travel import HotelOrigin
from app.services.route_coverage import RouteCoverageError, ensure_directed_route_coverage
from app.tools.attraction_server import get_geocoding_provider, get_routes_provider
from app.tools.google_geocoding import GoogleGeocodingProvider
from app.tools.google_routes import RoutesProvider
from app.tools.providers import ProviderError


def _terminal_label(candidate: TransportCandidate, destination: str) -> str:
    if isinstance(candidate, FlightCandidate):
        return f"{candidate.arrival_airport} Airport, {destination}, India"
    if isinstance(candidate, TrainCandidate):
        return f"{candidate.arrival_station}, {destination}, India"
    assert isinstance(candidate, BusCandidate)
    return f"{candidate.arrival_terminal}, {destination}, India"


async def estimate_terminal_transfers(
    candidate: TransportCandidate,
    *,
    destination: str,
    hotel: HotelOrigin | Point | None,
    geocoder: GoogleGeocodingProvider | None = None,
    routes_provider: RoutesProvider | None = None,
) -> TransferEstimate:
    """Compute directed (terminal -> hotel, hotel -> terminal) transfer measurements.

    Never fabricates terminal coordinates or transfer durations. Returns
    ``status="incomplete"`` when hotel coordinates, terminal geocoding, or
    directed route measurements are unavailable.
    """
    terminal_name = _terminal_label(candidate, destination)
    hotel_point: Point | None = None
    if isinstance(hotel, Point):
        hotel_point = hotel
    elif isinstance(hotel, HotelOrigin) and hotel.has_coordinates:
        hotel_point = hotel.point

    if hotel_point is None:
        return TransferEstimate(
            status="incomplete",
            terminal_name=terminal_name,
            reason="Hotel coordinates are unavailable; ground transfer duration cannot be computed.",
        )

    active_geocoder = geocoder or get_geocoding_provider()
    try:
        geo = await active_geocoder.geocode(terminal_name)
        terminal_point = geo.point
    except ProviderError as exc:
        return TransferEstimate(
            status="incomplete",
            terminal_name=terminal_name,
            reason=f"Terminal location could not be geocoded ({exc}).",
        )

    active_routes = routes_provider or get_routes_provider()
    try:
        routes = await ensure_directed_route_coverage(
            [],
            [terminal_point, hotel_point],
            "DRIVE",
            routes_provider=active_routes,
        )
    except RouteCoverageError as exc:
        return TransferEstimate(
            status="incomplete",
            terminal_name=terminal_name,
            reason=exc.message,
        )

    legs: list[TransferLegSummary] = []
    total_dur_sec = 0.0
    total_dist = 0
    for r in routes:
        if (r.origin.latitude, r.origin.longitude) == (
            terminal_point.latitude,
            terminal_point.longitude,
        ):
            o_lbl, d_lbl = terminal_name, "Hotel"
        else:
            o_lbl, d_lbl = "Hotel", terminal_name
        legs.append(
            TransferLegSummary(
                origin_label=o_lbl,
                destination_label=d_lbl,
                distance_meters=r.distance_meters,
                duration_seconds=r.duration_seconds,
                route_status=r.route_status,
                source=r.source,
            )
        )
        total_dur_sec += r.duration_seconds or 0.0
        total_dist += r.distance_meters or 0

    return TransferEstimate(
        status="complete",
        terminal_name=terminal_name,
        legs=legs,
        total_duration_minutes=round(total_dur_sec / 60.0, 1),
        total_distance_meters=total_dist,
    )
