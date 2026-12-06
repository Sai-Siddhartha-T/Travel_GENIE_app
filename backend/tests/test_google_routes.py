import asyncio
import json

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.schemas.route import MatrixInput, Point
from app.tools.google_routes import GoogleRoutes, MockRoutes
from app.tools.providers import ProviderError

HOTEL = Point(latitude=17.3616, longitude=78.4747)
MUSEUM = Point(latitude=17.3713, longitude=78.4804)


def google(handler):
    return GoogleRoutes(SecretStr("synthetic-test-key"), 2, httpx.MockTransport(handler))


@pytest.mark.parametrize("mode", ["DRIVE", "WALK", "BICYCLE", "TRANSIT", "TWO_WHEELER"])
def test_route_contract(mode):
    def handle(req):
        assert req.method == "POST" and req.url.path == "/directions/v2:computeRoutes"
        assert req.headers["X-Goog-FieldMask"] == "routes.distanceMeters,routes.duration"
        assert req.headers["X-Goog-Api-Key"] == "synthetic-test-key"
        assert "key" not in req.url.params
        assert json.loads(req.content) == {"origin": {"location": {"latLng": HOTEL.model_dump()}},
                                           "destination": {"location": {"latLng": MUSEUM.model_dump()}}, "travelMode": mode}
        return httpx.Response(200, json={"routes": [{"distanceMeters": 15, "duration": "2.125s"}]})
    route = asyncio.run(google(handle).route(HOTEL, MUSEUM, mode))
    assert (route.distance_meters, route.duration_seconds, route.route_status) == (15, 2.125, "available")
    assert route.retrieved_at.utcoffset().total_seconds() == 0 and route.source == "google_routes"


def test_batched_ordered_matrix_and_duplicates():
    calls = []
    def handle(req):
        calls.append(req)
        assert req.url.path == "/distanceMatrix/v2:computeRouteMatrix" and "status" in req.headers["X-Goog-FieldMask"]
        body = json.loads(req.content)
        assert len(body["origins"]) == len(body["destinations"]) == 2
        return httpx.Response(200, json=[
            {"originIndex": 1, "destinationIndex": 1, "condition": "ROUTE_NOT_FOUND"},
            {"destinationIndex": 1, "condition": "ROUTE_EXISTS", "distanceMeters": 100, "duration": "30s"},
            {"status": {"code": 8}}])
    request = MatrixInput(origins=[HOTEL, MUSEUM, HOTEL], destinations=[HOTEL, MUSEUM])
    rows = asyncio.run(google(handle).matrix(request)).rows
    assert len(calls) == 1 and rows[0] == rows[2]
    assert rows[0][0].error_code == "provider_resource_exhausted"
    assert rows[0][1].distance_meters == 100 and rows[0][1].destination == MUSEUM
    assert rows[1][0].error_code == "missing_element"
    assert rows[1][1].route_status == "unavailable" and rows[1][1].duration_seconds is None


@pytest.mark.parametrize("payload", [{}, {"routes": []}])
def test_no_route(payload):
    result = asyncio.run(google(lambda _: httpx.Response(200, json=payload)).route(HOTEL, MUSEUM, "DRIVE"))
    assert result.route_status == "unavailable" and result.distance_meters is result.duration_seconds is None


@pytest.mark.parametrize("entry", [{"duration": "1s"}, {"distanceMeters": 0, "duration": "-1s"},
                                   {"distanceMeters": True, "duration": "1s"}])
def test_malformed_measurements(entry):
    with pytest.raises(ProviderError, match="invalid_provider_response"):
        asyncio.run(google(lambda _: httpx.Response(200, json={"routes": [entry]})).route(HOTEL, MUSEUM, "WALK"))


@pytest.mark.parametrize("status,reason,code", [(429, "RATE_LIMIT_EXCEEDED", "provider_rate_limited"),
    (429, "QUOTA_EXCEEDED", "provider_quota_exhausted"), (503, "", "provider_unavailable"),
    (403, "", "provider_access_denied"), (400, "", "invalid_provider_request")])
def test_errors(status, reason, code):
    response = httpx.Response(status, json={"error": {"message": "private", "details": [{"reason": reason}]}})
    with pytest.raises(ProviderError) as exc:
        asyncio.run(google(lambda _: response).route(HOTEL, MUSEUM, "WALK"))
    assert str(exc.value) == code


def test_timeout_and_missing_key():
    def timeout(req):
        raise httpx.ReadTimeout("private")
    with pytest.raises(ProviderError, match="^provider_timeout$"):
        asyncio.run(google(timeout).route(HOTEL, MUSEUM, "WALK"))
    with pytest.raises(ProviderError, match="google_routes_unconfigured"):
        asyncio.run(GoogleRoutes(None, 1).route(HOTEL, MUSEUM, "WALK"))


def test_invalid_inputs_and_unknown_mock():
    for invalid in [{"latitude": 91, "longitude": 0}, {"longitude": -181, "latitude": 0}]:
        with pytest.raises(ValidationError):
            Point.model_validate(invalid)
    for origins, dests in [([], [HOTEL]), ([HOTEL]*11, [MUSEUM]*10)]:
        with pytest.raises(ValidationError):
            MatrixInput(origins=origins, destinations=dests)
    result = asyncio.run(MockRoutes().route(MUSEUM, HOTEL, "WALK"))
    assert result.route_status == "unavailable" and result.duration_seconds is None
