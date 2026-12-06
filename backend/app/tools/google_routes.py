"""Coordinate-to-coordinate routing. No network calls are made by the fixture provider."""
import asyncio
from datetime import UTC, datetime
import re
from typing import Protocol

import httpx
from pydantic import SecretStr

from app.schemas.route import MatrixInput, Point, Route, RouteMatrix, TravelMode
from app.tools.providers import ProviderError


class RoutesProvider(Protocol):
    async def route(self, origin: Point, destination: Point, travel_mode: TravelMode) -> Route: ...
    async def matrix(self, request: MatrixInput) -> RouteMatrix: ...


def waypoint(point: Point) -> dict:
    return {"location": {"latLng": point.model_dump()}}


class MockRoutes:
    # Synthetic, directional fixtures for Hyderabad test coordinates (no live calls).
    fixtures = {
        # Existing WALK fixture preserved verbatim; reverse (MUSEUM -> HOTEL, WALK) remains unavailable.
        (17.3616, 78.4747, 17.3713, 78.4804, "WALK"): (1500, 1100),
        # Directional DRIVE fixtures between Hyderabad mock attractions:
        # hyd_001 Charminar (17.3616, 78.4747), hyd_002 Golconda (17.3833, 78.4011),
        # hyd_003 Salar Jung Museum (17.3713, 78.4804), and test hotel (17.4126, 78.4480).
        (17.3616, 78.4747, 17.3713, 78.4804, "DRIVE"): (1500, 360),
        (17.3713, 78.4804, 17.3616, 78.4747, "DRIVE"): (1600, 390),
        (17.3616, 78.4747, 17.3833, 78.4011, "DRIVE"): (9500, 1500),
        (17.3833, 78.4011, 17.3616, 78.4747, "DRIVE"): (9800, 1560),
        (17.3713, 78.4804, 17.3833, 78.4011, "DRIVE"): (10500, 1680),
        (17.3833, 78.4011, 17.3713, 78.4804, "DRIVE"): (10800, 1740),
        # Hotel <-> attractions (DRIVE)
        (17.4126, 78.4480, 17.3616, 78.4747, "DRIVE"): (7800, 1320),
        (17.3616, 78.4747, 17.4126, 78.4480, "DRIVE"): (8100, 1380),
        (17.4126, 78.4480, 17.3833, 78.4011, "DRIVE"): (8400, 1260),
        (17.3833, 78.4011, 17.4126, 78.4480, "DRIVE"): (8600, 1320),
        (17.4126, 78.4480, 17.3713, 78.4804, "DRIVE"): (6900, 1140),
        (17.3713, 78.4804, 17.4126, 78.4480, "DRIVE"): (7200, 1200),
    }

    async def route(self, origin: Point, destination: Point, travel_mode: TravelMode) -> Route:
        metrics = self.fixtures.get((origin.latitude, origin.longitude, destination.latitude,
                                     destination.longitude, travel_mode))
        return Route(origin=origin, destination=destination, travel_mode=travel_mode,
                     distance_meters=metrics[0] if metrics else None, duration_seconds=metrics[1] if metrics else None,
                     route_status="available" if metrics else "unavailable", source="mock_fixture",
                     retrieved_at=datetime.now(UTC))

    async def matrix(self, request: MatrixInput) -> RouteMatrix:
        return RouteMatrix(rows=[[await self.route(o, d, request.travel_mode) for d in request.destinations]
                                 for o in request.origins])


def failure(code: int, details: object) -> str:
    error = details.get("error") if isinstance(details, dict) else None
    entries = error.get("details") if isinstance(error, dict) else None
    reasons = [entry.get("reason") for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []
    if any(reason in ("QUOTA_EXCEEDED", "DAILY_LIMIT_EXCEEDED", "BILLING_DISABLED") for reason in reasons):
        return "provider_quota_exhausted"
    if code == 429:
        return "provider_rate_limited"
    if code in (401, 403):
        return "provider_access_denied"
    if code in (408, 504):
        return "provider_timeout"
    return "provider_unavailable" if code >= 500 else "invalid_provider_request"


def normalized(origin: Point, destination: Point, mode: TravelMode, now: datetime,
               metrics: dict | None, error: str | None = None) -> Route:
    distance = duration = None
    if metrics is not None:
        distance = metrics.get("distanceMeters")
        raw = metrics.get("duration")
        if (type(distance) is not int or distance < 0 or not isinstance(raw, str)
                or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,9})?s", raw)):
            raise ProviderError("invalid_provider_response")
        duration = float(raw[:-1])
    return Route(origin=origin, destination=destination, travel_mode=mode, retrieved_at=now, source="google_routes",
                 route_status="provider_error" if error else "unavailable" if metrics is None else "available",
                 distance_meters=distance, duration_seconds=duration, error_code=error)


class GoogleRoutes:
    def __init__(self, key: SecretStr | None, timeout: float, transport: httpx.AsyncBaseTransport | None = None):
        self.key = key
        self.timeout = timeout
        self.transport = transport

    async def post(self, method: str, mask: str, body: dict):
        if self.key is None or not self.key.get_secret_value():
            raise ProviderError("google_routes_unconfigured")
        headers = {"X-Goog-Api-Key": self.key.get_secret_value(), "X-Goog-FieldMask": mask}
        try:
            async with asyncio.timeout(self.timeout), httpx.AsyncClient(
                    timeout=self.timeout, transport=self.transport, trust_env=False) as client:
                service = "distanceMatrix" if method == "computeRouteMatrix" else "directions"
                response = await client.post(f"https://routes.googleapis.com/{service}/v2:{method}",
                                             headers=headers, json=body)
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("provider_timeout") from None
        except httpx.RequestError:
            raise ProviderError("provider_unavailable") from None
        try:
            data = response.json()
        except ValueError:
            data = None
        if not response.is_success:
            raise ProviderError(failure(response.status_code, data))
        if data is None:
            raise ProviderError("invalid_provider_response")
        return data

    async def route(self, origin: Point, destination: Point, travel_mode: TravelMode) -> Route:
        data = await self.post("computeRoutes", "routes.distanceMeters,routes.duration",
                               {"origin": waypoint(origin), "destination": waypoint(destination), "travelMode": travel_mode})
        routes = data.get("routes", []) if isinstance(data, dict) else None
        if not isinstance(routes, list) or (routes and not isinstance(routes[0], dict)):
            raise ProviderError("invalid_provider_response")
        return normalized(origin, destination, travel_mode, datetime.now(UTC), routes[0] if routes else None)

    async def matrix(self, request: MatrixInput) -> RouteMatrix:
        # Deduplicate within each axis, then expand into the caller's original order.
        unique_origins = {(p.latitude, p.longitude): p for p in request.origins}
        unique_destinations = {(p.latitude, p.longitude): p for p in request.destinations}
        origins, destinations = list(unique_origins.values()), list(unique_destinations.values())
        data = await self.post("computeRouteMatrix", "originIndex,destinationIndex,status,condition,distanceMeters,duration",
                               {"origins": [{"waypoint": waypoint(p)} for p in origins],
                                "destinations": [{"waypoint": waypoint(p)} for p in destinations],
                                "travelMode": request.travel_mode})
        if not isinstance(data, list):
            raise ProviderError("invalid_provider_response")
        now = datetime.now(UTC)
        cells = {}
        for item in data:
            if not isinstance(item, dict):
                raise ProviderError("invalid_provider_response")
            i, j = item.get("originIndex", 0), item.get("destinationIndex", 0)
            if (type(i) is not int or type(j) is not int or not 0 <= i < len(origins)
                    or not 0 <= j < len(destinations) or (i, j) in cells):
                raise ProviderError("invalid_provider_response")
            status = item.get("status", {})
            if not isinstance(status, dict) or type(status.get("code", 0)) is not int:
                raise ProviderError("invalid_provider_response")
            code = status.get("code", 0)
            metrics = None
            error = None
            if code:
                error = {4: "provider_timeout", 8: "provider_resource_exhausted", 14: "provider_unavailable",
                         7: "provider_access_denied"}.get(code, "provider_element_error")
            elif item.get("condition") == "ROUTE_EXISTS":
                metrics = item
            elif item.get("condition") != "ROUTE_NOT_FOUND":
                error = "invalid_provider_response"
            cells[i, j] = normalized(origins[i], destinations[j], request.travel_mode, now, metrics, error)
        origin_indices = {key: i for i, key in enumerate(unique_origins)}
        dest_indices = {key: j for j, key in enumerate(unique_destinations)}
        rows = []
        for origin in request.origins:
            row = []
            for dest in request.destinations:
                key = origin_indices[origin.latitude, origin.longitude], dest_indices[dest.latitude, dest.longitude]
                row.append(cells.get(key) or normalized(origin, dest, request.travel_mode, now, None, "missing_element"))
            rows.append(row)
        return RouteMatrix(rows=rows)

