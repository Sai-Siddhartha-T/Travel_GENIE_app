"""Mocked HTTP tests for SerpApi, Google Geocoding, and provider readiness."""

import asyncio

import httpx
import pytest
from pydantic import SecretStr

from app.core import config as config_mod
from app.schemas.route import Point
from app.tools import attraction_server
from app.tools.google_geocoding import GoogleGeocodingProvider
from app.tools.providers import ProviderError
from app.tools.serpapi_places import SerpApiPlacesProvider


def test_serpapi_attractions_details_nearby_and_hotels():
    def handle(req: httpx.Request) -> httpx.Response:
        engine = req.url.params.get("engine")
        if engine == "google_hotels":
            return httpx.Response(
                200,
                json={
                    "properties": [
                        {
                            "name": "Taj Krishna",
                            "gps_coordinates": {"latitude": 17.4156, "longitude": 78.4494},
                            "overall_rating": 4.7,
                        }
                    ]
                },
            )
        if req.url.params.get("type") == "place":
            return httpx.Response(
                200,
                json={
                    "place_results": {
                        "place_id": "serp_001",
                        "title": "Charminar",
                        "gps_coordinates": {"latitude": 17.3616, "longitude": 78.4747},
                        "rating": 4.5,
                        "reviews": 12000,
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "local_results": [
                    {
                        "place_id": "serp_001",
                        "title": "Charminar",
                        "gps_coordinates": {"latitude": 17.3616, "longitude": 78.4747},
                        "type": "Historical",
                        "rating": 4.5,
                        "reviews": 12000,
                    },
                    {
                        "place_id": "serp_001",
                        "title": "Charminar Duplicate",
                        "gps_coordinates": {"latitude": 17.3616, "longitude": 78.4747},
                    },
                ]
            },
        )

    provider = SerpApiPlacesProvider(
        SecretStr("synthetic-serp-key"), ttl=60, transport=httpx.MockTransport(handle)
    )
    res = asyncio.run(provider.search("Hyderabad", ["Historical"], None, None, None))
    assert res.is_mock is False
    assert len(res.attractions) == 1
    assert res.attractions[0].source == "serpapi_google_maps"

    detail = asyncio.run(provider.details("serp_001"))
    assert detail.name == "Charminar"

    nearby = asyncio.run(provider.nearby(Point(latitude=17.3616, longitude=78.4747), 1000, "restaurants"))
    assert len(nearby.attractions) == 1

    hotels = asyncio.run(provider.search_hotels("Hyderabad", "2027-03-10", "2027-03-12"))
    assert len(hotels) == 1 and hotels[0].name == "Taj Krishna"


def test_serpapi_errors_and_missing_key():
    unconfigured = SerpApiPlacesProvider(None)
    with pytest.raises(ProviderError, match="serpapi_unconfigured"):
        asyncio.run(unconfigured.search("Hyderabad", [], None, None, None))

    rate_limited = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(lambda _: httpx.Response(429))
    )
    with pytest.raises(ProviderError, match="provider_rate_limited"):
        asyncio.run(rate_limited.search("Hyderabad", [], None, None, None))


def test_google_geocoding_and_cache():
    calls = 0

    def handle(_req):
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "formatted_address": "Hyderabad, Telangana, India",
                        "geometry": {"location": {"lat": 17.385, "lng": 78.4867}},
                    }
                ]
            },
        )

    geo = GoogleGeocodingProvider(
        SecretStr("synthetic-geo-key"), ttl=60, transport=httpx.MockTransport(handle)
    )
    r1 = asyncio.run(geo.geocode("Hyderabad"))
    r2 = asyncio.run(geo.geocode("Hyderabad"))
    assert calls == 1
    assert r1.point.latitude == 17.385 and r2.source == "google_geocoding"


def test_serpapi_factory_and_readiness(monkeypatch):
    monkeypatch.setattr(config_mod.settings, "attraction_provider", "serpapi")
    monkeypatch.setattr(config_mod.settings, "serpapi_api_key", None)
    readiness = config_mod.provider_readiness()
    assert readiness["ready"] is False
    assert "ATTRACTION_PROVIDER=serpapi requires SERPAPI_API_KEY" in readiness["issues"]

    monkeypatch.setattr(config_mod.settings, "serpapi_api_key", SecretStr("secret-serp"))
    assert isinstance(attraction_server.get_attraction_provider(), SerpApiPlacesProvider)


def test_geocoding_and_hotel_factories():
    assert isinstance(attraction_server.get_geocoding_provider(), GoogleGeocodingProvider)
    assert isinstance(attraction_server.get_hotel_provider(), SerpApiPlacesProvider)
