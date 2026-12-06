"""All geographic and cost measurements below are synthetic offline test inputs."""
from datetime import UTC, date, datetime
from itertools import permutations

import pytest

from app.schemas.optimization import OptimizationRequest
from app.services.optimization import optimize_itinerary

MON = date(2027, 1, 4)
TUE = date(2027, 1, 5)


def point(i):
    return {"latitude": 17.4, "longitude": 78.4+i/100}


def request(n=2, days=(MON,), hotel=True):
    items = [{"attraction": {"place_id": str(i), "name": f"Place {i}", **point(i), "country": "India",
                             "source": "synthetic", "category": "museum", "opening_hours_status": "unavailable"},
              "verified_windows": {d: [{"start": 540, "end": 1020}] for d in days},
              "visit_minutes": 40, "admission_paise": 0} for i in range(n)]
    return {"trip": {"origin": "Pune", "destination": "Hyderabad", "departure_date": MON,
                     "return_date": TUE, "travellers": 2, "budget": 1000, "currency": "INR"},
            "selected": items, "days": [{"date": d, "start": 540, "end": 1020} for d in days],
            "hotel": point(n) if hotel else None, "max_daily_travel_minutes": 60,
            "travel_mode": "WALK", "other_trip_cost_paise": 0,
            "routes": [{"origin": point(i), "destination": point(j), "travel_mode": "WALK",
                        "route_status": "available", "distance_meters": 500, "duration_seconds": 300,
                        "source": "google_routes", "retrieved_at": datetime(2027,1,1,tzinfo=UTC)}
                       for i,j in permutations(range(n+int(hotel)), 2)]}


def solve(data):
    return optimize_itinerary(OptimizationRequest.model_validate(data))


def test_hotel_round_trip_and_opening_hours():
    data = request()
    data["selected"][0]["verified_windows"][MON] = [{"start": 900, "end": 950}]
    data["selected"][1]["verified_windows"][MON] = [{"start": 600, "end": 640}]
    result = solve(data)
    day, = result.days
    assert result.status == "optimized"
    assert [v.place_id for v in day.visits] == ["1", "0"]
    assert day.visits[0].arrival.hour == 10 and day.visits[1].departure.hour == 15
    assert len(day.legs) == 3 and day.legs[0].origin.model_dump() == day.legs[-1].destination.model_dump() == data["hotel"]
    assert day.distance_meters == 1500 and day.travel_seconds == 900


@pytest.mark.parametrize("field,expensive", [("distance_meters", 50000), ("duration_seconds", 1200)])
def test_directed_geographic_objective(field, expensive):
    data = request()
    data["routes"][0][field] = expensive  # 0 -> 1
    result = solve(data)
    assert [v.place_id for v in result.days[0].visits] == ["1", "0"]
    assert result.model_dump() == solve(data).model_dump()


def test_balance_multiple_days_and_hard_daily_limit():
    data = request(4, (MON,TUE))
    for day in data["days"]:
        day["end"] = 640
    result = solve(data)
    assert [len(day.visits) for day in result.days] == [2,2]
    assert sorted(v.place_id for day in result.days for v in day.visits) == ["0","1","2","3"]
    data["days"] = data["days"][:1]
    assert solve(data).status == "infeasible"
    data["allow_exclusions"] = True
    result = solve(data)
    assert len(result.excluded_place_ids) == len(result.days[0].visits) == 2


def test_unavailable_or_unknown_hotel_return():
    data = request(1)
    data["routes"][0]["route_status"] = "unavailable"
    assert solve(data).status == "infeasible"
    data["routes"].pop(0)
    result = solve(data)
    assert result.status == "incomplete" and result.alternatives and not result.days
    data = request(1)
    data["max_daily_travel_minutes"] = 9
    assert solve(data).status == "infeasible"


def test_missing_and_estimated_data():
    data = request(1, hotel=False)
    s = data["selected"][0]
    s.update(visit_minutes=None, verified_windows={}, admission_paise=None)
    assert solve(data).status == "incomplete"
    data["default_visit_minutes"] = 45
    result = solve(data)
    assert result.status == "conditional" and not result.budget_verified
    day, = result.days
    assert day.visits[0].duration_estimated and day.visits[0].visit_minutes == 45
    assert any("Opening hours unverified" in w for w in day.warnings)
    assert any("accommodation transfers excluded" in w for w in day.warnings)


def test_provider_periods_and_confirmed_closure():
    data = request(1)
    s = data["selected"][0]
    s["verified_windows"] = {}
    s["attraction"].update(opening_hours_status="verified", opening_hours={
        "regular_periods": [{"open": {"day": 1, "hour": 11}, "close": {"day": 1, "hour": 12}}]})
    result = solve(data)
    assert result.days[0].visits[0].arrival.hour == 11
    s["attraction"]["opening_hours"]["regular_periods"] = []
    assert solve(data).status == "infeasible"
    s["attraction"]["opening_hours"] = {"regular": ["Monday 11–12"]}
    assert solve(data).status == "incomplete"


def test_budget_group_size_priority_and_country():
    data = request()
    for s in data["selected"]:
        s["admission_paise"] = 40000
    assert solve(data).status == "infeasible"
    data["allow_exclusions"] = True
    data["selected"][1]["priority"] = 5
    result = solve(data)
    assert result.excluded_place_ids == ["0"] and result.known_cost_paise == 80000
    data["selected"][0]["attraction"]["country"] = "France"
    with pytest.raises(ValueError, match="outside India"):
        solve(data)


def test_split_opening_periods_do_not_span_lunch():
    data = request(1)
    data["selected"][0]["verified_windows"][MON] = [{"start": 600, "end": 620}, {"start": 630, "end": 650}]
    result = solve(data)
    assert result.status == "infeasible" and any("allowed windows" in w for w in result.warnings)


def test_current_periods_override_regular_and_preferred_visit_time():
    data = request(1)
    selection = data["selected"][0]
    selection.update(verified_windows={}, preferred_start=815)
    selection["attraction"].update(opening_hours_status="verified", source_retrieved_at="2027-01-04T03:00:00Z",
        opening_hours={"regular_periods": [], "current_periods": [{
            "open": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 13},
            "close": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 16}}]})
    start = solve(data).days[0].visits[0].arrival
    assert (start.hour, start.minute) == (13,35)


def test_wrong_mode_or_missing_measurement_never_becomes_zero():
    data = request(1)
    data["routes"][0]["travel_mode"] = "DRIVE"
    assert solve(data).status == "incomplete"
    data["routes"][0].update(travel_mode="WALK", duration_seconds=None)
    assert solve(data).status == "incomplete"
    data["routes"][0].update(duration_seconds=0, distance_meters=0)
    assert solve(data).days[0].travel_seconds == 300


def test_group_nearby_places_over_two_days():
    data = request(4, (MON,TUE))
    for day in data["days"]:
        day["end"] = 640
    groups = [{point(i)["longitude"] for i in (0,1)}, {point(i)["longitude"] for i in (2,3)}]
    for leg in data["routes"]:
        ends = {leg["origin"]["longitude"], leg["destination"]["longitude"]}
        if point(4)["longitude"] not in ends and not any(ends <= g for g in groups):
            leg["distance_meters"] = 9000
    result = solve(data)
    assert {frozenset(v.place_id for v in day.visits) for day in result.days} == {frozenset("01"), frozenset("23")}


def test_hotel_origin_missing_coords_and_check_in_out_dates():
    from datetime import timedelta
    from ortools.sat.python import cp_model
    from app.schemas.travel import HotelOrigin

    WED = TUE + timedelta(days=1)
    # 1. Hotel supplied with name/ref only (no coordinates): never invent coordinates
    data = request(2, (MON, TUE), hotel=False)
    data["trip"]["return_date"] = WED
    data["hotel"] = {"name": "Unnamed Reference", "hotel_ref": "HTL-123"}
    res_missing = solve(data)
    assert res_missing.status == "conditional"
    assert any(
        "Hotel coordinates unavailable: accommodation transfers excluded without inventing coordinates." in w
        for d in res_missing.days
        for w in d.warnings
    )
    assert all(len(d.legs) == 0 for d in res_missing.days if len(d.visits) == 1)

    # 2. Hotel configured for TUE..WED (not MON), and return_to_hotel_on_checkout=False on WED
    data_dated = request(3, (MON, TUE, WED), hotel=True)
    data_dated["trip"]["return_date"] = WED
    hotel_pt = data_dated["hotel"]
    data_dated["hotel"] = {
        "name": "Banjara Hotel",
        "latitude": hotel_pt["latitude"],
        "longitude": hotel_pt["longitude"],
        "check_in_date": TUE,
        "check_out_date": WED,
    }
    data_dated["return_to_hotel_on_checkout"] = False
    res_dated = solve(data_dated)
    assert res_dated.status == "conditional"
    day1, day2, day3 = res_dated.days
    assert len(day1.legs) == 0
    assert any("Hotel check-in/out dates do not cover this day" in w for w in day1.warnings)
    assert len(day2.legs) == 2
    assert day2.legs[0].origin.model_dump() == hotel_pt
    assert day2.legs[-1].destination.model_dump() == hotel_pt
    assert len(day3.legs) == 1
    assert day3.legs[0].origin.model_dump() == hotel_pt
    assert any("Check-out day: return transfer to hotel excluded." in w for w in day3.warnings)


def test_mandated_place_ids_and_transition_buffer():
    from pydantic import ValidationError

    # Unknown mandated ID rejected by schema validator
    bad = request(2)
    bad["mandated_place_ids"] = ["nonexistent"]
    with pytest.raises(ValidationError, match="Mandated place IDs"):
        solve(bad)

    # Mandated place "0" must be retained over higher-priority "1" when budget allows only one
    data = request(2)
    data["allow_exclusions"] = True
    data["mandated_place_ids"] = ["0"]
    data["selected"][0]["admission_paise"] = 40000
    data["selected"][1]["admission_paise"] = 40000
    data["selected"][1]["priority"] = 8
    res = solve(data)
    assert res.excluded_place_ids == ["1"]
    assert [v.place_id for d in res.days for v in d.visits] == ["0"]

    # Transition buffer adds gap beyond travel + visit duration
    buf_data = request(2, (MON,), hotel=True)
    buf_data["transition_buffer_minutes"] = 25
    buf_res = solve(buf_data)
    v0, v1 = buf_res.days[0].visits
    gap_minutes = int((v1.arrival - v0.departure).total_seconds() // 60)
    assert gap_minutes >= 5 + 25  # 300s (5m) travel + 25m transition buffer


def test_comfort_penalty_and_closed_business_status():
    # Wider day window [360, 1320] with preferred_day_start=510 prefers >= 08:30 IST
    data = request(1, (MON,), hotel=False)
    data["days"][0] = {"date": MON, "start": 360, "end": 1320}
    data["selected"][0]["verified_windows"][MON] = [{"start": 360, "end": 1320}]
    res = solve(data)
    visit = res.days[0].visits[0]
    assert visit.arrival.hour * 60 + visit.arrival.minute >= 510
    assert visit.departure.hour * 60 + visit.departure.minute <= 1170

    # Closed permanently -> infeasible (not incomplete)
    data["selected"][0]["attraction"]["business_status"] = "closed_permanently"
    closed_res = solve(data)
    assert closed_res.status == "infeasible"
    assert closed_res.solver_optimality == "infeasible"


def test_solver_honesty_feasible_vs_optimal(monkeypatch):
    from ortools.sat.python import cp_model

    data = request(1, (MON,), hotel=True)
    opt_res = solve(data)
    assert opt_res.status == "optimized"
    assert opt_res.solver_optimality == "optimal"

    orig_solve = cp_model.CpSolver.solve
    def fake_feasible(self, model, solution_callback=None):
        orig_solve(self, model, solution_callback)
        return cp_model.FEASIBLE

    monkeypatch.setattr(cp_model.CpSolver, "solve", fake_feasible)
    monkeypatch.setattr(cp_model.CpSolver, "status_name", lambda self, s: "FEASIBLE")
    feas_res = solve(data)
    assert feas_res.status == "feasible"
    assert feas_res.solver_optimality == "feasible"
    assert any("not proven optimal" in w for w in feas_res.warnings)


def test_mandated_closed_attraction_and_buffer_with_checkout_boundary():
    from app.schemas.attraction import Attraction, Hours
    from app.schemas.optimization import AvailableDay, Selection
    from app.schemas.route import Point, Route
    from app.schemas.travel import HotelOrigin, TravelRequest

    mon, tue = MON, TUE
    hotel = HotelOrigin(
        name="Checkout Hotel",
        latitude=17.4126,
        longitude=78.4480,
        check_in_date=mon,
        check_out_date=tue,
        provenance="user_provided",
    )
    a1 = Attraction(
        place_id="a1",
        name="Morning Fort",
        latitude=17.3616,
        longitude=78.4747,
        category="museum",
        opening_hours_status="verified",
        source="google_places",
        country="India",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 11, "minute": 0}}
                for d in range(7)
            ]
        ),
    )
    a2 = Attraction(
        place_id="a2",
        name="Midday Museum",
        latitude=17.3713,
        longitude=78.4804,
        category="museum",
        opening_hours_status="verified",
        source="google_places",
        country="India",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 10, "minute": 0}, "close": {"day": d, "hour": 12, "minute": 0}}
                for d in range(7)
            ]
        ),
    )
    pts = [Point(latitude=a1.latitude, longitude=a1.longitude), Point(latitude=a2.latitude, longitude=a2.longitude), hotel.point]
    now = datetime(2027, 1, 1, tzinfo=UTC)
    routes = [
        Route(
            origin=o,
            destination=d,
            travel_mode="DRIVE",
            distance_meters=1500,
            duration_seconds=600.0,
            route_status="available",
            source="google_routes",
            retrieved_at=now,
        )
        for o in pts
        for d in pts
        if o != d
    ]
    trip = TravelRequest(
        origin="Pune",
        destination="Hyderabad",
        departure_date=mon,
        return_date=tue,
        travellers=1,
        budget=10000.0,
        currency="INR",
        hotel=hotel,
    )
    req = OptimizationRequest(
        trip=trip,
        selected=[Selection(attraction=a1, visit_minutes=60), Selection(attraction=a2, visit_minutes=60)],
        days=[AvailableDay(date=tue, start=540, end=720)],
        hotel=hotel,
        routes=routes,
        travel_mode="DRIVE",
        max_daily_travel_minutes=60,
        transition_buffer_minutes=20,
        return_to_hotel_on_checkout=False,
    )
    res_ok = optimize_itinerary(req)
    assert res_ok.status == "conditional"
    assert [v.place_id for v in res_ok.days[0].visits] == ["a1", "a2"]
    assert res_ok.days[0].visits[0].arrival.hour == 9 and res_ok.days[0].visits[0].arrival.minute == 10
    assert res_ok.days[0].visits[1].arrival.hour == 10 and res_ok.days[0].visits[1].arrival.minute == 40
    assert len(res_ok.days[0].legs) == 2  # hotel->a1, a1->a2 (no return leg on checkout)

    # Larger buffer (45m) pushes a2 past 12:00 closing -> infeasible
    res_tight = optimize_itinerary(req.model_copy(update={"transition_buffer_minutes": 45}))
    assert res_tight.status == "infeasible"

    # Mandated closed attraction with allow_exclusions=True -> infeasible
    closed_a2 = a2.model_copy(update={"business_status": "closed_permanently"})
    res_mandated = optimize_itinerary(
        req.model_copy(
            update={
                "selected": [Selection(attraction=a1, visit_minutes=60), Selection(attraction=closed_a2, visit_minutes=60)],
                "allow_exclusions": True,
                "mandated_place_ids": ["a2"],
            }
        )
    )
    assert res_mandated.status == "infeasible"


def test_stress_ten_attractions_five_days_deterministic():
    from datetime import timedelta
    from time import perf_counter
    from app.schemas.attraction import Attraction, FieldProvenance, Hours
    from app.schemas.optimization import AvailableDay, Selection
    from app.schemas.route import Point, Route
    from app.schemas.travel import HotelOrigin, TravelRequest, TripCostInputs

    days = [AvailableDay(date=MON + timedelta(days=i), start=540, end=1020) for i in range(5)]
    hotel = HotelOrigin(name="Center Hotel", latitude=17.40, longitude=78.45, provenance="user_provided")
    attrs = [
        Attraction(
            place_id=f"s_{i}",
            name=f"Spot {i}",
            latitude=17.35 + 0.01 * i,
            longitude=78.40 + 0.01 * (i % 4),
            category="historical_landmark",
            opening_hours_status="verified",
            opening_hours=Hours(
                regular_periods=[
                    {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 18, "minute": 0}}
                    for d in range(7)
                ]
            ),
            source="google_places",
            country="India",
            visit_duration_minutes=60,
            admission_price_paise=1000,
            field_provenance={
                "visit_duration": FieldProvenance(status="user_provided"),
                "admission_price": FieldProvenance(status="verified_provider"),
            },
        )
        for i in range(10)
    ]
    pts = [Point(latitude=a.latitude, longitude=a.longitude) for a in attrs] + [hotel.point]
    now = datetime(2027, 1, 1, tzinfo=UTC)
    routes = [
        Route(
            origin=o,
            destination=d,
            travel_mode="DRIVE",
            distance_meters=max(500, int(abs(o.latitude - d.latitude) * 111000 + abs(o.longitude - d.longitude) * 105000)),
            duration_seconds=float(max(120, int(abs(o.latitude - d.latitude) * 111000 + abs(o.longitude - d.longitude) * 105000) // 8)),
            route_status="available",
            source="google_routes",
            retrieved_at=now,
        )
        for o in pts
        for d in pts
        if o != d
    ]
    trip = TravelRequest(
        origin="Pune",
        destination="Hyderabad",
        departure_date=days[0].date,
        return_date=days[-1].date,
        travellers=2,
        interests=[],
        budget=50000.0,
        currency="INR",
        hotel=hotel,
    )
    req = OptimizationRequest(
        trip=trip,
        selected=[Selection(attraction=a) for a in attrs],
        days=days,
        hotel=hotel,
        routes=routes,
        travel_mode="DRIVE",
        max_daily_travel_minutes=180,
        other_trip_cost_paise=0,
        cost_inputs=TripCostInputs(
            transport_paise=100000,
            transport_provenance="confirmed",
            hotel_paise=200000,
            hotel_provenance="confirmed",
            meals_paise=100000,
            meals_provenance="confirmed",
            other_paise=0,
            other_provenance="confirmed",
        ),
    )
    t0 = perf_counter()
    res1 = optimize_itinerary(req)
    elapsed = perf_counter() - t0
    res2 = optimize_itinerary(req)
    assert elapsed <= 30.0
    assert res1.model_dump() == res2.model_dump()
    assert res1.status in ("optimized", "feasible")
    assert sum(len(d.visits) for d in res1.days) == 10


def test_optimization_falls_back_to_trip_cost_inputs_when_request_cost_inputs_none():
    from app.schemas.attraction import Attraction, FieldProvenance, Hours
    from app.schemas.optimization import AvailableDay, Selection
    from app.schemas.route import Point, Route
    from app.schemas.travel import TravelRequest, TripCostInputs

    attr = Attraction(
        place_id="a1",
        name="Museum",
        latitude=17.3713,
        longitude=78.4804,
        category="museum",
        opening_hours_status="verified",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 18, "minute": 0}}
                for d in range(7)
            ]
        ),
        source="google_places",
        country="India",
        visit_duration_minutes=60,
        admission_price_paise=10000,
        field_provenance={
            "visit_duration": FieldProvenance(status="user_provided"),
            "admission_price": FieldProvenance(status="verified_provider"),
        },
    )
    hotel_pt = Point(latitude=17.4126, longitude=78.4480)
    attr_pt = Point(latitude=attr.latitude, longitude=attr.longitude)
    now = datetime(2027, 1, 1, tzinfo=UTC)
    routes = [
        Route(
            origin=hotel_pt,
            destination=attr_pt,
            travel_mode="DRIVE",
            distance_meters=2000,
            duration_seconds=300.0,
            route_status="available",
            source="google_routes",
            retrieved_at=now,
        ),
        Route(
            origin=attr_pt,
            destination=hotel_pt,
            travel_mode="DRIVE",
            distance_meters=2000,
            duration_seconds=300.0,
            route_status="available",
            source="google_routes",
            retrieved_at=now,
        ),
    ]
    trip = TravelRequest(
        origin="Pune",
        destination="Hyderabad",
        departure_date=MON,
        return_date=TUE,
        travellers=1,
        interests=[],
        budget=5000.0,  # 500_000 paise
        currency="INR",
        hotel=hotel_pt,
        cost_inputs=TripCostInputs(
            transport_paise=100_000,
            transport_provenance="confirmed",
            hotel_paise=200_000,
            hotel_provenance="confirmed",
            meals_paise=100_000,
            meals_provenance="confirmed",
            other_paise=0,
            other_provenance="confirmed",
        ),
    )
    req = OptimizationRequest(
        trip=trip,
        selected=[Selection(attraction=attr)],
        days=[AvailableDay(date=MON, start=540, end=1020)],
        hotel=hotel_pt,
        routes=routes,
        travel_mode="DRIVE",
        max_daily_travel_minutes=60,
        cost_inputs=None,
    )
    res_ok = optimize_itinerary(req)
    assert res_ok.status == "optimized"
    assert res_ok.budget_verified is True
    assert res_ok.known_cost_paise == 410_000

    # When trip.cost_inputs pushes known costs over trip.budget, hard budget constraint reports infeasible
    over_trip = trip.model_copy(update={"budget": 3500.0})
    res_over = optimize_itinerary(req.model_copy(update={"trip": over_trip}))
    assert res_over.status == "infeasible"
    assert any("exceed the trip budget" in w for w in res_over.warnings)


def test_canonical_category_preference_matching_retains_historical_over_closer_mall():
    from app.schemas.attraction import Attraction, FieldProvenance, Hours
    from app.schemas.optimization import AvailableDay, Selection
    from app.schemas.route import Point, Route
    from app.schemas.travel import TravelRequest

    hist = Attraction(
        place_id="hist_far",
        name="Golconda Fort",
        latitude=17.3833,
        longitude=78.4011,
        category="historical_landmark",
        primary_category="historical_landmark",
        canonical_category="historical landmarks",
        opening_hours_status="verified",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 18, "minute": 0}}
                for d in range(7)
            ]
        ),
        source="google_places",
        country="India",
        visit_duration_minutes=60,
        field_provenance={"visit_duration": FieldProvenance(status="user_provided")},
    )
    mall = Attraction(
        place_id="mall_near",
        name="City Mall",
        latitude=17.4100,
        longitude=78.4500,
        category="shopping_mall",
        primary_category="shopping_mall",
        canonical_category="shopping areas",
        opening_hours_status="verified",
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 18, "minute": 0}}
                for d in range(7)
            ]
        ),
        source="google_places",
        country="India",
        visit_duration_minutes=60,
        field_provenance={"visit_duration": FieldProvenance(status="user_provided")},
    )
    hotel_pt = Point(latitude=17.4126, longitude=78.4480)
    pts = [Point(latitude=hist.latitude, longitude=hist.longitude), Point(latitude=mall.latitude, longitude=mall.longitude), hotel_pt]
    now = datetime(2027, 1, 1, tzinfo=UTC)
    routes = []
    for o in pts:
        for d in pts:
            if o == d:
                continue
            is_mall_leg = (o == pts[1] or d == pts[1]) and (o == hotel_pt or d == hotel_pt)
            routes.append(
                Route(
                    origin=o,
                    destination=d,
                    travel_mode="DRIVE",
                    distance_meters=500 if is_mall_leg else 4000,
                    duration_seconds=120.0 if is_mall_leg else 600.0,
                    route_status="available",
                    source="google_routes",
                    retrieved_at=now,
                )
            )
    trip = TravelRequest(
        origin="Pune",
        destination="Hyderabad",
        departure_date=MON,
        return_date=TUE,
        travellers=1,
        interests=["Historical"],
        budget=5000.0,
        currency="INR",
        hotel=hotel_pt,
    )
    # Day only allows 1 visit (90 minutes total, each visit is 60 minutes)
    req = OptimizationRequest(
        trip=trip,
        selected=[Selection(attraction=mall), Selection(attraction=hist)],
        days=[AvailableDay(date=MON, start=540, end=630)],
        hotel=hotel_pt,
        routes=routes,
        travel_mode="DRIVE",
        max_daily_travel_minutes=60,
        allow_exclusions=True,
    )
    res = optimize_itinerary(req)
    assert [v.place_id for d in res.days for v in d.visits] == ["hist_far"]
    assert res.excluded_place_ids == ["mall_near"]


def test_requested_order_cannot_override_opening_hours():
    data = request()
    data["preserve_selection_order"] = True
    data["selected"][0]["verified_windows"][MON] = [{"start": 900, "end": 950}]
    data["selected"][1]["verified_windows"][MON] = [{"start": 600, "end": 640}]
    result = solve(data)
    assert result.status == "infeasible" and result.alternatives
    data["selected"].reverse()
    result = solve(data)
    assert [v.place_id for v in result.days[0].visits] == ["1", "0"]
    assert result.solver_optimality == "optimal"
