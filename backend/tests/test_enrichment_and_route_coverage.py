"""Milestone 7.4: Offline tests for attraction enrichment, directed route coverage, and typed modifications."""

import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport
from pydantic import SecretStr

from app.main import app
from app.schemas.attraction import Attraction, FieldProvenance, Hours
from app.schemas.route import Point, Route
from app.services import decisions as decisions_service
from app.services.enrichment import AttractionEnrichmentError, enrich_attraction
from app.services.route_coverage import RouteCoverageError, ensure_directed_route_coverage
from app.tools.openrouteservice import OpenRouteService
from app.tools.serpapi_places import SerpApiPlacesProvider
from app.workflows.runtime import WorkflowRuntime

TRIP_PAYLOAD = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-01-10",
    "return_date": "2027-01-12",
    "travellers": 2,
    "interests": [],
    "budget": 30000,
    "currency": "INR",
}


def _verified_existing() -> Attraction:
    now = datetime(2027, 1, 1, 8, 0, tzinfo=UTC)
    return Attraction(
        place_id="hyd_existing",
        name="Charminar",
        latitude=17.3616,
        longitude=78.4747,
        category="historical_landmark",
        canonical_category="historical landmarks",
        opening_hours_status="verified",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 17, "minute": 0}}
                for d in range(7)
            ]
        ),
        visit_duration_minutes=90,
        rating=4.6,
        source="google_places",
        source_retrieved_at=now,
        data_completeness="complete",
        field_provenance={
            "place_identity": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "coordinates": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "opening_hours": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "visit_duration": FieldProvenance(status="user_provided", source="user", retrieved_at=now),
        },
    )


@pytest.mark.anyio
async def test_attraction_enrichment_success_and_missing_fields() -> None:
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "local_results": [
                    {
                        "place_id": "serp_birla_1",
                        "title": "Birla Mandir",
                        "address": "Hill Fort Rd, Hyderabad",
                        "gps_coordinates": {"latitude": 17.4062, "longitude": 78.4691},
                        "type": "Hindu temple",
                        "rating": 4.7,
                        "reviews": 15200,
                    }
                ]
            },
        )

    provider = SerpApiPlacesProvider(
        SecretStr("test-serp-key"), transport=httpx.MockTransport(handler)
    )
    attr, is_new = await enrich_attraction(
        query="Birla Mandir",
        destination="Hyderabad",
        attraction_provider=provider,
    )
    assert is_new is True
    assert attr.place_id == "serp_birla_1"
    assert attr.name == "Birla Mandir"
    assert attr.latitude == pytest.approx(17.4062)
    assert attr.longitude == pytest.approx(78.4691)
    assert attr.canonical_category == "religious sites"
    assert attr.rating == pytest.approx(4.7)
    assert attr.review_count == 15200
    assert attr.opening_hours_status == "unavailable"
    assert attr.visit_duration_minutes is None
    assert attr.field_provenance["visit_duration"].status == "unknown"
    assert attr.data_completeness == "partial"


@pytest.mark.anyio
async def test_enrichment_deduplication_preserves_better_existing_data() -> None:
    existing = _verified_existing()
    called = False

    class _ShouldNotBeCalled:
        async def search(self, *args, **kwargs):
            nonlocal called
            called = True
            raise AssertionError("Should not call provider for existing place")

        async def details(self, *args, **kwargs):
            nonlocal called
            called = True
            raise AssertionError("Should not call provider for existing place")

        async def nearby(self, *args, **kwargs):
            raise AssertionError("Should not call provider")

    # Match by canonical place_id
    dup_by_id, is_new = await enrich_attraction(
        place_id="hyd_existing",
        existing_attractions=[existing],
        attraction_provider=_ShouldNotBeCalled(),  # type: ignore[arg-type]
    )
    assert is_new is False
    assert dup_by_id.opening_hours_status == "verified"
    assert dup_by_id.visit_duration_minutes == 90
    assert called is False

    # Match by normalized name
    dup_by_name, is_new2 = await enrich_attraction(
        query="  charminar ",
        existing_attractions=[existing],
        attraction_provider=_ShouldNotBeCalled(),  # type: ignore[arg-type]
    )
    assert is_new2 is False
    assert dup_by_name.place_id == "hyd_existing"


@pytest.mark.anyio
async def test_enrichment_rejects_missing_or_invalid_coordinates_and_provider_errors() -> None:
    def missing_coords(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"local_results": [{"place_id": "bad_1", "title": "No Coords"}]},
        )

    p_missing = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(missing_coords)
    )
    with pytest.raises(AttractionEnrichmentError) as exc_missing:
        await enrich_attraction(query="No Coords", attraction_provider=p_missing)
    assert exc_missing.value.code == "place_not_found"

    def invalid_coords(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "local_results": [
                    {
                        "place_id": "bad_2",
                        "title": "Bad Coords",
                        "gps_coordinates": {"latitude": 195.0, "longitude": 78.4},
                    }
                ]
            },
        )

    p_invalid = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(invalid_coords)
    )
    with pytest.raises(AttractionEnrichmentError):
        await enrich_attraction(query="Bad Coords", attraction_provider=p_invalid)

    def timeout_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=req)

    p_timeout = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(timeout_handler)
    )
    with pytest.raises(AttractionEnrichmentError) as exc_to:
        await enrich_attraction(query="Charminar", attraction_provider=p_timeout)
    assert exc_to.value.code == "provider_timeout"

    def auth_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid key"})

    p_auth = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(auth_handler)
    )
    with pytest.raises(AttractionEnrichmentError) as exc_auth:
        await enrich_attraction(query="Charminar", attraction_provider=p_auth)
    assert exc_auth.value.code == "provider_access_denied"


@pytest.mark.anyio
async def test_directed_route_coverage_uses_ors_order_directionality_and_caching() -> None:
    p1 = Point(latitude=17.3616, longitude=78.4747)
    p2 = Point(latitude=17.4062, longitude=78.4691)
    now = datetime(2027, 1, 1, 8, 0, tzinfo=UTC)

    # Pre-cache ONLY A -> B. B -> A must still be requested!
    cached_a_to_b = Route(
        origin=p1,
        destination=p2,
        travel_mode="DRIVE",
        distance_meters=5200,
        duration_seconds=780.0,
        route_status="available",
        source="openrouteservice",
        retrieved_at=now,
    )

    seen_bodies: list[dict] = []

    def ors_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.read().decode("utf-8"))
        seen_bodies.append(body)
        # Verify ORS [longitude, latitude] coordinate ordering
        for coord in body["locations"]:
            assert coord[0] > 70.0 and coord[1] < 25.0
        # Return asymmetric directed matrix
        s_len = len(body["sources"])
        d_len = len(body["destinations"])
        distances = [[4800 for _ in range(d_len)] for _ in range(s_len)]
        durations = [[690.0 for _ in range(d_len)] for _ in range(s_len)]
        return httpx.Response(200, json={"distances": distances, "durations": durations})

    ors = OpenRouteService(SecretStr("ors-key"), transport=httpx.MockTransport(ors_handler))
    routes = await ensure_directed_route_coverage(
        [cached_a_to_b],
        [p1, p2],
        "DRIVE",
        routes_provider=ors,
    )
    assert len(seen_bodies) == 1
    by_pair = {
        (r.origin.latitude, r.origin.longitude, r.destination.latitude, r.destination.longitude): r
        for r in routes
    }
    assert by_pair[(p1.latitude, p1.longitude, p2.latitude, p2.longitude)].duration_seconds == 780.0
    assert by_pair[(p2.latitude, p2.longitude, p1.latitude, p1.longitude)].duration_seconds == 690.0

    # Calling again with both directions cached should make zero provider calls
    routes_again = await ensure_directed_route_coverage(
        routes,
        [p1, p2],
        "DRIVE",
        routes_provider=ors,
    )
    assert len(seen_bodies) == 1
    assert len(routes_again) == 2


@pytest.mark.anyio
async def test_partial_or_missing_route_response_rejected_without_fabrication() -> None:
    p1 = Point(latitude=17.3616, longitude=78.4747)
    p2 = Point(latitude=17.4062, longitude=78.4691)

    def partial_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.read().decode("utf-8"))
        locs = body["locations"]
        distances = []
        durations = []
        for s_idx in body["sources"]:
            d_row = []
            t_row = []
            for d_idx in body["destinations"]:
                if s_idx == d_idx:
                    d_row.append(0)
                    t_row.append(0.0)
                elif abs(locs[s_idx][1] - p1.latitude) < 1e-4:
                    # p1 -> p2 succeeds
                    d_row.append(5000)
                    t_row.append(600.0)
                else:
                    # p2 -> p1 is unavailable (None)
                    d_row.append(None)
                    t_row.append(None)
            distances.append(d_row)
            durations.append(t_row)
        return httpx.Response(200, json={"distances": distances, "durations": durations})

    ors = OpenRouteService(SecretStr("ors-key"), transport=httpx.MockTransport(partial_handler))
    with pytest.raises(RouteCoverageError) as exc_partial:
        await ensure_directed_route_coverage([], [p1, p2], "DRIVE", routes_provider=ors)
    assert exc_partial.value.code == "route_coverage_incomplete"
    assert len(exc_partial.value.missing_route_pairs) == 1
    assert exc_partial.value.missing_route_pairs[0]["origin"]["latitude"] == pytest.approx(p2.latitude)


async def _create_ready_trip(client: httpx.AsyncClient) -> tuple[str, str, dict]:
    created = await client.post("/api/trips", json=TRIP_PAYLOAD)
    assert created.status_code == 202
    body = created.json()
    trip_id = body["trip_id"]
    token = body["access_token"]
    headers = {"X-Trip-Access-Token": token}
    for _ in range(80):
        res = await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)
        wf = res.json()
        if wf["status"] == "awaiting_review":
            return trip_id, token, wf
        await asyncio.sleep(0.05)
    raise AssertionError("Workflow did not reach awaiting_review")


@pytest.mark.anyio
async def test_typed_modifications_api_enriches_routes_cpsat_and_rolls_back_on_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def serp_handler(req: httpx.Request) -> httpx.Response:
        q = str(req.url.params.get("q", ""))
        if "Birla" in q:
            return httpx.Response(
                200,
                json={
                    "local_results": [
                        {
                            "place_id": "serp_birla_1",
                            "title": "Birla Mandir",
                            "address": "Hill Fort Rd, Hyderabad",
                            "gps_coordinates": {"latitude": 17.4062, "longitude": 78.4691},
                            "type": "Hindu temple",
                            "hours": "Open 7:00 AM - 8:30 PM",
                            "rating": 4.7,
                            "reviews": 15200,
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"local_results": []})

    def ors_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.read().decode("utf-8"))
        s_len = len(body["sources"])
        d_len = len(body["destinations"])
        return httpx.Response(
            200,
            json={
                "distances": [[4200 for _ in range(d_len)] for _ in range(s_len)],
                "durations": [[600.0 for _ in range(d_len)] for _ in range(s_len)],
            },
        )

    serp = SerpApiPlacesProvider(SecretStr("k"), transport=httpx.MockTransport(serp_handler))
    ors = OpenRouteService(SecretStr("k"), transport=httpx.MockTransport(ors_handler))

    from app.services import enrichment as enrichment_mod
    from app.services import route_coverage as route_cov_mod

    monkeypatch.setattr(enrichment_mod, "get_attraction_provider", lambda: serp)
    monkeypatch.setattr(route_cov_mod, "get_routes_provider", lambda: ors)

    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}
            wf_id = wf["workflow_id"]
            v1_hash = wf["content_hash"]

            # 1. Failed enrichment (unknown place) rolls back cleanly with 422
            bad_add = await client.post(
                f"/api/workflows/{wf_id}/decisions",
                headers=headers,
                json={
                    "itinerary_version": 1,
                    "content_hash": v1_hash,
                    "decision": "modify",
                    "feedback": "Add nonexistent place",
                    "modifications": [{"operation": "add", "query": "Unknown Atlantis"}],
                },
            )
            assert bad_add.status_code == 422
            assert bad_add.json()["error"]["code"] == "place_not_found"

            still_v1 = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
            assert still_v1["itinerary_version"] == 1
            assert still_v1["status"] == "awaiting_review"

            # 2. Successful typed add modification -> enriches Birla Mandir, retrieves ORS routes, runs CP-SAT
            ok_add = await client.post(
                f"/api/workflows/{wf_id}/decisions",
                headers=headers,
                json={
                    "itinerary_version": 1,
                    "content_hash": v1_hash,
                    "decision": "modify",
                    "feedback": "Please add Birla Mandir for 60 minutes",
                    "modifications": [
                        {
                            "operation": "add",
                            "query": "Birla Mandir",
                            "visit_minutes": 60,
                            "pin": True,
                        }
                    ],
                },
            )
            assert ok_add.status_code == 200

            v2_wf = None
            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 2:
                    v2_wf = cur
                    break
                await asyncio.sleep(0.05)
            assert v2_wf is not None
            visit_ids = {v["place_id"] for v in v2_wf["proposal"]["visits"]}
            assert "serp_birla_1" in visit_ids
            assert "serp_birla_1" in v2_wf["proposal"]["optimization_request"]["mandated_place_ids"]
            assert v2_wf["proposal"]["solver_optimality"] == "optimal"
    finally:
        await runtime.stop()
