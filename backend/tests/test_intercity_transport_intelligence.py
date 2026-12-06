"""Milestone 7.7: Offline tests for intercity transport discovery, ranking, transfers, budget, and HITL."""

import asyncio
import json
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from httpx import ASGITransport
from pydantic import SecretStr, ValidationError

from app.db.engine import async_session_factory
from app.db.models.trip_transport import TripTransportCandidate
from app.main import app
from app.schemas.route import Point
from app.schemas.transport import (
    FlightCandidate,
    TransportSearchCriteria,
)
from app.schemas.travel import HotelOrigin, TravelRequest
from app.services.opening_windows import INDIA_TZ
from app.services.transport_intelligence import (
    rank_transport_options,
    search_intercity_transport,
)
from app.services.transport_transfers import estimate_terminal_transfers
from app.tools.google_geocoding import GoogleGeocodingProvider
from app.tools.openrouteservice import OpenRouteService
from app.tools.providers import ProviderError
from app.tools.transport_providers import (
    MockBusProvider,
    MockTrainProvider,
    SerpApiFlightsProvider,
    UnconfiguredBusProvider,
    UnconfiguredTrainProvider,
)
from app.workflows.runtime import WorkflowRuntime

TRIP_PAYLOAD = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-03-10",
    "return_date": "2027-03-12",
    "travellers": 2,
    "interests": ["Historical"],
    "budget": 30000.0,
    "currency": "INR",
}


@pytest.mark.anyio
async def test_serpapi_flights_normalization_validation_and_errors() -> None:
    calls = 0

    def flights_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "best_flights": [
                    {
                        "flights": [
                            {
                                "airline": "IndiGo",
                                "flight_number": "6E 412",
                                "departure_airport": {"id": "PNQ", "time": "2027-03-10 08:00"},
                                "arrival_airport": {"id": "HYD", "time": "2027-03-10 09:15"},
                                "duration": 75,
                                "legroom": "30 in",
                            }
                        ],
                        "total_duration": 75,
                        "price": 4500,
                    }
                ],
                "other_flights": [
                    {
                        "flights": [
                            {
                                "airline": "Air India",
                                "flight_number": "AI 510",
                                "departure_airport": {"id": "PNQ", "time": "2027-03-10 14:00"},
                                "arrival_airport": {"id": "BOM", "time": "2027-03-10 15:00"},
                            },
                            {
                                "airline": "Air India",
                                "flight_number": "AI 512",
                                "departure_airport": {"id": "BOM", "time": "2027-03-10 16:30"},
                                "arrival_airport": {"id": "HYD", "time": "2027-03-10 17:45"},
                            },
                        ],
                        "layovers": [{"id": "BOM", "duration": 90}],
                        "total_duration": 225,
                    }
                ],
            },
        )

    prov = SerpApiFlightsProvider(
        SecretStr("k"), ttl=60, transport=httpx.MockTransport(flights_handler)
    )
    res = await prov.search_flights("Pune", "Hyderabad", date(2027, 3, 10), 2)
    assert len(res) == 2
    assert res[0].departure_time.tzinfo is not None
    assert res[0].fare_paise == 450000
    assert res[0].price_verification == "provider_reported"
    assert res[0].is_booking_confirmed is False
    assert res[1].stops == 1
    assert res[1].fare_paise is None
    assert res[1].price_verification == "unavailable"

    # Cached second call
    await prov.search_flights("Pune", "Hyderabad", date(2027, 3, 10), 2)
    assert calls == 1

    # Timeout & 401 handling
    def timeout_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=req)

    with pytest.raises(ProviderError, match="provider_timeout"):
        await SerpApiFlightsProvider(
            SecretStr("k"), transport=httpx.MockTransport(timeout_handler)
        ).search_flights("Pune", "Hyderabad", date(2027, 3, 10), 1)

    with pytest.raises(ProviderError, match="provider_access_denied"):
        await SerpApiFlightsProvider(
            SecretStr("k"),
            transport=httpx.MockTransport(lambda _r: httpx.Response(401)),
        ).search_flights("Pune", "Hyderabad", date(2027, 3, 10), 1)


def test_transport_schema_rejects_naive_timestamps_and_mismatched_fare() -> None:
    with pytest.raises(ValidationError):
        FlightCandidate(
            candidate_id="bad_1",
            provider="test",
            airline="IndiGo",
            flight_number="6E 1",
            departure_airport="PNQ",
            arrival_airport="HYD",
            departure_time=datetime(2027, 3, 10, 8, 0),  # naive!
            arrival_time=datetime(2027, 3, 10, 9, 0, tzinfo=INDIA_TZ),
            duration_minutes=60,
            source="test",
            retrieved_at=datetime.now(UTC),
        )

    # Incompatible currency penalized in ranking
    inr_flt = FlightCandidate(
        candidate_id="f_inr",
        provider="test",
        airline="IndiGo",
        flight_number="6E 1",
        departure_airport="PNQ",
        arrival_airport="HYD",
        departure_time=datetime(2027, 3, 10, 8, 0, tzinfo=INDIA_TZ),
        arrival_time=datetime(2027, 3, 10, 9, 15, tzinfo=INDIA_TZ),
        duration_minutes=75,
        fare_paise=450000,
        currency="INR",
        availability_status="available",
        price_verification="provider_reported",
        source="test",
        retrieved_at=datetime.now(UTC),
    )
    usd_flt = inr_flt.model_copy(update={"candidate_id": "f_usd", "currency": "USD", "fare_paise": 5000})
    ranked = rank_transport_options([usd_flt, inr_flt], currency="INR")
    assert ranked[0].candidate.candidate_id == "f_inr"
    assert any("Currency mismatch" in p for p in ranked[1].penalties)


@pytest.mark.anyio
async def test_partial_provider_failure_keeps_flights_usable() -> None:
    trip = TravelRequest.model_validate(TRIP_PAYLOAD)
    res = await search_intercity_transport(
        TransportSearchCriteria(modes=["flight", "train", "bus"]),
        trip=trip,
        train_provider=UnconfiguredTrainProvider(),
        bus_provider=UnconfiguredBusProvider(),
    )
    statuses = {s.mode: s.status for s in res.category_statuses}
    assert statuses["flight"] == "ok"
    assert statuses["train"] == "unimplemented"
    assert statuses["bus"] == "unimplemented"
    assert len(res.ranked_options) == 1
    assert res.ranked_options[0].candidate.mode == "flight"


@pytest.mark.anyio
async def test_ground_transfer_geocoding_and_incomplete_without_hotel_coords() -> None:
    flt = FlightCandidate(
        candidate_id="f_1",
        provider="mock",
        airline="IndiGo",
        flight_number="6E 412",
        departure_airport="PNQ",
        arrival_airport="HYD",
        departure_time=datetime(2027, 3, 10, 8, 0, tzinfo=INDIA_TZ),
        arrival_time=datetime(2027, 3, 10, 9, 15, tzinfo=INDIA_TZ),
        duration_minutes=75,
        source="mock_fixture",
        retrieved_at=datetime.now(UTC),
    )

    # Without hotel coordinates -> incomplete without fabrication
    inc = await estimate_terminal_transfers(flt, destination="Hyderabad", hotel=None)
    assert inc.status == "incomplete"
    assert inc.total_duration_minutes is None

    # With hotel coordinates + mocked geocoder & ORS -> complete directed legs
    geocoder = GoogleGeocodingProvider(
        SecretStr("k"),
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "formatted_address": "RGIA Airport, Hyderabad",
                            "geometry": {"location": {"lat": 17.2403, "lng": 78.4294}},
                        }
                    ]
                },
            )
        ),
    )

    def ors_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.read().decode("utf-8"))
        s_len = len(body["sources"])
        d_len = len(body["destinations"])
        return httpx.Response(
            200,
            json={
                "distances": [[22000 for _ in range(d_len)] for _ in range(s_len)],
                "durations": [[2100.0 for _ in range(d_len)] for _ in range(s_len)],
            },
        )

    ors = OpenRouteService(SecretStr("k"), transport=httpx.MockTransport(ors_handler))
    hotel = HotelOrigin(name="Taj Krishna", latitude=17.4126, longitude=78.4480)
    comp = await estimate_terminal_transfers(
        flt, destination="Hyderabad", hotel=hotel, geocoder=geocoder, routes_provider=ors
    )
    assert comp.status == "complete"
    assert len(comp.legs) == 2
    assert comp.total_duration_minutes == 70.0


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
async def test_transport_api_selection_budget_date_conflict_and_conversation() -> None:
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}

            # 1. Search flights, trains, buses via REST
            s_res = await client.post(
                f"/api/trips/{trip_id}/transport/search",
                headers=headers,
                json={"modes": ["flight", "train", "bus"]},
            )
            assert s_res.status_code == 200
            assert len(s_res.json()["ranked_options"]) == 3

            cands = (
                await client.get(
                    f"/api/trips/{trip_id}/transport/candidates", headers=headers
                )
            ).json()
            assert len(cands) == 3
            flt_row = next(c for c in cands if c["mode"] == "flight")

            # 2. Select flight -> updates budget without claiming booking
            sel = await client.post(
                f"/api/trips/{trip_id}/transport/{flt_row['id']}/select",
                headers=headers,
            )
            assert sel.status_code == 200
            sel_body = sel.json()
            assert sel_body["status"] == "selected"
            assert sel_body["is_booking_confirmed"] is False
            assert sel_body["budget_breakdown"]["known_subtotal_paise"] == 0  # estimated mock fare
            assert sel_body["budget_breakdown"]["estimated_subtotal_paise"] == 840000

            # 3. Date conflict rejected with 422
            trn_row = next(c for c in cands if c["mode"] == "train")
            async with async_session_factory() as session, session.begin():
                row = await session.get(TripTransportCandidate, UUID(trn_row["id"]))
                assert row is not None
                row.payload = {
                    **row.payload,
                    "departure_time": "2027-04-01T21:15:00+05:30",
                    "arrival_time": "2027-04-02T06:45:00+05:30",
                }
            bad_date = await client.post(
                f"/api/trips/{trip_id}/transport/{trn_row['id']}/select",
                headers=headers,
            )
            assert bad_date.status_code == 422
            assert bad_date.json()["error"]["code"] == "transport_date_conflict"

            # 4. Conversational transport queries
            for msg in (
                "Find flights from Pune to Hyderabad.",
                "I prefer overnight trains.",
                "Which option gives me the most time at my destination?",
            ):
                m_res = await client.post(
                    f"/api/trips/{trip_id}/conversation/messages",
                    headers=headers,
                    json={"content": msg},
                )
                assert m_res.status_code == 202
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_mock_train_and_bus_avoid_hyderabad_strings_for_other_cities() -> None:
    train_provider = MockTrainProvider()
    bus_provider = MockBusProvider()
    travel_date = date(2027, 1, 15)

    # Hyderabad retains its dedicated legacy fixture strings
    hyd_trains = await train_provider.search_trains("Pune", "Hyderabad", travel_date, 4)
    hyd_buses = await bus_provider.search_buses("Pune", "Hyderabad", travel_date, 4)
    assert hyd_trains[0].train_number == "12701"
    assert hyd_trains[0].train_name == "Hussainsagar Express"
    assert hyd_trains[0].arrival_station == "Hyderabad Deccan"
    assert hyd_buses[0].arrival_terminal == "Hyderabad MGBS"

    non_hyderabad_cities = [
        "Chennai",
        "Goa",
        "Kolkata",
        "Bengaluru",
        "Mumbai",
        "Delhi",
        "Manali",
        "Ahmedabad",
        "Jaipur",
        "Mysore",
        "Pondicherry",
        "Agra",
        "Varanasi",
        "Udaipur",
        "Kochi",
        "Srinagar",
        "Shimla",
        "Amritsar",
        "UnknownCity",
    ]
    forbidden = ("hussainsagar express", "hussainsagar", "deccan", "mgbs")

    for city in non_hyderabad_cities:
        trains = await train_provider.search_trains("Pune", city, travel_date, 4)
        buses = await bus_provider.search_buses("Pune", city, travel_date, 4)
        assert len(trains) == 1
        assert len(buses) == 1
        train_text = " ".join(
            [trains[0].train_number, trains[0].train_name, trains[0].departure_station, trains[0].arrival_station]
        ).casefold()
        bus_text = " ".join(
            [buses[0].operator, buses[0].service_id, buses[0].departure_terminal, buses[0].arrival_terminal]
        ).casefold()
        for token in forbidden:
            assert token not in train_text, f"{city} train leaked {token!r}: {train_text}"
            assert token not in bus_text, f"{city} bus leaked {token!r}: {bus_text}"

    fallback_train = (await train_provider.search_trains("Pune", "UnknownCity", travel_date, 2))[0]
    fallback_bus = (await bus_provider.search_buses("Pune", "UnknownCity", travel_date, 2))[0]
    assert fallback_train.arrival_station == "UnknownCity Central"
    assert fallback_bus.arrival_terminal == "UnknownCity Intercity Bus Terminus"
