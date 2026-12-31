"""Phase 3 service boundary. No network, workflow, database or model dependencies."""
from datetime import datetime, time, timedelta
from decimal import Decimal
from math import ceil

from ortools.sat.python import cp_model

from app.schemas.optimization import OptimizationRequest, OptimizationResult, OptimizedDay, ScheduledVisit
from app.schemas.travel import HotelOrigin
from app.services import opening_windows
from app.services.budget import calculate_budget_breakdown
from app.services.temporal_constraints import validate_hotel_transport_consistency
from app.services.validation import validate_trip_constraints
from app.tools.providers import category_matches

INDIA_TZ = getattr(opening_windows, "INDIA_TZ", opening_windows.INDIA)


def _evaluate_day_windows(selection, day_date) -> tuple[list[tuple[int, int]], str | None, str]:
    """Evaluate attraction opening windows using Worker 1's evaluate_windows when available."""
    business_status = getattr(selection.attraction, "business_status", "unknown")
    evaluate_fn = getattr(opening_windows, "evaluate_windows", None)
    if evaluate_fn is not None:
        evaluation = evaluate_fn(selection, day_date)
        intervals = evaluation.intervals
        warning = evaluation.warning
        schedule_status = evaluation.schedule_status
        if business_status in ("closed_permanently", "closed_temporarily") and schedule_status != "closed":
            return [], f"Attraction is {business_status.replace('_', ' ')}", "closed"
        return intervals, warning, schedule_status

    if business_status in ("closed_permanently", "closed_temporarily"):
        return [], f"Attraction is {business_status.replace('_', ' ')}", "closed"
    intervals, warning = opening_windows.windows(selection, day_date)
    if warning and not intervals:
        status = "closed" if "closed" in warning.casefold() else "unparseable"
        return intervals, warning, status
    if not intervals:
        return intervals, warning, "closed"
    if warning:
        return intervals, warning, "conditional"
    return intervals, warning, "verified"


def _effective_visit_duration(selection, default_visit_minutes: int | None) -> tuple[int | None, bool]:
    if selection.visit_minutes is not None:
        return selection.visit_minutes, False
    attr_duration = getattr(selection.attraction, "visit_duration_minutes", None)
    if attr_duration is not None:
        prov_map = getattr(selection.attraction, "field_provenance", None) or {}
        dur_prov = prov_map.get("visit_duration")
        dur_status = getattr(dur_prov, "status", None) if dur_prov is not None else None
        is_estimated = dur_status not in ("verified_provider", "user_provided")
        return attr_duration, is_estimated
    return default_visit_minutes, True


def _effective_admission_paise(selection) -> tuple[int | None, bool]:
    """Return (per_traveller_paise, is_confirmed_or_quoted)."""
    if selection.admission_paise is not None:
        attr_price = getattr(selection.attraction, "admission_price_paise", None)
        prov_map = getattr(selection.attraction, "field_provenance", None) or {}
        adm_prov = prov_map.get("admission_price")
        adm_status = getattr(adm_prov, "status", None) if adm_prov is not None else None
        if attr_price is not None and selection.admission_paise == attr_price and adm_status in ("estimated", "mock_fixture"):
            return selection.admission_paise, False
        return selection.admission_paise, True
    attr_price = getattr(selection.attraction, "admission_price_paise", None)
    if attr_price is None:
        return None, False
    prov_map = getattr(selection.attraction, "field_provenance", None) or {}
    adm_prov = prov_map.get("admission_price")
    adm_status = getattr(adm_prov, "status", None) if adm_prov is not None else None
    return attr_price, adm_status in ("verified_provider", "user_provided")


def optimize_itinerary(request: OptimizationRequest) -> OptimizationResult:
    validate_trip_constraints(request.trip)
    hotel_obj = request.hotel if isinstance(request.hotel, HotelOrigin) else None
    if request.trip.transport_timeline is not None:
        validate_hotel_transport_consistency(hotel_obj, request.trip.transport_timeline)
        if (
            hotel_obj is not None
            and hotel_obj.has_coordinates
            and request.trip.transport_timeline.transfer_duration_minutes is None
        ):
            return OptimizationResult(
                status="incomplete",
                solver_status="not_run",
                solver_optimality="incomplete",
                warnings=["Terminal transfer measurements are incomplete for the selected transport."],
                alternatives=[
                    "Ensure terminal coordinates and directed routes between the terminal and hotel are available."
                ],
            )
    selected = request.selected
    n = len(selected)
    mandated_set = set(request.mandated_place_ids)
    for item in selected:
        if item.attraction.country and item.attraction.country.strip().casefold() not in {"in", "india", "ind"}:
            raise ValueError(f"Selected place {item.attraction.place_id} is outside India")

    unknown_countries = [s.attraction.place_id for s in selected if not (s.attraction.country or s.confirmed_country)]
    if unknown_countries and (not request.allow_exclusions or any(pid in mandated_set for pid in unknown_countries)):
        return OptimizationResult(
            status="incomplete",
            solver_status="not_run",
            solver_optimality="incomplete",
            warnings=["Country unknown: " + ", ".join(unknown_countries)],
            alternatives=["Confirm the selected attractions are in India."],
        )

    duration_info = [_effective_visit_duration(s, request.default_visit_minutes) for s in selected]
    lengths = [length for length, _ in duration_info]
    duration_estimated_flags = [est for _, est in duration_info]
    unknown_lengths = [s.attraction.place_id for s, length in zip(selected, lengths) if length is None]
    if unknown_lengths and (not request.allow_exclusions or any(pid in mandated_set for pid in unknown_lengths)):
        return OptimizationResult(
            status="incomplete",
            solver_status="not_run",
            solver_optimality="incomplete",
            warnings=["Missing visit duration: " + ", ".join(unknown_lengths)],
            alternatives=["Supply visit minutes or authorize a default estimate."],
        )

    model = cp_model.CpModel()
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    solver.parameters.max_deterministic_time = 5

    hotel = request.hotel
    if hotel is None:
        hotel_status = "not_supplied"
    elif isinstance(hotel, HotelOrigin) and not hotel.has_coordinates:
        hotel_status = "coordinates_missing"
    else:
        hotel_status = "configured"

    locations = [(s.attraction.latitude, s.attraction.longitude) for s in selected]
    locations.append((hotel.latitude, hotel.longitude) if hotel_status == "configured" else None)
    depot = n

    routes = {}
    for leg in sorted(request.routes, key=lambda r: r.retrieved_at):
        if leg.travel_mode == request.travel_mode:
            routes[(leg.origin.latitude, leg.origin.longitude), (leg.destination.latitude, leg.destination.longitude)] = leg

    visits, arrivals, arcs, assumptions = {}, {}, {}, {}
    loads, travel_terms, distance_terms, preference_terms, comfort_penalties, empty_vars = [], [], [], [], [], []
    usable_days = [0] * n
    day_hotel_flags: list[tuple[bool, bool]] = []
    missing_route_pairs: list[dict] = []
    seen_missing_pairs: set[tuple[str, str, str]] = set()
    incomplete = False
    issues: set[str] = set()
    if unknown_lengths:
        issues.add("Missing visit duration: " + ", ".join(unknown_lengths))
    if unknown_countries:
        issues.add("Country unknown: " + ", ".join(unknown_countries))

    for d, day in enumerate(request.days):
        if hotel_status == "configured" and isinstance(hotel, HotelOrigin):
            hotel_active = (
                (hotel.check_in_date is None or day.date >= hotel.check_in_date)
                and (hotel.check_out_date is None or day.date <= hotel.check_out_date)
            )
            starts_at_hotel = hotel_active
            returns_to_hotel = hotel_active and (
                hotel.check_out_date is None
                or day.date < hotel.check_out_date
                or request.return_to_hotel_on_checkout
            )
        elif hotel_status == "configured":
            starts_at_hotel = True
            returns_to_hotel = True
        else:
            starts_at_hotel = False
            returns_to_hotel = False
        day_hotel_flags.append((starts_at_hotel, returns_to_hotel))

        day_travel, circuit = [], []
        empty = model.new_bool_var(f"empty_{d}")
        empty_vars.append(empty)
        circuit.append((depot, depot, empty))

        check_early = day.start < request.preferred_day_start
        check_late = day.end > request.preferred_day_end

        for i, s in enumerate(selected):
            visit = visits[d, i] = model.new_bool_var(f"visit_{d}_{i}")
            arrival = arrivals[d, i] = model.new_int_var(0, 1440, f"start_{d}_{i}")
            model.add(arrival == 0).only_enforce_if(~visit)
            circuit.append((i, i, ~visit))

            intervals, warning, schedule_status = _evaluate_day_windows(s, day.date)
            assumptions[d, i] = warning
            if schedule_status == "unparseable":
                incomplete = True
                issues.add(f"{s.attraction.place_id}: {warning}")
            elif schedule_status == "closed" and warning:
                issues.add(f"{s.attraction.place_id}: {warning}")

            fitting = []
            if day.blocked:
                model.add(visit == 0)
            elif s.pinned_day is not None and (d + 1) != s.pinned_day:
                model.add(visit == 0)
            elif lengths[i] is not None and s.attraction.place_id not in unknown_countries:
                for a, b in intervals:
                    low, high = max(a, day.start), min(b, day.end) - lengths[i]
                    if low <= high:
                        fitting.append((low, high))
            if fitting:
                usable_days[i] += 1
                model.add_linear_expression_in_domain(arrival, cp_model.Domain.from_intervals(fitting)).only_enforce_if(visit)
            else:
                model.add(visit == 0)
                if s.pinned_day == d + 1:
                    issues.add(
                        f"{s.attraction.place_id} cannot fit within opening/day hours on pinned day {s.pinned_day}."
                    )

            rank = s.priority + int(any(category_matches(s.attraction, token) for token in request.trip.interests))
            if rank:
                preference_terms.append(rank * ((d * 1440 * visit) + arrival))
            if s.preferred_start is not None:
                dev = model.new_int_var(0, 1440, f"deviation_{d}_{i}")
                model.add_abs_equality(dev, arrival - s.preferred_start * visit)
                preference_terms.append(dev)
            if (check_early or check_late) and lengths[i] is not None:
                if check_early:
                    early_pen = model.new_int_var(0, 1440, f"early_pen_{d}_{i}")
                    model.add(early_pen >= request.preferred_day_start - arrival).only_enforce_if(visit)
                    model.add(early_pen == 0).only_enforce_if(~visit)
                    comfort_penalties.append(early_pen)
                if check_late:
                    late_pen = model.new_int_var(0, 1440, f"late_pen_{d}_{i}")
                    model.add(late_pen >= arrival + lengths[i] - request.preferred_day_end).only_enforce_if(visit)
                    model.add(late_pen == 0).only_enforce_if(~visit)
                    comfort_penalties.append(late_pen)

        for i in range(n + 1):
            for j in range(n + 1):
                if i == j:
                    continue
                origin_active = locations[i] is not None and not (i == depot and not starts_at_hotel)
                dest_active = locations[j] is not None and not (j == depot and not returns_to_hotel)
                leg = None
                minutes = 0
                buffer_min = request.transition_buffer_minutes if (i != depot and j != depot) else 0
                if origin_active and dest_active:
                    leg = routes.get((locations[i], locations[j]))
                    if leg is None or leg.route_status == "provider_error" or (
                        leg.route_status == "available" and (leg.distance_meters is None or leg.duration_seconds is None)
                    ):
                        incomplete = True
                        issues.add("Some directed route measurements are missing for the selected travel mode.")
                        origin_id = "hotel" if i == depot else selected[i].attraction.place_id
                        dest_id = "hotel" if j == depot else selected[j].attraction.place_id
                        reason = (
                            "missing_route"
                            if leg is None
                            else ("provider_error" if leg.route_status == "provider_error" else "missing_metrics")
                        )
                        key = (origin_id, dest_id, reason)
                        if key not in seen_missing_pairs:
                            seen_missing_pairs.add(key)
                            missing_route_pairs.append(
                                {
                                    "origin_place_id": origin_id,
                                    "destination_place_id": dest_id,
                                    "origin": {"latitude": locations[i][0], "longitude": locations[i][1]},
                                    "destination": {"latitude": locations[j][0], "longitude": locations[j][1]},
                                    "travel_mode": request.travel_mode,
                                    "reason": reason,
                                }
                            )
                        continue
                    if leg.route_status == "unavailable":
                        continue
                    minutes = ceil(leg.duration_seconds / 60)
                    if minutes > request.max_daily_travel_minutes or minutes + buffer_min > day.end - day.start:
                        continue
                arc = model.new_bool_var(f"arc_{d}_{i}_{j}")
                arcs[d, i, j] = arc, leg
                circuit.append((i, j, arc))
                if leg:
                    day_travel.append(minutes * arc)
                    distance_terms.append(leg.distance_meters * arc)
                end = day.start if i == depot else arrivals[d, i] + (lengths[i] or 0)
                start = day.end if j == depot else arrivals[d, j]
                model.add(start >= end + minutes + buffer_min).only_enforce_if(arc)
        model.add_circuit(circuit)
        model.add(sum(day_travel) <= request.max_daily_travel_minutes)
        travel_terms.extend(day_travel)
        load = model.new_int_var(0, day.end - day.start, f"workload_{d}")
        model.add(load == sum(day_travel) + sum((lengths[i] or 0) * visits[d, i] for i in range(n)))
        loads.append(load)

    for i, count in enumerate(usable_days):
        if count == 0:
            issues.add(f"{selected[i].attraction.place_id}: no available day can fit the visit in its allowed windows.")

    if request.preserve_selection_order:
        previous_start = None
        for i in range(n):
            absolute_start = sum(
                arrivals[d, i] + 1440 * d * visits[d, i] for d in range(len(request.days))
            )
            if previous_start is not None:
                model.add(absolute_start > previous_start)
            previous_start = absolute_start

    retained = []
    for i, s in enumerate(selected):
        keep = model.new_bool_var(f"retained_{i}")
        model.add(sum(visits[d, i] for d in range(len(request.days))) == keep)
        if not request.allow_exclusions or s.attraction.place_id in mandated_set:
            model.add(keep == 1)
        retained.append(keep)
    model.add(sum(retained) >= 1)

    effective_cost_inputs = request.cost_inputs or request.trip.cost_inputs
    known_fixed = 0
    if effective_cost_inputs is not None:
        for amount, prov in (
            (effective_cost_inputs.transport_paise, effective_cost_inputs.transport_provenance),
            (effective_cost_inputs.hotel_paise, effective_cost_inputs.hotel_provenance),
            (effective_cost_inputs.meals_paise, effective_cost_inputs.meals_provenance),
            (effective_cost_inputs.other_paise, effective_cost_inputs.other_provenance),
        ):
            if amount is not None and prov in ("confirmed", "quoted"):
                known_fixed += amount
        if effective_cost_inputs.other_paise is None and request.other_trip_cost_paise is not None:
            known_fixed += request.other_trip_cost_paise
    else:
        known_fixed = request.other_trip_cost_paise or 0

    if (
        (effective_cost_inputs is None or effective_cost_inputs.hotel_paise is None)
        and isinstance(hotel, HotelOrigin)
        and hotel.estimated_nightly_cost_paise is not None
        and hotel.cost_provenance in ("confirmed", "quoted")
    ):
        if hotel.check_in_date and hotel.check_out_date:
            nights = (hotel.check_out_date - hotel.check_in_date).days
        elif hotel.check_in_date is not None:
            nights = (request.trip.return_date - hotel.check_in_date).days
        elif hotel.check_out_date is not None:
            nights = (hotel.check_out_date - request.trip.departure_date).days
        else:
            nights = (request.trip.return_date - request.trip.departure_date).days
        if nights > 0:
            known_fixed += hotel.estimated_nightly_cost_paise * nights

    admission_info = [_effective_admission_paise(s) for s in selected]
    prices = [
        ((adm or 0) * request.trip.travellers if is_known else 0)
        for adm, is_known in admission_info
    ]
    budget = int(Decimal(str(request.trip.budget)) * 100)
    # A known subtotal already exceeding the budget proves infeasibility.
    if known_fixed + sum(prices) > budget:
        model.add(sum(p * k for p, k in zip(prices, retained)) <= budget - known_fixed)

    peak = model.new_int_var(0, 1440, "peak_workload")
    model.add_max_equality(peak, loads)
    score = (
        sum(distance_terms)
        + 100 * sum(travel_terms)
        + 200 * peak
        + sum(preference_terms)
        + 2 * sum(comfort_penalties)
        + 50000 * sum(empty_vars)
    )

    if incomplete:
        return OptimizationResult(
            status="incomplete",
            solver_status="not_run",
            solver_optimality="incomplete",
            missing_route_pairs=missing_route_pairs,
            warnings=sorted(issues),
            alternatives=[
                "Check opening windows and missing route measurements for the selected travel mode.",
                "Supply valid visit durations and country confirmations before scheduling.",
            ],
        )

    # Prefer retaining the maximum number, then optimize among such solutions.
    first_optimal = True
    retention_solver = None
    if request.allow_exclusions:
        model.maximize(sum(retained))
        status = solver.solve(model)
        first_optimal = status == cp_model.OPTIMAL
        if status in (cp_model.FEASIBLE, cp_model.OPTIMAL):
            model.add(sum(retained) == solver.value(sum(retained)))
            retention_solver = solver
            solver = cp_model.CpSolver()
            solver.parameters.CopyFrom(retention_solver.parameters)
    else:
        status = cp_model.OPTIMAL
    if status in (cp_model.FEASIBLE, cp_model.OPTIMAL):
        # For optional visits give higher priority to retaining preferred places.
        for i, s in enumerate(selected):
            preferred = any(category_matches(s.attraction, token) for token in request.trip.interests)
            score += (s.priority + int(preferred)) * 50000 * (1 - retained[i])
            if request.optimize_for == "budget" and prices[i] > 0:
                score += int(prices[i]) * retained[i]
        if request.optimize_for == "fastest":
            score += sum(int(d_val) for d_val in range(0))  # keep base travel weight dominant
        model.minimize(score)
        status = solver.solve(model)
        if status == cp_model.UNKNOWN and retention_solver is not None:
            solver, status = retention_solver, cp_model.FEASIBLE

    if status not in (cp_model.FEASIBLE, cp_model.OPTIMAL):
        mandated_known = known_fixed + sum(
            p for s, p in zip(selected, prices) if s.attraction.place_id in mandated_set
        )
        if (not request.allow_exclusions and known_fixed + sum(prices) > budget) or (
            request.allow_exclusions and mandated_known > budget
        ):
            issues = {"Known group costs exceed the trip budget."}
            incomplete = False
        elif status == cp_model.UNKNOWN:
            issues.add("Search limit reached before a feasible schedule or infeasibility proof.")
        elif status == cp_model.MODEL_INVALID:
            issues.add("The integer model exceeds the solver limits.")
        else:
            issues.add("The allowed visit windows, daily travel caps and directed routes cannot accommodate the selection.")
        is_infeasible = not incomplete and status == cp_model.INFEASIBLE
        return OptimizationResult(
            status="infeasible" if is_infeasible else "incomplete",
            solver_status=solver.status_name(status),
            solver_optimality="infeasible" if is_infeasible else "incomplete",
            missing_route_pairs=missing_route_pairs,
            warnings=sorted(issues),
            alternatives=[
                "Check opening windows and missing route measurements.",
                "Extend daily hours, add an available day, adjust the budget or explicitly permit exclusions.",
            ],
        )

    days = []
    retained_indices = [i for i in range(n) if solver.value(retained[i])]
    excluded = [s.attraction.place_id for i, s in enumerate(selected) if not solver.value(retained[i])]
    known_cost = known_fixed + sum(prices[i] for i in retained_indices)

    if effective_cost_inputs is not None:
        retained_selections = [selected[i] for i in retained_indices]
        breakdown = calculate_budget_breakdown(
            trip=request.trip,
            selections=retained_selections,
            cost_inputs=effective_cost_inputs,
            hotel=hotel,
            other_trip_cost_paise=request.other_trip_cost_paise,
        )
        budget_verified = breakdown.budget_confidence == "verified"
        warnings = [] if budget_verified else list(breakdown.warnings)
    else:
        budget_verified = request.other_trip_cost_paise is not None and all(
            admission_info[i][0] is not None and admission_info[i][1] for i in retained_indices
        )
        warnings = [] if budget_verified else ["Budget feasibility is unknown; known cost is a subtotal in paise."]

    if excluded:
        warnings.append("Authorized exclusions: " + ", ".join(excluded))

    is_optimal = first_optimal and status == cp_model.OPTIMAL
    if not is_optimal:
        warnings.append("Solver reached deterministic search limit and returned a feasible (not proven optimal) schedule.")

    for d, day in enumerate(request.days):
        midnight = datetime.combine(day.date, time.min, tzinfo=INDIA_TZ)
        legs, scheduled, notes = [], [], []
        order = sorted((solver.value(arrivals[d, i]), i) for i in range(n) if solver.value(visits[d, i]))
        starts_at_hotel, returns_to_hotel = day_hotel_flags[d]
        previous = depot
        for start, i in order:
            s = selected[i]
            leg = arcs[d, previous, i][1]
            if leg:
                legs.append(leg)
            if assumptions[d, i]:
                notes.append(f"{s.attraction.place_id}: {assumptions[d, i]}")
            if duration_estimated_flags[i]:
                notes.append(f"{s.attraction.place_id}: estimated visit duration")
            if s.attraction.source == "mock_fixture":
                notes.append(f"{s.attraction.place_id}: mock attraction")
            arrival = midnight + timedelta(minutes=start)
            scheduled.append(
                ScheduledVisit(
                    place_id=s.attraction.place_id,
                    name=s.attraction.name,
                    arrival=arrival,
                    departure=arrival + timedelta(minutes=lengths[i]),
                    visit_minutes=lengths[i],
                    duration_estimated=duration_estimated_flags[i],
                )
            )
            previous = i
        if order:
            return_leg = arcs[d, previous, depot][1]
            if return_leg:
                legs.append(return_leg)
            if not starts_at_hotel and not returns_to_hotel:
                if hotel_status == "not_supplied":
                    notes.append("Open itinerary: accommodation transfers excluded because hotel location is unknown.")
                elif hotel_status == "coordinates_missing":
                    notes.append("Hotel coordinates unavailable: accommodation transfers excluded without inventing coordinates.")
                else:
                    notes.append("Hotel check-in/out dates do not cover this day: accommodation transfers excluded.")
            elif starts_at_hotel and not returns_to_hotel:
                notes.append("Check-out day: return transfer to hotel excluded.")
            elif not starts_at_hotel and returns_to_hotel:
                notes.append("Check-in day: morning transfer from hotel excluded.")
        if any(leg.source == "mock_fixture" for leg in legs):
            notes.append("Travel metrics include mock fixtures.")
        days.append(
            OptimizedDay(
                day_number=(day.date - request.trip.departure_date).days + 1,
                date=day.date,
                visits=scheduled,
                legs=legs,
                travel_seconds=sum(l.duration_seconds for l in legs),
                distance_meters=sum(l.distance_meters for l in legs),
                status="conditional" if notes else "scheduled",
                warnings=notes,
            )
        )
    conditional = not budget_verified or any(d.warnings for d in days)
    if conditional:
        result_status = "conditional"
    elif is_optimal:
        result_status = "optimized"
    else:
        result_status = "feasible"

    return OptimizationResult(
        status=result_status,
        solver_status=solver.status_name(status),
        solver_optimality="optimal" if is_optimal else "feasible",
        days=days,
        excluded_place_ids=excluded,
        missing_route_pairs=missing_route_pairs,
        known_cost_paise=known_cost,
        budget_verified=budget_verified,
        warnings=warnings,
        objective_values={
            "retained_count": n - len(excluded),
            "distance_meters": sum(d.distance_meters for d in days),
            "travel_seconds": sum(d.travel_seconds for d in days),
            "peak_workload_minutes": solver.value(peak),
            "weighted_score": solver.value(score),
        },
    )
