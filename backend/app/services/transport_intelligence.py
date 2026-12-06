"""Intercity transport search, partial-failure handling, and deterministic ranking (Milestone 7.7)."""

import asyncio
from datetime import date
from typing import Sequence

from app.schemas.transport import (
    CategorySearchStatus,
    DeparturePreference,
    FlightCandidate,
    RankedTransportOption,
    TransportCandidate,
    TransportMode,
    TransportSearchCriteria,
    TransportSearchResponse,
)
from app.schemas.travel import TravelRequest
from app.services.opening_windows import INDIA_TZ
from app.tools.providers import ProviderError
from app.tools.transport_providers import (
    BusProvider,
    FlightProvider,
    TrainProvider,
    get_bus_provider,
    get_flight_provider,
    get_train_provider,
)


def _matches_departure_pref(dep_hour: int, pref: DeparturePreference) -> bool:
    if pref == "any":
        return True
    if pref == "morning":
        return 5 <= dep_hour < 12
    if pref == "afternoon":
        return 12 <= dep_hour < 17
    if pref == "evening":
        return 17 <= dep_hour < 21
    if pref == "overnight":
        return dep_hour >= 21 or dep_hour < 5
    return True


def rank_transport_options(
    candidates: Sequence[TransportCandidate],
    *,
    currency: str = "INR",
    budget_inr: float | None = None,
    departure_preference: DeparturePreference = "any",
    max_fare_inr: float | None = None,
) -> list[RankedTransportOption]:
    """Deterministically score and rank transport candidates with transparent criteria."""
    max_fare_paise = int(round(max_fare_inr * 100)) if max_fare_inr is not None else None
    budget_paise = int(round(budget_inr * 100)) if budget_inr is not None else None

    comparable_fares = [
        c.fare_paise
        for c in candidates
        if c.fare_paise is not None and c.currency == currency
    ]
    min_fare = min(comparable_fares) if comparable_fares else None
    max_fare = max(comparable_fares) if comparable_fares else None
    min_dur = min((c.duration_minutes for c in candidates), default=None)
    max_dur = max((c.duration_minutes for c in candidates), default=None)

    ranked: list[RankedTransportOption] = []
    for cand in candidates:
        penalties: list[str] = []
        breakdown: dict[str, float] = {}

        # 1. Fare score (never compare mismatched currencies)
        comparable_fare: int | None = (
            cand.fare_paise
            if cand.fare_paise is not None and cand.currency == currency
            else None
        )
        if comparable_fare is not None:
            if max_fare_paise is not None and comparable_fare > max_fare_paise:
                penalties.append("Exceeds target max fare")
                fare_score = 5.0
            elif min_fare is not None and max_fare is not None and max_fare > min_fare:
                norm = 1.0 - ((comparable_fare - min_fare) / (max_fare - min_fare))
                fare_score = 10.0 + 25.0 * norm
            else:
                fare_score = 30.0
            if budget_paise is not None and comparable_fare > budget_paise:
                penalties.append("Exceeds total trip budget")
                fare_score = max(0.0, fare_score - 10.0)
        else:
            fare_score = 5.0
            if cand.fare_paise is None:
                penalties.append("Fare unavailable")
            else:
                penalties.append(f"Currency mismatch ({cand.currency} vs {currency})")
        breakdown["fare"] = round(fare_score, 2)

        # 2. Journey duration score
        if min_dur is not None and max_dur is not None and max_dur > min_dur:
            dur_norm = 1.0 - ((cand.duration_minutes - min_dur) / (max_dur - min_dur))
            dur_score = 5.0 + 25.0 * dur_norm
        else:
            dur_score = 25.0
        breakdown["duration"] = round(dur_score, 2)

        # 3. Stops / transfers
        stops = cand.stops if isinstance(cand, FlightCandidate) else 0
        stops_score = max(0.0, 15.0 - stops * 7.5)
        if stops > 0:
            penalties.append(f"{stops} stop(s)")
        breakdown["stops"] = round(stops_score, 2)

        # 4. Departure window preference
        dep_local = cand.departure_time.astimezone(INDIA_TZ)
        if _matches_departure_pref(dep_local.hour, departure_preference):
            dep_score = 15.0
        else:
            dep_score = 5.0
            if departure_preference != "any":
                penalties.append(f"Outside {departure_preference} departure window")
        breakdown["departure_preference"] = round(dep_score, 2)

        # 5. Availability & price verification confidence
        conf_score = 0.0
        if cand.availability_status == "available":
            conf_score += 5.0
        else:
            penalties.append(f"Availability {cand.availability_status}")
        if cand.price_verification == "provider_reported":
            conf_score += 5.0
        elif cand.price_verification == "estimated":
            conf_score += 2.5
        breakdown["confidence"] = round(conf_score, 2)

        total = round(sum(breakdown.values()), 2)
        parts = [f"{cand.mode} score {total}/100"]
        if comparable_fare is not None:
            parts.append(f"₹{comparable_fare / 100:,.0f} ({cand.price_verification})")
        parts.append(f"{cand.duration_minutes} min")
        if penalties:
            parts.append("notes: " + "; ".join(penalties))

        ranked.append(
            RankedTransportOption(
                candidate=cand,
                score=total,
                total_fare_paise=comparable_fare,
                score_breakdown=breakdown,
                penalties=penalties,
                explanation=", ".join(parts),
            )
        )

    ranked.sort(key=lambda r: (-r.score, r.candidate.duration_minutes, r.candidate.candidate_id))
    return ranked


def _classify_provider_error(mode: TransportMode, exc: Exception) -> CategorySearchStatus:
    msg = str(exc)
    if "unimplemented" in msg:
        return CategorySearchStatus(
            mode=mode,
            status="unimplemented",
            error_code=msg.split(":", 1)[0],
            message=msg,
        )
    if "unconfigured" in msg or "unavailable" in msg:
        return CategorySearchStatus(
            mode=mode,
            status="provider_unavailable",
            error_code=msg.split(":", 1)[0],
            message=msg,
        )
    return CategorySearchStatus(
        mode=mode,
        status="provider_error",
        error_code=msg.split(":", 1)[0] if isinstance(exc, ProviderError) else "unexpected_error",
        message=msg,
    )


async def search_intercity_transport(
    criteria: TransportSearchCriteria,
    *,
    trip: TravelRequest | None = None,
    flight_provider: FlightProvider | None = None,
    train_provider: TrainProvider | None = None,
    bus_provider: BusProvider | None = None,
) -> TransportSearchResponse:
    """Search flights, trains, and buses independently with partial-failure tolerance."""
    origin = criteria.origin or (trip.origin if trip else "")
    destination = criteria.destination or (trip.destination if trip else "")
    travel_date: date = criteria.travel_date or (
        trip.departure_date if trip else date.today()
    )
    passengers = criteria.passengers or (trip.travellers if trip else 1)
    currency = trip.currency if trip else "INR"
    budget_inr = trip.budget if trip else None

    if not origin.strip() or not destination.strip():
        raise ValueError("Origin and destination are required for transport search")

    modes = list(dict.fromkeys(criteria.modes))
    tasks = []
    for mode in modes:
        if mode == "flight":
            prov = flight_provider or get_flight_provider()
            tasks.append((mode, prov.search_flights(origin, destination, travel_date, passengers)))
        elif mode == "train":
            prov_t = train_provider or get_train_provider()
            tasks.append((mode, prov_t.search_trains(origin, destination, travel_date, passengers)))
        elif mode == "bus":
            prov_b = bus_provider or get_bus_provider()
            tasks.append((mode, prov_b.search_buses(origin, destination, travel_date, passengers)))

    results = await asyncio.gather(*(coro for _, coro in tasks), return_exceptions=True)

    statuses: list[CategorySearchStatus] = []
    all_candidates: list[TransportCandidate] = []
    seen_keys: set[tuple[str, str]] = set()
    max_fare_paise = (
        int(round(criteria.max_fare_inr * 100))
        if criteria.max_fare_inr is not None
        else None
    )

    for (mode, _), res in zip(tasks, results):
        if isinstance(res, Exception):
            statuses.append(_classify_provider_error(mode, res))
            continue
        items = list(res)
        if not items:
            statuses.append(CategorySearchStatus(mode=mode, status="no_results"))
            continue
        statuses.append(
            CategorySearchStatus(
                mode=mode,
                status="ok",
                provider=items[0].provider,
            )
        )
        for item in items:
            key = (item.mode, item.candidate_id)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            if criteria.direct_only and isinstance(item, FlightCandidate) and item.stops > 0:
                continue
            if (
                max_fare_paise is not None
                and item.fare_paise is not None
                and item.currency == currency
                and item.fare_paise > max_fare_paise
            ):
                continue
            all_candidates.append(item)

    ranked = rank_transport_options(
        all_candidates,
        currency=currency,
        budget_inr=budget_inr,
        departure_preference=criteria.departure_preference,
        max_fare_inr=criteria.max_fare_inr,
    )
    return TransportSearchResponse(
        origin=origin,
        destination=destination,
        travel_date=travel_date,
        passengers=passengers,
        category_statuses=statuses,
        ranked_options=ranked,
    )
