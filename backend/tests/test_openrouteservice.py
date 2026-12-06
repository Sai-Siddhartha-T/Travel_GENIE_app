"""Deterministic mocked HTTP tests for OpenRouteService provider."""

import asyncio
import json

import httpx
import pytest
from pydantic import SecretStr

from app.core import config as config_mod
from app.schemas.route import MatrixInput, Point
from app.tools import attraction_server
from app.tools.google_routes import GoogleRoutes, MockRoutes
from app.tools.openrouteservice import ORS_BASE_URL, OpenRouteService
from app.tools.providers import ProviderError

CHARMINAR = Point(latitude=17.3616, longitude=78.4747)
SALAR_JUNG = Point(latitude=17.3713, longitude=78.4804)
GOLCONDA = Point(latitude=17.3833, longitude=78.4011)


def ors_client(handler, key="synthetic-ors-key", timeout=2.0):
    return OpenRouteService(
        SecretStr(key) if key is not None else None,
        timeout=timeout,
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.parametrize(
    "mode,expected_profile",
    [
        ("DRIVE", "driving-car"),
        ("WALK", "foot-walking"),
        ("BICYCLE", "cycling-regular"),
    ],
)
def test_ors_directions_success_and_lon_lat_order(mode, expected_profile):
    def handle(req: httpx.Request) -> httpx.Response:
        assert req.method == "POST"
        assert str(req.url) == f"https://api.heigit.org/openrouteservice/v2/directions/{expected_profile}/json"
        assert "api.openrouteservice.org" not in ORS_BASE_URL
        assert req.headers["Authorization"] == "synthetic-ors-key"
        body = json.loads(req.content)
        # ORS expects [longitude, latitude]
        assert body["coordinates"] == [
            [CHARMINAR.longitude, CHARMINAR.latitude],
            [SALAR_JUNG.longitude, SALAR_JUNG.latitude],
        ]
        return httpx.Response(
            200, json={"routes": [{"summary": {"distance": 1520.4, "duration": 420.5}}]}
        )

    route = asyncio.run(ors_client(handle).route(CHARMINAR, SALAR_JUNG, mode))
    assert route.route_status == "available"
    assert route.source == "openrouteservice"
    assert route.distance_meters == 1520
    assert route.duration_seconds == 420.5


def test_ors_matrix_success_duplicates_and_partial_unreachable():
    calls = []

    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        assert str(req.url) == "https://api.heigit.org/openrouteservice/v2/matrix/driving-car"
        body = json.loads(req.content)
        # Deduplicated locations: CHARMINAR, SALAR_JUNG, GOLCONDA
        assert body["locations"] == [
            [CHARMINAR.longitude, CHARMINAR.latitude],
            [SALAR_JUNG.longitude, SALAR_JUNG.latitude],
            [GOLCONDA.longitude, GOLCONDA.latitude],
        ]
        assert body["units"] == "m"
        return httpx.Response(
            200,
            json={
                "distances": [[0.0, 1500.0, None], [1550.0, 0.0, 9200.0]],
                "durations": [[0.0, 400.0, None], [410.0, 0.0, 1400.0]],
            },
        )

    req = MatrixInput(
        origins=[CHARMINAR, SALAR_JUNG, CHARMINAR],
        destinations=[CHARMINAR, SALAR_JUNG, GOLCONDA],
        travel_mode="DRIVE",
    )
    matrix = asyncio.run(ors_client(handle).matrix(req))
    assert len(calls) == 1
    assert len(matrix.rows) == 3
    assert matrix.rows[0] == matrix.rows[2]
    assert matrix.rows[0][1].distance_meters == 1500
    assert matrix.rows[0][2].route_status == "unavailable"
    assert matrix.rows[0][2].distance_meters is None
    assert matrix.rows[1][2].duration_seconds == 1400.0


@pytest.mark.parametrize("mode", ["TRANSIT", "TWO_WHEELER"])
def test_ors_unsupported_travel_modes(mode):
    called = False

    def handle(_req):
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    with pytest.raises(ProviderError, match="unsupported_travel_mode"):
        asyncio.run(ors_client(handle).route(CHARMINAR, SALAR_JUNG, mode))
    assert called is False


@pytest.mark.parametrize(
    "status_code,expected_error",
    [
        (401, "provider_access_denied"),
        (403, "provider_access_denied"),
        (429, "provider_rate_limited"),
        (500, "provider_unavailable"),
        (400, "invalid_provider_request"),
    ],
)
def test_ors_error_classification_and_secret_redaction(status_code, expected_error):
    def handle(_req):
        return httpx.Response(status_code, json={"error": "failed"})

    with pytest.raises(ProviderError) as exc_info:
        asyncio.run(ors_client(handle, key="secret-ors-token-123").route(CHARMINAR, SALAR_JUNG, "DRIVE"))
    assert str(exc_info.value) == expected_error
    assert "secret-ors-token-123" not in str(exc_info.value)


def test_ors_timeout_and_malformed_response():
    def timeout_handle(_req):
        raise httpx.ReadTimeout("timed out")

    with pytest.raises(ProviderError, match="provider_timeout"):
        asyncio.run(ors_client(timeout_handle).route(CHARMINAR, SALAR_JUNG, "DRIVE"))

    def bad_json(_req):
        return httpx.Response(200, content=b"not-json")

    with pytest.raises(ProviderError, match="invalid_provider_response"):
        asyncio.run(ors_client(bad_json).route(CHARMINAR, SALAR_JUNG, "DRIVE"))


def test_provider_factory_and_readiness(monkeypatch):
    monkeypatch.setattr(config_mod.settings, "routes_provider", "ors")
    monkeypatch.setattr(config_mod.settings, "ors_api_key", SecretStr("ors-secret-xyz"))
    assert isinstance(attraction_server.get_routes_provider(), OpenRouteService)
    readiness = config_mod.provider_readiness()
    assert readiness["ready"] is True
    assert readiness["ors_api_key_configured"] is True
    assert "ors-secret-xyz" not in str(readiness)

    monkeypatch.setattr(config_mod.settings, "ors_api_key", None)
    missing = config_mod.provider_readiness()
    assert missing["ready"] is False
    assert "ROUTES_PROVIDER=ors requires ORS_API_KEY" in missing["issues"]

    monkeypatch.setattr(config_mod.settings, "routes_provider", "google")
    assert isinstance(attraction_server.get_routes_provider(), GoogleRoutes)

    monkeypatch.setattr(config_mod.settings, "routes_provider", "mock")
    assert isinstance(attraction_server.get_routes_provider(), MockRoutes)
