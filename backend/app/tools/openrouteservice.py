"""OpenRouteService (ORS) v2 routing provider."""

import asyncio
from datetime import UTC, datetime

import httpx
from pydantic import SecretStr

from app.schemas.route import MatrixInput, Point, Route, RouteMatrix, TravelMode
from app.tools.providers import ProviderError

ORS_BASE_URL = "https://api.heigit.org/openrouteservice/v2"

_MODE_TO_PROFILE: dict[TravelMode, str] = {
    "DRIVE": "driving-car",
    "WALK": "foot-walking",
    "BICYCLE": "cycling-regular",
}


def _profile_for_mode(travel_mode: TravelMode) -> str:
    profile = _MODE_TO_PROFILE.get(travel_mode)
    if profile is None:
        raise ProviderError("unsupported_travel_mode")
    return profile


def _to_ors_coord(point: Point) -> list[float]:
    """Convert Point(latitude, longitude) to ORS [longitude, latitude] order."""
    return [point.longitude, point.latitude]


def _classify_http_error(status_code: int) -> str:
    if status_code == 429:
        return "provider_rate_limited"
    if status_code in (401, 403):
        return "provider_access_denied"
    if status_code in (408, 504):
        return "provider_timeout"
    if status_code >= 500:
        return "provider_unavailable"
    return "invalid_provider_request"


class OpenRouteService:
    """Async OpenRouteService v2 Directions and Matrix provider."""

    def __init__(
        self,
        key: SecretStr | None,
        timeout: float = 6.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.key = key
        self.timeout = timeout
        self.transport = transport

    async def _post(self, path: str, body: dict) -> dict:
        if self.key is None or not self.key.get_secret_value().strip():
            raise ProviderError("ors_unconfigured")
        headers = {
            "Authorization": self.key.get_secret_value(),
            "Content-Type": "application/json",
        }
        url = f"{ORS_BASE_URL}{path}"
        last_exc: str | None = None
        for attempt in range(2):
            try:
                async with (
                    asyncio.timeout(self.timeout),
                    httpx.AsyncClient(
                        timeout=self.timeout,
                        transport=self.transport,
                        trust_env=False,
                    ) as client,
                ):
                    response = await client.post(url, headers=headers, json=body)
            except (TimeoutError, httpx.TimeoutException):
                raise ProviderError("provider_timeout") from None
            except httpx.RequestError:
                if attempt == 0:
                    last_exc = "provider_unavailable"
                    continue
                raise ProviderError("provider_unavailable") from None

            if response.status_code in (502, 503, 504) and attempt == 0:
                last_exc = _classify_http_error(response.status_code)
                continue

            if not response.is_success:
                raise ProviderError(_classify_http_error(response.status_code))

            try:
                data = response.json()
            except ValueError:
                raise ProviderError("invalid_provider_response") from None
            if not isinstance(data, dict):
                raise ProviderError("invalid_provider_response")
            return data

        raise ProviderError(last_exc or "provider_unavailable")

    async def route(
        self, origin: Point, destination: Point, travel_mode: TravelMode
    ) -> Route:
        profile = _profile_for_mode(travel_mode)
        body = {"coordinates": [_to_ors_coord(origin), _to_ors_coord(destination)]}
        data = await self._post(f"/directions/{profile}/json", body)
        now = datetime.now(UTC)

        routes = data.get("routes")
        if not isinstance(routes, list):
            raise ProviderError("invalid_provider_response")
        if not routes:
            return Route(
                origin=origin,
                destination=destination,
                travel_mode=travel_mode,
                distance_meters=None,
                duration_seconds=None,
                route_status="unavailable",
                source="openrouteservice",
                retrieved_at=now,
            )

        summary = routes[0].get("summary") if isinstance(routes[0], dict) else None
        if not isinstance(summary, dict):
            raise ProviderError("invalid_provider_response")
        dist = summary.get("distance")
        dur = summary.get("duration")
        if (
            not isinstance(dist, (int, float))
            or isinstance(dist, bool)
            or dist < 0
            or not isinstance(dur, (int, float))
            or isinstance(dur, bool)
            or dur < 0
        ):
            raise ProviderError("invalid_provider_response")

        return Route(
            origin=origin,
            destination=destination,
            travel_mode=travel_mode,
            distance_meters=int(round(dist)),
            duration_seconds=float(dur),
            route_status="available",
            source="openrouteservice",
            retrieved_at=now,
        )

    async def matrix(self, request: MatrixInput) -> RouteMatrix:
        profile = _profile_for_mode(request.travel_mode)

        locations: list[list[float]] = []
        coord_to_idx: dict[tuple[float, float], int] = {}

        def _idx(pt: Point) -> int:
            key = (pt.latitude, pt.longitude)
            if key not in coord_to_idx:
                coord_to_idx[key] = len(locations)
                locations.append(_to_ors_coord(pt))
            return coord_to_idx[key]

        source_indices = [_idx(p) for p in request.origins]
        dest_indices = [_idx(p) for p in request.destinations]

        # Deduplicate indices sent to ORS while preserving output order
        unique_sources = list(dict.fromkeys(source_indices))
        unique_dests = list(dict.fromkeys(dest_indices))
        src_pos = {idx: pos for pos, idx in enumerate(unique_sources)}
        dst_pos = {idx: pos for pos, idx in enumerate(unique_dests)}

        body = {
            "locations": locations,
            "sources": unique_sources,
            "destinations": unique_dests,
            "metrics": ["distance", "duration"],
            "units": "m",
        }
        data = await self._post(f"/matrix/{profile}", body)
        now = datetime.now(UTC)

        distances = data.get("distances")
        durations = data.get("durations")
        if (
            not isinstance(distances, list)
            or not isinstance(durations, list)
            or len(distances) != len(unique_sources)
            or len(durations) != len(unique_sources)
        ):
            raise ProviderError("invalid_provider_response")

        rows: list[list[Route]] = []
        for o_pt, s_idx in zip(request.origins, source_indices):
            s_row = src_pos[s_idx]
            d_row = distances[s_row]
            t_row = durations[s_row]
            if (
                not isinstance(d_row, list)
                or not isinstance(t_row, list)
                or len(d_row) != len(unique_dests)
                or len(t_row) != len(unique_dests)
            ):
                raise ProviderError("invalid_provider_response")

            row_routes: list[Route] = []
            for d_pt, d_idx in zip(request.destinations, dest_indices):
                c_pos = dst_pos[d_idx]
                raw_dist = d_row[c_pos]
                raw_dur = t_row[c_pos]

                if raw_dist is None or raw_dur is None:
                    row_routes.append(
                        Route(
                            origin=o_pt,
                            destination=d_pt,
                            travel_mode=request.travel_mode,
                            distance_meters=None,
                            duration_seconds=None,
                            route_status="unavailable",
                            source="openrouteservice",
                            retrieved_at=now,
                        )
                    )
                else:
                    if (
                        not isinstance(raw_dist, (int, float))
                        or isinstance(raw_dist, bool)
                        or raw_dist < 0
                        or not isinstance(raw_dur, (int, float))
                        or isinstance(raw_dur, bool)
                        or raw_dur < 0
                    ):
                        raise ProviderError("invalid_provider_response")
                    row_routes.append(
                        Route(
                            origin=o_pt,
                            destination=d_pt,
                            travel_mode=request.travel_mode,
                            distance_meters=int(round(raw_dist)),
                            duration_seconds=float(raw_dur),
                            route_status="available",
                            source="openrouteservice",
                            retrieved_at=now,
                        )
                    )
            rows.append(row_routes)

        return RouteMatrix(rows=rows)
