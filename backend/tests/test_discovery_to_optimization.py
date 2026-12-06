"""End-to-end integration tests for real discovery-to-optimization workflow."""

from datetime import date
from uuid import uuid4

import pytest
from pydantic import SecretStr

from app.core import config as config_mod
from app.schemas.travel import TravelRequest
from app.schemas.workflow import DecisionRequest
from app.tools import attraction_server
from app.tools.providers import ProviderError
from app.workflows.nodes import plan_itinerary_node, research_attractions, retrieve_routes
from app.workflows.runtime import WorkflowRuntime


def _hyderabad_request(**overrides) -> TravelRequest:
    base = {
        "origin": "Pune",
        "destination": "Hyderabad",
        "departure_date": date(2027, 2, 10),
        "return_date": date(2027, 2, 12),
        "travellers": 4,
        "interests": ["Historical", "Museum"],
        "budget": 30000.0,
        "currency": "INR",
    }
    base.update(overrides)
    return TravelRequest(**base)


def test_provider_readiness_never_exposes_key(monkeypatch):
    monkeypatch.setattr(config_mod.settings, "attraction_provider", "google")
    monkeypatch.setattr(config_mod.settings, "geocoding_provider", "mock")
    monkeypatch.setattr(config_mod.settings, "routes_provider", "google")
    monkeypatch.setattr(config_mod.settings, "google_maps_api_key", SecretStr("super-secret-key"))
    status = config_mod.provider_readiness()
    assert status["ready"] is True
    assert status["google_maps_api_key_configured"] is True
    assert "super-secret-key" not in str(status)

    monkeypatch.setattr(config_mod.settings, "google_maps_api_key", None)
    missing = config_mod.provider_readiness()
    assert missing["ready"] is False
    assert len(missing["issues"]) == 2


@pytest.mark.anyio
async def test_end_to_end_discovery_routes_optimization_and_hitl(clean_tables):
    workflow_runtime = WorkflowRuntime()
    await workflow_runtime.start()
    try:
        req = _hyderabad_request()
        wf_id = await workflow_runtime.start_workflow(req)
        started = (await workflow_runtime.snapshot(wf_id))["values"]
        assert started["workflow_status"] == "awaiting_review", started.get("error")
        proposal = started["proposal"]
        assert proposal is not None
        assert proposal["solver_status"] in ("optimized", "conditional", "feasible")
        assert len(proposal["visits"]) == 3
        assert len(proposal["routes"]) > 0
        assert proposal["optimization_request"] is not None

        resumed = (
            await workflow_runtime.resume(
                wf_id,
                DecisionRequest(
                    decision="approve",
                    itinerary_version=1,
                    content_hash=started["content_hash"],
                ).model_dump(mode="json"),
            )
        )["values"]
        assert resumed["workflow_status"] in ("completed", "decision_pending_resume")
        assert resumed["itinerary_version"] == 1
    finally:
        await workflow_runtime.stop()


@pytest.mark.anyio
async def test_route_provider_failure_does_not_fallback_to_mock(clean_tables, monkeypatch):
    async def failing_matrix(_request):
        raise ProviderError("google_routes_quota_exceeded")

    monkeypatch.setattr("app.workflows.nodes.compute_route_matrix", failing_matrix)
    workflow_runtime = WorkflowRuntime()
    await workflow_runtime.start()
    try:
        req = _hyderabad_request(return_date=date(2027, 2, 11))
        wf_id = await workflow_runtime.start_workflow(req)
        started = (await workflow_runtime.snapshot(wf_id))["values"]
        assert started["workflow_status"] == "failed"
        assert started["error"]["code"] == "route_provider_error"
        assert "google_routes_quota_exceeded" in started["error"]["message"]
    finally:
        await workflow_runtime.stop()


@pytest.mark.anyio
async def test_infeasible_optimization_returns_explicit_error(clean_tables, monkeypatch):
    async def unreachable_matrix(matrix_req):
        from app.schemas.route import Route, RouteMatrix
        from datetime import datetime, timezone

        routes = [
            Route(
                origin=o,
                destination=d,
                travel_mode=matrix_req.travel_mode,
                route_status="unavailable",
                distance_meters=None,
                duration_seconds=None,
                source="google_routes",
                retrieved_at=datetime.now(timezone.utc),
            )
            for o in matrix_req.origins
            for d in matrix_req.destinations
            if o != d
        ]
        return RouteMatrix(rows=[routes])

    monkeypatch.setattr("app.workflows.nodes.compute_route_matrix", unreachable_matrix)
    workflow_runtime = WorkflowRuntime()
    await workflow_runtime.start()
    try:
        req = _hyderabad_request(return_date=date(2027, 2, 11))
        wf_id = await workflow_runtime.start_workflow(req)
        started = (await workflow_runtime.snapshot(wf_id))["values"]
        assert started["workflow_status"] == "failed"
        assert started["error"]["code"] in ("optimization_infeasible", "optimization_incomplete")
        assert started["proposal"] is None
    finally:
        await workflow_runtime.stop()


@pytest.mark.anyio
async def test_duplicate_attraction_ids_are_deduplicated(clean_tables, monkeypatch):
    async def dup_research(_inp):
        return {
            "destination": "Hyderabad",
            "attractions": [
                {
                    "place_id": "hyd_dup",
                    "name": "Charminar",
                    "latitude": 17.3616,
                    "longitude": 78.4747,
                    "category": "Historical",
                    "opening_hours_status": "not_verified",
                    "source": "mock_fixture",
                },
                {
                    "place_id": "hyd_dup",
                    "name": "Charminar Duplicate",
                    "latitude": 17.3616,
                    "longitude": 78.4747,
                    "category": "Historical",
                    "opening_hours_status": "not_verified",
                    "source": "mock_fixture",
                },
            ],
            "summary": "dup test",
        }

    monkeypatch.setattr("app.workflows.nodes.run_bounded_attraction_research", dup_research)
    workflow_runtime = WorkflowRuntime()
    await workflow_runtime.start()
    try:
        req = _hyderabad_request()
        wf_id = await workflow_runtime.start_workflow(req)
        started = (await workflow_runtime.snapshot(wf_id))["values"]
        assert started["workflow_status"] == "awaiting_review", started.get("error")
        assert len(started["proposal"]["visits"]) == 1
    finally:
        await workflow_runtime.stop()


@pytest.mark.anyio
async def test_google_places_mocked_http_discovery_to_optimization(clean_tables, monkeypatch):
    import json
    import httpx
    from app.schemas.attraction import AttractionSearchResult
    from app.schemas.travel import HotelOrigin, TripCostInputs
    from app.tools.google_places import GooglePlaces
    from app.db.engine import async_session_factory
    from app.db.models.planned_visit import PlannedVisit
    from sqlalchemy import select

    places_payload = {
        "places": [
            {
                "id": "hyd_g1",
                "displayName": {"text": "Charminar"},
                "location": {"latitude": 17.3616, "longitude": 78.4747},
                "addressComponents": [{"longText": "India", "types": ["country"]}],
                "primaryType": "historical_landmark",
                "businessStatus": "OPERATIONAL",
                "utcOffsetMinutes": 330,
                "rating": 4.5,
                "userRatingCount": 12000,
                "regularOpeningHours": {
                    "periods": [
                        {
                            "open": {"day": d, "hour": 9, "minute": 30},
                            "close": {"day": d, "hour": 17, "minute": 30},
                        }
                        for d in range(7)
                    ]
                },
            },
            {
                "id": "hyd_g2",
                "displayName": {"text": "Salar Jung Museum"},
                "location": {"latitude": 17.3713, "longitude": 78.4804},
                "addressComponents": [{"longText": "India", "types": ["country"]}],
                "primaryType": "museum",
                "businessStatus": "OPERATIONAL",
                "utcOffsetMinutes": 330,
                "rating": 4.6,
                "userRatingCount": 9500,
                "regularOpeningHours": {
                    "periods": [
                        {
                            "open": {"day": d, "hour": 10, "minute": 0},
                            "close": {"day": d, "hour": 17, "minute": 0},
                        }
                        for d in range(7)
                    ]
                },
            },
            {
                "id": "hyd_g3",
                "displayName": {"text": "Golconda Fort"},
                "location": {"latitude": 17.3833, "longitude": 78.4011},
                "addressComponents": [{"longText": "India", "types": ["country"]}],
                "primaryType": "historical_landmark",
                "businessStatus": "OPERATIONAL",
                "utcOffsetMinutes": 330,
                "rating": 4.7,
                "userRatingCount": 18000,
                "regularOpeningHours": {
                    "periods": [
                        {
                            "open": {"day": d, "hour": 9, "minute": 0},
                            "close": {"day": d, "hour": 17, "minute": 30},
                        }
                        for d in range(7)
                    ]
                },
            },
        ]
    }

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/places:searchText"
        body = json.loads(req.content)
        assert body["regionCode"] == "IN"
        return httpx.Response(200, json=places_payload)

    places_client = GooglePlaces(
        SecretStr("synthetic-places-key"),
        ttl=60,
        transport=httpx.MockTransport(handler),
    )

    async def mocked_discover(destination: str, interests: list[str]) -> AttractionSearchResult:
        return await places_client.search(destination, interests, None, None, None)

    monkeypatch.setattr("app.agents.discovery.discover_attractions", mocked_discover)

    workflow_runtime = WorkflowRuntime()
    await workflow_runtime.start()
    try:
        req = _hyderabad_request(
            hotel=HotelOrigin(
                name="Banjara Hills Hotel",
                latitude=17.4126,
                longitude=78.4480,
                check_in_date=date(2027, 2, 10),
                check_out_date=date(2027, 2, 12),
                provenance="user_provided",
                estimated_nightly_cost_paise=250000,
                cost_provenance="quoted",
            ),
            cost_inputs=TripCostInputs(
                transport_paise=120000,
                transport_provenance="quoted",
                meals_paise=150000,
                meals_provenance="estimated",
                other_paise=30000,
                other_provenance="confirmed",
            ),
        )
        wf_id = await workflow_runtime.start_workflow(req)
        started = (await workflow_runtime.snapshot(wf_id))["values"]
        assert started["workflow_status"] == "awaiting_review", started.get("error")
        proposal = started["proposal"]
        assert proposal["is_mock_data"] is False
        assert proposal["solver_optimality"] == "optimal"
        assert proposal["budget_confidence"] == "conditional"
        assert proposal["budget_breakdown"] is not None
        assert proposal["budget_breakdown"]["known_subtotal_paise"] == 650000
        assert proposal["budget_breakdown"]["estimated_subtotal_paise"] == 150000
        assert proposal["hotel_origin"]["name"] == "Banjara Hills Hotel"
        assert all(v["source"] == "google_places" for v in proposal["visits"])
        assert all(v["opening_hours_status"] == "verified" for v in proposal["visits"])

        async with async_session_factory() as session:
            planned = (
                await session.scalars(
                    select(PlannedVisit).where(PlannedVisit.workflow_id == wf_id)
                )
            ).all()
            assert len(planned) == 3
            assert all(p.start_time is not None and p.duration_minutes == 90 for p in planned)
    finally:
        await workflow_runtime.stop()


@pytest.mark.anyio
async def test_discover_attractions_forwards_env_and_category(monkeypatch):
    from types import SimpleNamespace
    from app.agents import discovery

    captured: dict = {}

    class FakeClient:
        def __init__(self, params):
            captured["params"] = params

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def call_tool(self, tool_name, arguments):
            captured["tool_name"] = tool_name
            captured["arguments"] = arguments
            return SimpleNamespace(
                is_error=False,
                structured_content={
                    "destination": "Hyderabad",
                    "attractions": [
                        {
                            "place_id": "hyd_g2",
                            "name": "Salar Jung Museum",
                            "latitude": 17.3713,
                            "longitude": 78.4804,
                            "category": "museum",
                            "opening_hours_status": "verified",
                            "source": "google_places",
                        }
                    ],
                    "is_mock": False,
                },
            )

    monkeypatch.setattr(config_mod.settings, "attraction_provider", "google")
    monkeypatch.setattr(config_mod.settings, "places_cache_ttl_seconds", 120)
    monkeypatch.setattr(config_mod.settings, "google_maps_api_key", SecretStr("synthetic-secret-key"))
    monkeypatch.setenv("PYTHONPATH", "custom_pythonpath_entry")
    monkeypatch.setattr(discovery, "Client", FakeClient)

    result = await discovery.discover_attractions("Hyderabad", ["art"], category="museums")
    assert result.is_mock is False
    assert [a.place_id for a in result.attractions] == ["hyd_g2"]
    assert captured["tool_name"] == "search_attractions"
    assert captured["arguments"] == {
        "destination": "Hyderabad",
        "interests": ["art"],
        "category": "museums",
    }
    env = captured["params"].env
    assert env["ATTRACTION_PROVIDER"] == "google"
    assert env["PLACES_CACHE_TTL_SECONDS"] == "120"
    assert env["GOOGLE_MAPS_API_KEY"] == "synthetic-secret-key"
    assert env["PYTHONPATH"] == "custom_pythonpath_entry"


@pytest.mark.anyio
async def test_retrieve_routes_omits_missing_hotel_coords_and_chunks_large_matrix(monkeypatch):
    from datetime import datetime, timezone
    from app.schemas.route import Route, RouteMatrix
    from app.schemas.travel import HotelOrigin

    calls: list[tuple[int, int]] = []

    async def fake_matrix(matrix_req):
        calls.append((len(matrix_req.origins), len(matrix_req.destinations)))
        now = datetime.now(timezone.utc)
        rows = [
            [
                Route(
                    origin=o,
                    destination=d,
                    travel_mode=matrix_req.travel_mode,
                    distance_meters=1000 if o != d else 0,
                    duration_seconds=300.0 if o != d else 0.0,
                    route_status="available",
                    source="mock_fixture",
                    retrieved_at=now,
                )
                for d in matrix_req.destinations
            ]
            for o in matrix_req.origins
        ]
        return RouteMatrix(rows=rows)

    monkeypatch.setattr("app.workflows.nodes.compute_route_matrix", fake_matrix)

    # 1) Hotel without coordinates must be omitted without inventing coordinates.
    req_no_coords = _hyderabad_request(
        hotel=HotelOrigin(name="Mystery Hotel", latitude=None, longitude=None)
    )
    state_no_coords = {
        "workflow_id": str(uuid4()),
        "request": req_no_coords.model_dump(mode="json"),
        "research": {
            "attractions": [
                {
                    "place_id": "p1",
                    "name": "P1",
                    "latitude": 17.3616,
                    "longitude": 78.4747,
                    "category": "Historical",
                    "opening_hours_status": "not_verified",
                    "source": "mock_fixture",
                },
                {
                    "place_id": "p2",
                    "name": "P2",
                    "latitude": 17.3713,
                    "longitude": 78.4804,
                    "category": "Museum",
                    "opening_hours_status": "not_verified",
                    "source": "mock_fixture",
                },
            ]
        },
    }
    res_no_coords = await retrieve_routes(state_no_coords)
    assert res_no_coords["workflow_status"] == "routes_retrieved"
    assert calls == [(2, 2)]
    assert len(res_no_coords["routes"]) == 4

    # 2) >10 points must be tiled into <=10x<=10 chunks and merged into a flat list.
    calls.clear()
    many_attractions = [
        {
            "place_id": f"p_{i}",
            "name": f"Place {i}",
            "latitude": 17.30 + i * 0.01,
            "longitude": 78.40 + i * 0.01,
            "category": "Historical",
            "opening_hours_status": "not_verified",
            "source": "mock_fixture",
        }
        for i in range(12)
    ]
    state_large = {
        "workflow_id": str(uuid4()),
        "request": _hyderabad_request().model_dump(mode="json"),
        "research": {"attractions": many_attractions},
    }
    res_large = await retrieve_routes(state_large)
    assert res_large["workflow_status"] == "routes_retrieved"
    assert calls == [(10, 10), (10, 2), (2, 10), (2, 2)]
    assert len(res_large["routes"]) == 144


@pytest.mark.anyio
async def test_hitl_modify_with_google_places_hotel_origin_and_cost_inputs(clean_tables, monkeypatch):
    import json
    import httpx
    from sqlalchemy import select
    from app.db.engine import async_session_factory
    from app.db.models.itinerary_version import ItineraryVersion
    from app.db.models.planned_visit import PlannedVisit
    from app.schemas.attraction import AttractionSearchResult
    from app.schemas.travel import HotelOrigin, TripCostInputs
    from app.tools.google_places import GooglePlaces

    places_payload = {
        "places": [
            {
                "id": "hyd_g1",
                "displayName": {"text": "Charminar"},
                "location": {"latitude": 17.3616, "longitude": 78.4747},
                "addressComponents": [{"longText": "India", "types": ["country"]}],
                "primaryType": "historical_landmark",
                "businessStatus": "OPERATIONAL",
                "utcOffsetMinutes": 330,
                "regularOpeningHours": {
                    "periods": [
                        {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 17, "minute": 30}}
                        for d in range(7)
                    ]
                },
            },
            {
                "id": "hyd_g2",
                "displayName": {"text": "Salar Jung Museum"},
                "location": {"latitude": 17.3713, "longitude": 78.4804},
                "addressComponents": [{"longText": "India", "types": ["country"]}],
                "primaryType": "museum",
                "businessStatus": "OPERATIONAL",
                "utcOffsetMinutes": 330,
                "regularOpeningHours": {
                    "periods": [
                        {"open": {"day": d, "hour": 10, "minute": 0}, "close": {"day": d, "hour": 17, "minute": 0}}
                        for d in range(7)
                    ]
                },
            },
            {
                "id": "hyd_g3",
                "displayName": {"text": "Golconda Fort"},
                "location": {"latitude": 17.3833, "longitude": 78.4011},
                "addressComponents": [{"longText": "India", "types": ["country"]}],
                "primaryType": "historical_landmark",
                "businessStatus": "OPERATIONAL",
                "utcOffsetMinutes": 330,
                "regularOpeningHours": {
                    "periods": [
                        {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 17, "minute": 30}}
                        for d in range(7)
                    ]
                },
            },
        ]
    }

    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=places_payload)

    places_client = GooglePlaces(SecretStr("synthetic-places-key"), ttl=0, transport=httpx.MockTransport(handler))

    async def mocked_discover(destination: str, interests: list[str]) -> AttractionSearchResult:
        return await places_client.search(destination, interests, None, None, None)

    monkeypatch.setattr("app.agents.discovery.discover_attractions", mocked_discover)

    workflow_runtime = WorkflowRuntime()
    await workflow_runtime.start()
    try:
        req = _hyderabad_request(
            hotel=HotelOrigin(
                name="Banjara Hills Hotel",
                latitude=17.4126,
                longitude=78.4480,
                check_in_date=date(2027, 2, 10),
                check_out_date=date(2027, 2, 12),
                provenance="user_provided",
                estimated_nightly_cost_paise=250000,
                cost_provenance="quoted",
            ),
            cost_inputs=TripCostInputs(
                transport_paise=120000,
                transport_provenance="quoted",
                meals_paise=150000,
                meals_provenance="estimated",
                other_paise=30000,
                other_provenance="confirmed",
            ),
        )
        wf_id = await workflow_runtime.start_workflow(req)
        started = (await workflow_runtime.snapshot(wf_id))["values"]
        assert started["workflow_status"] == "awaiting_review"

        # Verify v1 PlannedVisit start_time and duration_minutes persisted in PostgreSQL
        async with async_session_factory() as session:
            v1_rows = (
                await session.scalars(
                    select(PlannedVisit).where(PlannedVisit.workflow_id == wf_id, PlannedVisit.version == 1)
                )
            ).all()
            assert len(v1_rows) == 3
            assert all(r.start_time is not None and r.duration_minutes == 90 for r in v1_rows)

        # Perform HITL modify via decisions.record_decision + resume
        from app.db.engine import async_session_factory as _sf
        from app.services.decisions import record_decision

        mod_decision = DecisionRequest(
            itinerary_version=1,
            content_hash=started["content_hash"],
            decision="modify",
            feedback="hyd_g3, hyd_g1",
        )
        async with _sf() as session:
            await record_decision(session, wf_id, mod_decision)
        resumed = (await workflow_runtime.resume(wf_id, mod_decision.model_dump(mode="json")))["values"]
        assert resumed["workflow_status"] == "awaiting_review"
        assert resumed["itinerary_version"] == 2
        v2_prop = resumed["proposal"]
        assert v2_prop["is_mock_data"] is False
        assert [v["place_id"] for v in v2_prop["visits"]] == ["hyd_g3", "hyd_g1"]
        assert v2_prop["hotel_origin"]["name"] == "Banjara Hills Hotel"
        assert v2_prop["budget_breakdown"]["known_subtotal_paise"] == 650000
        assert v2_prop["budget_breakdown"]["estimated_subtotal_paise"] == 150000

        async with async_session_factory() as session:
            v2_ver = await session.get(ItineraryVersion, (wf_id, 2))
            assert v2_ver is not None
            assert v2_ver.proposal["is_mock_data"] is False
    finally:
        await workflow_runtime.stop()
