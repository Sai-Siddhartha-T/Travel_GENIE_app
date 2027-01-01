import os
from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from app.core.config import settings
from app.core.logging import silence_noisy_http_loggers

silence_noisy_http_loggers()
from app.data.destinations import get_landmarks_for_destination, resolve_destination
from app.schemas.attraction import Attraction, AttractionSearchResult, OpeningHoursResult
from app.schemas.hospitality import RestaurantCandidate
from app.schemas.transport import TransportSearchCriteria, TransportSearchResponse
from app.tools.attraction_data import CITY_FAMOUS_ATTRACTIONS
from app.tools.google_geocoding import GeocodingResult, GoogleGeocodingProvider
from app.tools.google_places import GooglePlaces
from app.tools.providers import AttractionProvider, Bounds, MockProvider, Point
from app.tools.serpapi_places import HotelOption, SerpApiPlacesProvider

from app.schemas.route import MatrixInput, Route, RouteMatrix, TravelMode
from app.tools.google_routes import GoogleRoutes, MockRoutes, RoutesProvider
from app.tools.openrouteservice import OpenRouteService


def get_routes_provider() -> RoutesProvider:
    if settings.routes_provider == "ors":
        return OpenRouteService(settings.ors_api_key, settings.ors_timeout_seconds)
    if settings.routes_provider == "google":
        return GoogleRoutes(settings.google_maps_api_key, settings.routes_timeout_seconds)
    if settings.routes_provider == "mock":
        return MockRoutes()
    if settings.environment != "test":
        if settings.ors_api_key and settings.ors_api_key.get_secret_value().strip():
            return OpenRouteService(settings.ors_api_key, settings.ors_timeout_seconds)
        if settings.google_maps_api_key and settings.google_maps_api_key.get_secret_value().strip():
            return GoogleRoutes(settings.google_maps_api_key, settings.routes_timeout_seconds)
    return MockRoutes()


def get_attraction_provider() -> AttractionProvider:
    if settings.attraction_provider == "serpapi":
        return SerpApiPlacesProvider(settings.serpapi_api_key, settings.places_cache_ttl_seconds)
    if settings.attraction_provider == "google":
        return GooglePlaces(settings.google_maps_api_key, settings.places_cache_ttl_seconds)
    if settings.environment != "test" and os.environ.get("ATTRACTION_PROVIDER") != "mock":
        if settings.serpapi_api_key and settings.serpapi_api_key.get_secret_value().strip():
            return SerpApiPlacesProvider(settings.serpapi_api_key, settings.places_cache_ttl_seconds)
        if settings.google_maps_api_key and settings.google_maps_api_key.get_secret_value().strip():
            return GooglePlaces(settings.google_maps_api_key, settings.places_cache_ttl_seconds)
    return MockProvider()


def get_geocoding_provider() -> GoogleGeocodingProvider:
    return GoogleGeocodingProvider(settings.google_maps_api_key)


def get_hotel_provider() -> SerpApiPlacesProvider:
    return SerpApiPlacesProvider(settings.serpapi_api_key, settings.places_cache_ttl_seconds)


routes: RoutesProvider = get_routes_provider()

mcp = MCPServer("Travel-Genie-Discovery")
provider: AttractionProvider = get_attraction_provider()


def _append_curated_catalog_attractions(destination: str, live_attractions: list[Attraction]) -> None:
    """Append curated landmark catalog entries up to 24 unique items without duplicates."""
    spec = resolve_destination(destination)
    city_key = spec.id if spec else destination.strip().casefold()
    catalog = list(CITY_FAMOUS_ATTRACTIONS.get(city_key, []))
    if not catalog and spec is not None:
        catalog = list(CITY_FAMOUS_ATTRACTIONS.get(spec.name.casefold(), []))
    if not catalog:
        catalog = get_landmarks_for_destination(destination)
    seen_names = {" ".join(a.name.casefold().split()) for a in live_attractions}
    for raw in catalog:
        norm = " ".join(str(raw["name"]).casefold().split())
        if norm in seen_names:
            continue
        seen_names.add(norm)
        live_attractions.append(Attraction.model_validate(raw))
        if len(live_attractions) >= 24:
            break


@mcp.tool()
async def search_attractions(destination: Annotated[str, Field(min_length=1, max_length=200)],
                             interests: list[str], category: str | None = None,
                             bounds: Bounds | None = None, page_token: str | None = None) -> AttractionSearchResult:
    """Search city attractions using the configured Google/SerpApi, mock, or curated 50-city catalog."""
    live_attractions: list[Attraction] = []
    next_token: str | None = None
    is_explicit_mock = os.environ.get("ATTRACTION_PROVIDER") == "mock" or (
        settings.environment == "test" and settings.attraction_provider == "mock"
    )
    is_mock = is_explicit_mock
    try:
        res = await provider.search(destination, interests, category, bounds, page_token)
        live_attractions = list(res.attractions)
        next_token = res.next_page_token
        is_mock = res.is_mock
    except Exception:
        if settings.environment == "test" or is_explicit_mock:
            raise

    if not is_explicit_mock:
        _append_curated_catalog_attractions(destination, live_attractions)
        is_mock = False

    return AttractionSearchResult(
        destination=destination,
        attractions=live_attractions,
        next_page_token=next_token,
        is_mock=is_mock,
    )


@mcp.tool()
async def get_attraction_details(place_id: str) -> Attraction:
    """Return normalized place details and provider provenance for a stable ID."""
    return await provider.details(place_id)


@mcp.tool()
async def get_attractions_nearby(center: Point, radius: Annotated[float, Field(gt=0, le=50000)],
                                 category: str | None = None) -> AttractionSearchResult:
    """Search a geographic circle. Radius is in metres; category is an optional provider place type."""
    return await provider.nearby(center, radius, category)


@mcp.tool()
async def get_attraction_opening_hours(place_id: str) -> OpeningHoursResult:
    """Return available regular and current hours. Missing hours mean availability is unknown."""
    place = await provider.details(place_id)
    return OpeningHoursResult(place_id=place.place_id, source=place.source, is_mock=place.source == "mock_fixture",
                              opening_hours_status=place.opening_hours_status, opening_hours=place.opening_hours,
                              source_retrieved_at=place.source_retrieved_at)


@mcp.tool()
async def compute_route(origin: Point, destination: Point, travel_mode: TravelMode = "DRIVE") -> Route:
    """Return provider-reported distance and duration between two coordinates."""
    return await routes.route(origin, destination, travel_mode)


@mcp.tool()
async def compute_route_matrix(request: MatrixInput) -> RouteMatrix:
    """Compute up to 100 directional pairs. Rows follow origins and columns follow destinations."""
    return await routes.matrix(request)


@mcp.tool()
async def geocode_address(address: Annotated[str, Field(min_length=2, max_length=300)]) -> GeocodingResult:
    """Resolve an address into validated coordinates using Google Geocoding."""
    return await get_geocoding_provider().geocode(address)


@mcp.tool()
async def search_hotels(
    destination: Annotated[str, Field(min_length=2, max_length=200)],
    check_in: str,
    check_out: str,
) -> list[HotelOption]:
    """Discover hotel options via SerpApi Google Hotels."""
    return await get_hotel_provider().search_hotels(destination, check_in, check_out)


@mcp.tool()
async def search_restaurants(
    destination: str | None = None,
    center: Point | None = None,
    cuisine: str | None = None,
) -> list[RestaurantCandidate]:
    """Discover normalized restaurants via SerpApi Google Maps."""
    return await get_hotel_provider().search_restaurants(
        destination=destination, center=center, cuisine=cuisine
    )


@mcp.tool()
async def search_intercity_transport(
    criteria: TransportSearchCriteria,
) -> TransportSearchResponse:
    """Search and rank intercity flights, trains, and buses with partial-failure tolerance."""
    from app.services.transport_intelligence import (
        search_intercity_transport as _search_transport,
    )

    return await _search_transport(criteria)


@mcp.tool()
async def enrich_attraction_details(
    place_id: str | None = None,
    query: str | None = None,
    destination: str | None = None,
    user_visit_minutes: Annotated[int | None, Field(gt=0, le=1440)] = None,
) -> Attraction:
    """Resolve, validate, and normalize an attraction with explicit provenance."""
    from app.services.enrichment import enrich_attraction

    enriched, _ = await enrich_attraction(
        place_id=place_id,
        query=query,
        destination=destination,
        attraction_provider=provider,
        user_visit_minutes=user_visit_minutes,
    )
    return enriched


if __name__ == "__main__":
    mcp.run(transport="stdio")

