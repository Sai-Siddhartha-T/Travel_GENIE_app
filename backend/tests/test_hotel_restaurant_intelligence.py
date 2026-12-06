"""Milestone 7.6: Offline tests for hotel & restaurant discovery, ranking, budget, and HITL integration."""

import asyncio
import json
from datetime import UTC, date, datetime

import httpx
import pytest
from httpx import ASGITransport
from pydantic import SecretStr

from app.main import app
from app.schemas.attraction import Hours
from app.schemas.hospitality import (
    HotelCandidate,
    HotelSearchCriteria,
    RestaurantCandidate,
    RestaurantSearchCriteria,
)
from app.schemas.route import Point
from app.schemas.travel import HotelOrigin, TravelRequest, TripCostInputs
from app.services.budget import calculate_budget_breakdown
from app.services.hotel_intelligence import discover_hotels, rank_hotels
from app.services.restaurant_intelligence import discover_restaurants, rank_restaurants
from app.tools.openrouteservice import OpenRouteService
from app.tools.providers import ProviderError
from app.tools.serpapi_places import SerpApiPlacesProvider
from app.workflows.runtime import WorkflowRuntime

TRIP_PAYLOAD = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-03-10",
    "return_date": "2027-03-12",
    "travellers": 2,
    "interests": ["Historical"],
    "budget": 10000.0,
    "currency": "INR",
}


@pytest.mark.anyio
async def test_hotel_discovery_normalization_deduplication_and_comparability() -> None:
    def serp_hotels_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "properties": [
                    {
                        "property_token": "ht_1",
                        "name": "Taj Krishna",
                        "description": "Banjara Hills, Hyderabad",
                        "gps_coordinates": {"latitude": 17.4126, "longitude": 78.4480},
                        "overall_rating": 4.6,
                        "reviews": 3200,
                        "rate_per_night": {"extracted_lowest": 4500},
                        "currency": "INR",
                        "amenities": ["Wi-Fi", "Breakfast"],
                        "hotel_class": "5-star hotel",
                    },
                    # Duplicate hotel_id should be deduplicated
                    {
                        "property_token": "ht_1",
                        "name": "Taj Krishna",
                        "gps_coordinates": {"latitude": 17.4126, "longitude": 78.4480},
                    },
                    # Missing price & availability must NOT be fabricated
                    {
                        "property_token": "ht_2",
                        "name": "Budget Inn",
                        "gps_coordinates": {"latitude": 17.3650, "longitude": 78.4750},
                        "overall_rating": 4.0,
                    },
                    # Mismatched currency (USD) must NOT be compared as INR
                    {
                        "property_token": "ht_3",
                        "name": "Foreign Currency Hotel",
                        "gps_coordinates": {"latitude": 17.3700, "longitude": 78.4700},
                        "rate_per_night": {"extracted_lowest": 50},
                        "currency": "USD",
                    },
                ]
            },
        )

    serp = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(serp_hotels_handler)
    )
    trip = TravelRequest.model_validate(TRIP_PAYLOAD)
    cands = await discover_hotels(HotelSearchCriteria(), trip=trip, hotel_provider=serp)
    assert len(cands) == 3
    assert all(c.is_booking_confirmed is False for c in cands)

    by_id = {c.hotel_id: c for c in cands}
    assert by_id["ht_1"].price_paise == 450000
    assert by_id["ht_1"].price_basis == "per_night"
    assert by_id["ht_1"].price_verification == "provider_reported"
    assert by_id["ht_2"].price_paise is None
    assert by_id["ht_2"].availability_status == "unknown"
    assert by_id["ht_2"].price_verification == "unavailable"

    ranked = rank_hotels(
        cands,
        trip=trip,
        anchor_points=[Point(latitude=17.3616, longitude=78.4747)],
        criteria=HotelSearchCriteria(required_amenities=["Wi-Fi"]),
    )
    assert ranked[0].candidate.hotel_id == "ht_1"
    assert ranked[0].comparable_total_stay_paise == 900000  # 2 nights * 450000
    r_usd = next(r for r in ranked if r.candidate.hotel_id == "ht_3")
    assert r_usd.comparable_nightly_paise is None
    assert any("Currency mismatch" in p for p in r_usd.penalties)


@pytest.mark.anyio
async def test_restaurant_discovery_vegetarian_strict_and_meal_window_conflict() -> None:
    def serp_rest_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "local_results": [
                    # Name says "Veg" but provider has NO vegetarian tag -> must NOT be classified vegetarian!
                    {
                        "place_id": "r_name_only",
                        "title": "Green Veg Palace",
                        "gps_coordinates": {"latitude": 17.3620, "longitude": 78.4750},
                        "type": "Indian restaurant",
                        "rating": 4.5,
                        "price": "$$",
                    },
                    {
                        "place_id": "r_veg_verified",
                        "title": "Satvik Kitchen",
                        "gps_coordinates": {"latitude": 17.3630, "longitude": 78.4760},
                        "type": "Vegetarian restaurant",
                        "types": ["Vegetarian restaurant"],
                        "rating": 4.7,
                        "reviews": 900,
                        "price": "$",
                        "hours": "Open 11 AM - 10 PM",
                    },
                ]
            },
        )

    serp = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(serp_rest_handler)
    )
    trip = TravelRequest.model_validate(TRIP_PAYLOAD)
    veg_cands = await discover_restaurants(
        RestaurantSearchCriteria(vegetarian_only=True),
        trip=trip,
        center=Point(latitude=17.3616, longitude=78.4747),
        provider=serp,
    )
    assert [c.place_id for c in veg_cands] == ["r_veg_verified"]

    # Meal window conflict test: verified hours only open 18:00-22:00 -> incompatible with lunch (12:00-15:00)
    dinner_only = RestaurantCandidate(
        place_id="r_dinner_only",
        name="Evening Grill",
        latitude=17.3625,
        longitude=78.4755,
        rating=4.6,
        opening_hours_status="verified",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 18, "minute": 0}, "close": {"day": d, "hour": 22, "minute": 0}}
                for d in range(7)
            ]
        ),
        retrieved_at=datetime.now(UTC),
    )
    ranked_lunch = rank_restaurants(
        [dinner_only],
        anchor_points=[Point(latitude=17.3616, longitude=78.4747)],
        criteria=RestaurantSearchCriteria(meal_window="lunch"),
        day_date=date(2027, 3, 10),
    )
    assert ranked_lunch[0].meal_window_compatible is False
    assert any("Closed during lunch window" in p for p in ranked_lunch[0].penalties)


def test_budget_overrun_identifies_largest_contributor() -> None:
    trip = TravelRequest.model_validate(
        {
            **TRIP_PAYLOAD,
            "budget": 8000.0,
            "hotel": HotelOrigin(
                name="Luxury Stay",
                latitude=17.41,
                longitude=78.44,
                estimated_nightly_cost_paise=450000,
                cost_provenance="quoted",
            ).model_dump(),
            "cost_inputs": TripCostInputs(
                transport_paise=100000,
                transport_provenance="confirmed",
                meals_paise=150000,
                meals_provenance="estimated",
                other_paise=0,
                other_provenance="confirmed",
            ).model_dump(),
        }
    )
    breakdown = calculate_budget_breakdown(trip=trip, attractions=[])
    assert breakdown.budget_fit == "over_budget"
    assert any("Largest cost contributor: hotel" in w for w in breakdown.warnings)


@pytest.mark.anyio
async def test_provider_timeout_raises_cleanly_without_fabrication() -> None:
    def timeout_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=req)

    serp = SerpApiPlacesProvider(
        SecretStr("k"), transport=httpx.MockTransport(timeout_handler)
    )
    trip = TravelRequest.model_validate(TRIP_PAYLOAD)
    with pytest.raises(ProviderError, match="provider_timeout"):
        await discover_hotels(HotelSearchCriteria(), trip=trip, hotel_provider=serp)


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
async def test_end_to_end_hotel_restaurant_discovery_selection_cpsat_and_chat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def serp_handler(req: httpx.Request) -> httpx.Response:
        engine = str(req.url.params.get("engine", ""))
        if engine == "google_hotels":
            return httpx.Response(
                200,
                json={
                    "properties": [
                        {
                            "property_token": "ht_taj",
                            "name": "Taj Krishna",
                            "description": "Banjara Hills, Hyderabad",
                            "gps_coordinates": {"latitude": 17.4126, "longitude": 78.4480},
                            "overall_rating": 4.7,
                            "reviews": 2100,
                            "rate_per_night": {"extracted_lowest": 4000},
                            "currency": "INR",
                        },
                        {
                            "property_token": "ht_budget",
                            "name": "Charminar Residency",
                            "description": "Old City, Hyderabad",
                            "gps_coordinates": {"latitude": 17.3620, "longitude": 78.4750},
                            "overall_rating": 4.2,
                            "reviews": 850,
                            "rate_per_night": {"extracted_lowest": 1800},
                            "currency": "INR",
                        },
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "local_results": [
                    {
                        "place_id": "rest_veg_1",
                        "title": "Satvik Bhojan",
                        "address": "Abids, Hyderabad",
                        "gps_coordinates": {"latitude": 17.3880, "longitude": 78.4760},
                        "type": "Vegetarian restaurant",
                        "types": ["Vegetarian restaurant"],
                        "rating": 4.6,
                        "reviews": 500,
                        "price": "$$",
                        "hours": "Open 11 AM - 10 PM",
                    }
                ]
            },
        )

    def ors_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.read().decode("utf-8"))
        s_len = len(body["sources"])
        d_len = len(body["destinations"])
        return httpx.Response(
            200,
            json={
                "distances": [[3500 for _ in range(d_len)] for _ in range(s_len)],
                "durations": [[480.0 for _ in range(d_len)] for _ in range(s_len)],
            },
        )

    serp = SerpApiPlacesProvider(SecretStr("k"), transport=httpx.MockTransport(serp_handler))
    ors = OpenRouteService(SecretStr("k"), transport=httpx.MockTransport(ors_handler))

    from app.services import hotel_intelligence as hi_mod
    from app.services import restaurant_intelligence as ri_mod
    from app.services import route_coverage as rc_mod

    monkeypatch.setattr(hi_mod, "get_hotel_provider", lambda: serp)
    monkeypatch.setattr(ri_mod, "get_hotel_provider", lambda: serp)
    monkeypatch.setattr(rc_mod, "get_routes_provider", lambda: ors)

    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}

            # 1. Discover & rank hotels via REST
            h_res = await client.post(
                f"/api/trips/{trip_id}/hotels/discover",
                headers=headers,
                json={"max_nightly_price_inr": 5000},
            )
            assert h_res.status_code == 200
            assert len(h_res.json()) == 2

            cands = (
                await client.get(
                    f"/api/trips/{trip_id}/hospitality/candidates?candidate_type=hotel",
                    headers=headers,
                )
            ).json()
            assert len(cands) == 2
            taj_id = next(c["id"] for c in cands if c["external_id"] == "ht_taj")

            # 2. Select hotel -> runs ORS directed routes + CP-SAT + HITL -> v2 awaiting_review
            sel_res = await client.post(
                f"/api/trips/{trip_id}/hotels/{taj_id}/select",
                headers=headers,
            )
            assert sel_res.status_code == 200
            assert sel_res.json()["itinerary_version"] == 2
            assert sel_res.json()["approval_status"] == "pending"

            wf_v2 = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
            assert wf_v2["proposal"]["hotel_origin"]["name"] == "Taj Krishna"
            assert wf_v2["proposal"]["solver_optimality"] == "optimal"

            # 3. Discover vegetarian restaurants via REST
            r_res = await client.post(
                f"/api/trips/{trip_id}/restaurants/discover",
                headers=headers,
                json={"vegetarian_only": True, "day": 1, "radius_meters": 10000},
            )
            assert r_res.status_code == 200
            assert len(r_res.json()) == 1
            assert r_res.json()[0]["candidate"]["place_id"] == "rest_veg_1"

            # 4. Chat queries: food budget, vegetarian restaurants, and cheaper hotel replacement -> PendingModification -> confirm -> v3
            m_food = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Estimate the food budget for this trip."},
            )
            assert m_food.status_code == 202

            m_rest = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Suggest vegetarian restaurants near my Day 1 activities."},
            )
            assert m_rest.status_code == 202

            m_rep = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Replace the selected hotel with a cheaper option."},
            )
            assert m_rep.status_code == 202
            # Not mutated until confirmed!
            assert (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()["itinerary_version"] == 2

            m_conf = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "confirm"},
            )
            assert m_conf.status_code == 202

            wf_v3 = None
            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 3:
                    wf_v3 = cur
                    break
                await asyncio.sleep(0.05)
            assert wf_v3 is not None
            assert wf_v3["proposal"]["hotel_origin"]["name"] == "Charminar Residency"
    finally:
        await runtime.stop()
