"""All nine 3-attraction optimization regression scenarios with calibrated thresholds."""

import asyncio
from datetime import UTC, date, datetime
from time import perf_counter

from app.schemas.attraction import Attraction
from app.schemas.optimization import AvailableDay, OptimizationRequest, Selection
from app.schemas.route import MatrixInput, Point
from app.schemas.travel import HotelOrigin, TravelRequest
from app.services.optimization import optimize_itinerary
from app.tools.attraction_data import MOCK_ATTRACTIONS
from app.tools.google_routes import MockRoutes

DAY_1 = date(2027, 1, 10)  # Sunday
DAY_2 = date(2027, 1, 11)  # Monday
DAY_3 = date(2027, 1, 12)  # Tuesday

HOTEL = HotelOrigin(
    name="Banjara Hills Hotel",
    latitude=17.4126,
    longitude=78.4480,
    provenance="user_provided",
)


def _hyd_attractions(verified: bool = False) -> list[Attraction]:
    items = []
    for raw in MOCK_ATTRACTIONS["hyderabad"]:
        data = {**raw, "country": "India"}
        if verified:
            data["source"] = "google_places"
            data["opening_hours_status"] = "verified"
        items.append(Attraction.model_validate(data))
    return items


def _mock_drive_routes(include_hotel: bool) -> list:
    points = [Point(latitude=a["latitude"], longitude=a["longitude"]) for a in MOCK_ATTRACTIONS["hyderabad"]]
    if include_hotel:
        points.append(HOTEL.point)
    matrix = asyncio.run(
        MockRoutes().matrix(MatrixInput(origins=points, destinations=points, travel_mode="DRIVE"))
    )
    return [r for row in matrix.rows for r in row]


def _build_request(
    *,
    days: list[AvailableDay],
    hotel: HotelOrigin | None = None,
    verified_hours: bool = False,
    verified_windows_by_id: dict[str, dict] | None = None,
    routes: list | None = None,
    max_daily_travel_minutes: int = 180,
    allow_exclusions: bool = False,
    mandated_place_ids: list[str] | None = None,
    priorities: dict[str, int] | None = None,
    fully_verified_budget_and_duration: bool = False,
) -> OptimizationRequest:
    attrs = _hyd_attractions(verified=verified_hours)
    selections = []
    for attr in attrs:
        vw = (verified_windows_by_id or {}).get(attr.place_id, {})
        selections.append(
            Selection(
                attraction=attr,
                confirmed_country="IN",
                visit_minutes=60 if fully_verified_budget_and_duration else None,
                admission_paise=1000 if fully_verified_budget_and_duration else None,
                priority=(priorities or {}).get(attr.place_id, 0),
                verified_windows=vw,
            )
        )
    trip = TravelRequest(
        origin="Pune",
        destination="Hyderabad",
        departure_date=days[0].date,
        return_date=max(days[-1].date, days[0].date + (days[1].date - days[0].date if len(days) > 1 else (DAY_2 - DAY_1))),
        travellers=2,
        interests=[],
        budget=30000.0,
        currency="INR",
        hotel=hotel,
        travel_mode="DRIVE",
    )
    return OptimizationRequest(
        trip=trip,
        selected=selections,
        days=days,
        hotel=hotel,
        routes=routes if routes is not None else _mock_drive_routes(bool(hotel and hotel.has_coordinates)),
        travel_mode="DRIVE",
        max_daily_travel_minutes=max_daily_travel_minutes,
        default_visit_minutes=None if fully_verified_budget_and_duration else 90,
        other_trip_cost_paise=0 if fully_verified_budget_and_duration else None,
        allow_exclusions=allow_exclusions,
        mandated_place_ids=mandated_place_ids or [],
    )


def _solve_timed(req: OptimizationRequest):
    t0 = perf_counter()
    res = optimize_itinerary(req)
    elapsed = perf_counter() - t0
    assert elapsed <= 2.0, f"Solver runtime {elapsed:.3f}s exceeded 2.0s threshold"
    return res


def test_scenario_1_three_attractions_one_day_hotel_supplied():
    req = _build_request(days=[AvailableDay(date=DAY_1, start=540, end=1020)], hotel=HOTEL)
    res = _solve_timed(req)

    assert res.status in ("optimized", "conditional")
    assert len(res.days) == 1
    day = res.days[0]
    assert len(day.visits) == 3
    assert len(day.legs) == 4  # hotel -> v1 -> v2 -> v3 -> hotel
    assert day.legs[0].origin == HOTEL.point
    assert day.legs[-1].destination == HOTEL.point
    assert day.distance_meters > 0
    assert day.travel_seconds > 0


def test_scenario_2_three_attractions_two_days_hotel_supplied():
    days = [AvailableDay(date=DAY_1, start=540, end=1020), AvailableDay(date=DAY_2, start=540, end=1020)]
    req = _build_request(days=days, hotel=HOTEL)
    res = _solve_timed(req)

    assert res.status in ("optimized", "conditional")
    assert len(res.days) == 2
    counts = sorted(len(d.visits) for d in res.days)
    assert counts == [1, 2]
    # Geographic clustering: nearby Charminar (hyd_001) & Salar Jung (hyd_003) share a day
    grouped_sets = {frozenset(v.place_id for v in d.visits) for d in res.days}
    assert grouped_sets == {frozenset({"hyd_001", "hyd_003"}), frozenset({"hyd_002"})}
    for d in res.days:
        assert len(d.legs) == len(d.visits) + 1
        assert d.legs[0].origin == HOTEL.point
        assert d.legs[-1].destination == HOTEL.point
        assert d.distance_meters > 0
        assert d.travel_seconds > 0


def test_scenario_3_three_attractions_three_days_hotel_supplied():
    days = [
        AvailableDay(date=DAY_1, start=540, end=1020),
        AvailableDay(date=DAY_2, start=540, end=1020),
        AvailableDay(date=DAY_3, start=540, end=1020),
    ]
    req = _build_request(days=days, hotel=HOTEL)
    res = _solve_timed(req)

    assert res.status in ("optimized", "conditional")
    assert [len(d.visits) for d in res.days] == [1, 1, 1]
    assert sum(len(d.legs) for d in res.days) == 6
    for d in res.days:
        assert len(d.legs) == 2
        assert d.legs[0].origin == HOTEL.point
        assert d.legs[-1].destination == HOTEL.point
        assert d.distance_meters > 0
        assert d.travel_seconds > 0


def test_scenario_4_three_attractions_one_day_hotel_omitted():
    req = _build_request(days=[AvailableDay(date=DAY_1, start=540, end=1020)], hotel=None)
    res = _solve_timed(req)

    assert res.status == "conditional"
    assert len(res.days) == 1
    day = res.days[0]
    assert len(day.visits) == 3
    assert len(day.legs) == 2  # v1 -> v2 -> v3
    assert day.distance_meters > 0
    assert day.travel_seconds > 0
    assert any("accommodation transfers excluded" in w for w in day.warnings)


def test_scenario_5_three_attractions_two_days_hotel_omitted():
    days = [AvailableDay(date=DAY_1, start=540, end=1020), AvailableDay(date=DAY_2, start=540, end=1020)]
    req = _build_request(days=days, hotel=None)
    res = _solve_timed(req)

    assert res.status == "conditional"
    assert sorted(len(d.visits) for d in res.days) == [1, 2]
    two_stop = next(d for d in res.days if len(d.visits) == 2)
    assert {v.place_id for v in two_stop.visits} == {"hyd_001", "hyd_003"}
    assert len(two_stop.legs) == 1
    assert two_stop.distance_meters > 0
    assert two_stop.travel_seconds > 0
    assert res.objective_values["travel_seconds"] > 0
    for d in res.days:
        assert any("accommodation transfers excluded" in w for w in d.warnings)


def test_scenario_6_three_attractions_three_days_hotel_omitted():
    days = [
        AvailableDay(date=DAY_1, start=540, end=1020),
        AvailableDay(date=DAY_2, start=540, end=1020),
        AvailableDay(date=DAY_3, start=540, end=1020),
    ]
    # Part A: Open windows keep natural balanced [1, 1, 1] split without forcing grouping
    open_req = _build_request(days=days, hotel=None)
    open_res = _solve_timed(open_req)
    assert open_res.status == "conditional"
    assert [len(d.visits) for d in open_res.days] == [1, 1, 1]
    for d in open_res.days:
        assert len(d.legs) == 0
        assert any("accommodation transfers excluded" in w for w in d.warnings)

    # Part B: Opening windows force hyd_001 & hyd_003 onto Day 1 -> real inter-attraction travel
    forced_windows = {
        "hyd_001": {DAY_1: [{"start": 540, "end": 780}], DAY_2: [], DAY_3: []},
        "hyd_002": {DAY_1: [], DAY_2: [{"start": 540, "end": 780}], DAY_3: []},
        "hyd_003": {DAY_1: [{"start": 540, "end": 780}], DAY_2: [], DAY_3: []},
    }
    forced_req = _build_request(days=days, hotel=None, verified_windows_by_id=forced_windows)
    forced_res = _solve_timed(forced_req)
    day1 = forced_res.days[0]
    assert {v.place_id for v in day1.visits} == {"hyd_001", "hyd_003"}
    assert len(day1.legs) == 1
    assert day1.distance_meters > 0
    assert day1.travel_seconds > 0


def test_scenario_7_verified_vs_unverified_opening_hours():
    days = [AvailableDay(date=DAY_1, start=540, end=1020), AvailableDay(date=DAY_2, start=540, end=1020)]

    # Unverified hours must never return "optimized"
    unverified_req = _build_request(
        days=days,
        hotel=HOTEL,
        verified_hours=False,
        fully_verified_budget_and_duration=True,
    )
    unverified_res = _solve_timed(unverified_req)
    assert unverified_res.status == "conditional"
    assert any("Opening hours unverified" in w for d in unverified_res.days for w in d.warnings)

    # Verified hours with split lunch gap + non-mock routes + verified durations/budget -> optimized
    google_routes = [r.model_copy(update={"source": "google_routes"}) for r in _mock_drive_routes(include_hotel=True)]
    verified_req = _build_request(
        days=days,
        hotel=HOTEL,
        verified_hours=True,
        routes=google_routes,
        fully_verified_budget_and_duration=True,
        verified_windows_by_id={
            "hyd_001": {DAY_1: [{"start": 540, "end": 660}, {"start": 780, "end": 1020}], DAY_2: [{"start": 540, "end": 1020}]},
            "hyd_002": {DAY_1: [{"start": 540, "end": 1020}], DAY_2: [{"start": 540, "end": 1020}]},
            "hyd_003": {DAY_1: [{"start": 540, "end": 1020}], DAY_2: [{"start": 540, "end": 1020}]},
        },
    )
    verified_res = _solve_timed(verified_req)
    assert verified_res.status == "optimized"
    assert verified_res.solver_optimality == "optimal"

    # Closed on the only available day -> infeasible
    closed_req = _build_request(
        days=[AvailableDay(date=DAY_2, start=540, end=1020)],
        hotel=HOTEL,
        verified_hours=True,
        routes=google_routes,
        fully_verified_budget_and_duration=True,
        verified_windows_by_id={
            "hyd_001": {DAY_2: [{"start": 540, "end": 1020}]},
            "hyd_002": {DAY_2: [{"start": 540, "end": 1020}]},
            "hyd_003": {DAY_2: []},  # Salar Jung closed Monday
        },
    )
    closed_res = _solve_timed(closed_req)
    assert closed_res.status == "infeasible"


def test_scenario_8_missing_route_measurements_never_zero_travel():
    days = [
        AvailableDay(date=DAY_1, start=540, end=1020),
        AvailableDay(date=DAY_2, start=540, end=1020),
        AvailableDay(date=DAY_3, start=540, end=1020),
    ]
    full_routes = [r for r in _mock_drive_routes(include_hotel=False) if r.origin != r.destination]

    # Drop one directed inter-attraction leg on 3-day open itinerary (regression case!) -> must be incomplete
    missing_req = _build_request(days=days, hotel=None, routes=full_routes[1:])
    missing_res = _solve_timed(missing_req)
    assert missing_res.status == "incomplete"
    assert missing_res.solver_optimality == "incomplete"
    assert not missing_res.days
    assert len(missing_res.missing_route_pairs) >= 1
    assert missing_res.alternatives

    # provider_error leg -> incomplete
    err_routes = [r.model_copy() for r in full_routes]
    err_routes[0] = err_routes[0].model_copy(
        update={"route_status": "provider_error", "distance_meters": None, "duration_seconds": None, "error_code": "provider_timeout"}
    )
    err_res = _solve_timed(_build_request(days=days, hotel=None, routes=err_routes))
    assert err_res.status == "incomplete"
    assert any(p["reason"] == "provider_error" for p in err_res.missing_route_pairs)

    # Mismatched travel_mode -> incomplete
    wrong_mode_routes = [r.model_copy(update={"travel_mode": "WALK"}) for r in full_routes]
    mode_res = _solve_timed(_build_request(days=days, hotel=None, routes=wrong_mode_routes))
    assert mode_res.status == "incomplete"
    assert not mode_res.days


def test_scenario_9_tight_daily_time_limits_and_mandated_attractions():
    # Tight 1-day window cannot fit 3x90m visits + travel
    tight_day = [AvailableDay(date=DAY_1, start=540, end=720)]
    infeasible_req = _build_request(days=tight_day, hotel=HOTEL, allow_exclusions=False)
    infeasible_res = _solve_timed(infeasible_req)
    assert infeasible_res.status == "infeasible"
    assert infeasible_res.alternatives

    # Tight daily window (160m: fits 1 stop + hotel round-trip, not 2 stops) & tight travel cap (45m)
    # with allow_exclusions=True and mandated hyd_002
    two_days = [AvailableDay(date=DAY_1, start=540, end=700), AvailableDay(date=DAY_2, start=540, end=700)]
    excl_req = _build_request(
        days=two_days,
        hotel=HOTEL,
        max_daily_travel_minutes=45,
        allow_exclusions=True,
        mandated_place_ids=["hyd_002"],
        priorities={"hyd_001": 5, "hyd_002": 1, "hyd_003": 2},
    )
    excl_res = _solve_timed(excl_req)
    assert excl_res.status == "conditional"
    visited_ids = {v.place_id for d in excl_res.days for v in d.visits}
    assert visited_ids == {"hyd_002", "hyd_001"}
    assert excl_res.excluded_place_ids == ["hyd_003"]

    # If all 3 are mandated on an impossible 1-day tight window -> infeasible
    impossible_mandated = _build_request(
        days=tight_day,
        hotel=HOTEL,
        allow_exclusions=True,
        mandated_place_ids=["hyd_001", "hyd_002", "hyd_003"],
    )
    assert _solve_timed(impossible_mandated).status == "infeasible"
