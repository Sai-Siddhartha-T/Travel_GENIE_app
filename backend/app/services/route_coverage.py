"""Directed route coverage acquisition and caching service (Milestone 7.4)."""

from typing import Sequence

from app.schemas.route import MatrixInput, Point, Route, TravelMode
from app.tools.attraction_server import get_routes_provider
from app.tools.google_routes import RoutesProvider
from app.tools.providers import ProviderError


class RouteCoverageError(ValueError):
    """Raised when required directed route measurements cannot be obtained."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        missing_route_pairs: list[dict] | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.missing_route_pairs = list(missing_route_pairs or [])
        self.details = details or {
            "code": code,
            "message": message,
            "missing_route_pairs": self.missing_route_pairs,
        }


def _route_key(origin: Point, destination: Point, travel_mode: TravelMode) -> tuple[float, float, float, float, str]:
    return (
        origin.latitude,
        origin.longitude,
        destination.latitude,
        destination.longitude,
        travel_mode,
    )


def _is_usable_route(route: Route) -> bool:
    if route.route_status != "available":
        return False
    if route.distance_meters is None or route.duration_seconds is None:
        return False
    if (
        (route.origin.latitude, route.origin.longitude)
        != (route.destination.latitude, route.destination.longitude)
        and (route.distance_meters <= 0 or route.duration_seconds <= 0)
    ):
        return False
    return True


async def ensure_directed_route_coverage(
    existing_routes: Sequence[Route | dict],
    points: Sequence[Point],
    travel_mode: TravelMode,
    *,
    routes_provider: RoutesProvider | None = None,
) -> list[Route]:
    """Ensure every directed pair (A -> B) among ``points`` has a valid Route.

    Reuses valid cached/existing routes for ``travel_mode`` without assuming
    symmetry (A -> B never implies B -> A). Queries the configured route
    provider only for missing pairs and never fabricates zero-distance or
    zero-duration routes.
    """
    unique_points: list[Point] = []
    seen_pts: set[tuple[float, float]] = set()
    for pt in points:
        coord = (pt.latitude, pt.longitude)
        if coord not in seen_pts:
            seen_pts.add(coord)
            unique_points.append(pt)

    parsed_existing: list[Route] = [
        r if isinstance(r, Route) else Route.model_validate(r) for r in existing_routes
    ]
    cached_by_key: dict[tuple[float, float, float, float, str], Route] = {}
    for route in parsed_existing:
        if route.travel_mode == travel_mode and _is_usable_route(route):
            cached_by_key[_route_key(route.origin, route.destination, travel_mode)] = route

    missing_origins: list[Point] = []
    missing_dests: list[Point] = []
    missing_pairs_needed: set[tuple[float, float, float, float]] = set()
    for origin in unique_points:
        for dest in unique_points:
            if (origin.latitude, origin.longitude) == (dest.latitude, dest.longitude):
                continue
            key = _route_key(origin, dest, travel_mode)
            if key not in cached_by_key:
                missing_pairs_needed.add(
                    (origin.latitude, origin.longitude, dest.latitude, dest.longitude)
                )
                if (origin.latitude, origin.longitude) not in {
                    (p.latitude, p.longitude) for p in missing_origins
                }:
                    missing_origins.append(origin)
                if (dest.latitude, dest.longitude) not in {
                    (p.latitude, p.longitude) for p in missing_dests
                }:
                    missing_dests.append(dest)

    if not missing_pairs_needed:
        return parsed_existing

    provider = routes_provider or get_routes_provider()
    fetched: list[Route] = []
    incomplete_pairs: list[dict] = []

    origin_chunks = [missing_origins[i : i + 10] for i in range(0, len(missing_origins), 10)]
    dest_chunks = [missing_dests[i : i + 10] for i in range(0, len(missing_dests), 10)]
    try:
        for o_chunk in origin_chunks:
            for d_chunk in dest_chunks:
                matrix = await provider.matrix(
                    MatrixInput(
                        origins=o_chunk,
                        destinations=d_chunk,
                        travel_mode=travel_mode,
                    )
                )
                for row in matrix.rows:
                    for route in row:
                        pair_coord = (
                            route.origin.latitude,
                            route.origin.longitude,
                            route.destination.latitude,
                            route.destination.longitude,
                        )
                        if pair_coord not in missing_pairs_needed:
                            continue
                        if _is_usable_route(route):
                            cached_by_key[
                                _route_key(route.origin, route.destination, travel_mode)
                            ] = route
                            fetched.append(route)
                        else:
                            reason = (
                                route.error_code
                                or (
                                    "zero_or_missing_metrics"
                                    if route.route_status == "available"
                                    else route.route_status
                                )
                            )
                            incomplete_pairs.append(
                                {
                                    "origin": {
                                        "latitude": route.origin.latitude,
                                        "longitude": route.origin.longitude,
                                    },
                                    "destination": {
                                        "latitude": route.destination.latitude,
                                        "longitude": route.destination.longitude,
                                    },
                                    "travel_mode": travel_mode,
                                    "reason": reason,
                                }
                            )
    except ProviderError as exc:
        code = str(exc) or "route_provider_error"
        raise RouteCoverageError(
            code,
            f"Route provider failed while computing directed routes: {code}",
            details={"provider_error": code, "travel_mode": travel_mode},
        ) from exc

    # Verify every needed pair is now covered
    for o_lat, o_lon, d_lat, d_lon in sorted(missing_pairs_needed):
        if (o_lat, o_lon, d_lat, d_lon, travel_mode) not in cached_by_key:
            if not any(
                p["origin"]["latitude"] == o_lat
                and p["origin"]["longitude"] == o_lon
                and p["destination"]["latitude"] == d_lat
                and p["destination"]["longitude"] == d_lon
                for p in incomplete_pairs
            ):
                incomplete_pairs.append(
                    {
                        "origin": {"latitude": o_lat, "longitude": o_lon},
                        "destination": {"latitude": d_lat, "longitude": d_lon},
                        "travel_mode": travel_mode,
                        "reason": "missing_route",
                    }
                )

    if incomplete_pairs:
        raise RouteCoverageError(
            "route_coverage_incomplete",
            "Directed route measurements are unavailable or incomplete for one or more required transitions.",
            missing_route_pairs=incomplete_pairs,
        )

    # Merge existing + fetched without duplicating keys
    merged: dict[tuple[float, float, float, float, str], Route] = {}
    for r in [*parsed_existing, *fetched]:
        merged[_route_key(r.origin, r.destination, r.travel_mode)] = r
    return list(merged.values())
