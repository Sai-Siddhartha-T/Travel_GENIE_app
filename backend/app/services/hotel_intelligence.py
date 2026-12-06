"""Deterministic hotel discovery, deduplication, and ranking service (Milestone 7.6)."""

from math import asin, cos, radians, sin, sqrt
from typing import Sequence

from app.schemas.hospitality import (
    HotelCandidate,
    HotelSearchCriteria,
    RankedHotel,
)
from app.schemas.route import Point
from app.schemas.travel import TravelRequest
from app.tools.attraction_server import get_hotel_provider
from app.tools.serpapi_places import HotelOption, SerpApiPlacesProvider


def _haversine_km(a: Point, b: Point) -> float:
    r = 6371.0
    d_lat = radians(b.latitude - a.latitude)
    d_lon = radians(b.longitude - a.longitude)
    h = (
        sin(d_lat / 2) ** 2
        + cos(radians(a.latitude)) * cos(radians(b.latitude)) * sin(d_lon / 2) ** 2
    )
    return 2 * r * asin(sqrt(min(1.0, h)))


def _norm_name(value: str) -> str:
    return " ".join(value.strip().casefold().split())


async def discover_hotels(
    criteria: HotelSearchCriteria,
    *,
    trip: TravelRequest,
    hotel_provider: SerpApiPlacesProvider | None = None,
) -> list[HotelCandidate]:
    """Discover and normalize hotel candidates without fabricating prices or availability."""
    destination = criteria.destination or trip.destination
    check_in = criteria.check_in_date or trip.departure_date
    check_out = criteria.check_out_date or trip.return_date
    if check_out <= check_in:
        raise ValueError("Hotel check-out date must follow check-in date")
    guests = criteria.guests or trip.travellers
    rooms = criteria.rooms

    provider = hotel_provider or get_hotel_provider()
    raw_options: list[HotelOption] = await provider.search_hotels(
        destination,
        check_in.isoformat(),
        check_out.isoformat(),
        guests=guests,
        rooms=rooms,
    )

    seen_ids: set[str] = set()
    seen_names: set[tuple[str, float | None, float | None]] = set()
    candidates: list[HotelCandidate] = []
    for opt in raw_options:
        hid = opt.hotel_id or f"hotel_{_norm_name(opt.name).replace(' ', '_')}"
        name_key = (_norm_name(opt.name), opt.latitude, opt.longitude)
        if hid in seen_ids or name_key in seen_names:
            continue
        seen_ids.add(hid)
        seen_names.add(name_key)
        candidates.append(
            HotelCandidate(
                hotel_id=hid,
                name=opt.name,
                address=opt.address,
                latitude=opt.latitude,
                longitude=opt.longitude,
                rating=opt.rating,
                review_count=opt.review_count,
                price_paise=opt.price_paise,
                currency=opt.currency,
                price_basis=opt.price_basis,  # type: ignore[arg-type]
                check_in_date=check_in,
                check_out_date=check_out,
                guests=guests,
                rooms=rooms,
                amenities=list(opt.amenities),
                hotel_category=opt.hotel_category,
                image_url=opt.image_url,
                availability_status=opt.availability_status,  # type: ignore[arg-type]
                price_verification=opt.price_verification,  # type: ignore[arg-type]
                source=opt.source,
                retrieved_at=opt.retrieved_at,
                is_booking_confirmed=False,
            )
        )
    return candidates


def rank_hotels(
    candidates: Sequence[HotelCandidate],
    *,
    trip: TravelRequest,
    anchor_points: Sequence[Point] = (),
    criteria: HotelSearchCriteria | None = None,
) -> list[RankedHotel]:
    """Deterministically score and rank hotel candidates with transparent criteria."""
    target_check_in = (criteria.check_in_date if criteria else None) or trip.departure_date
    target_check_out = (criteria.check_out_date if criteria else None) or trip.return_date
    nights = max(1, (target_check_out - target_check_in).days)
    max_nightly_paise = (
        int(round(criteria.max_nightly_price_inr * 100))
        if criteria and criteria.max_nightly_price_inr is not None
        else None
    )
    req_amenities = [a.casefold() for a in (criteria.required_amenities if criteria else [])]
    req_cat = criteria.hotel_category.casefold() if criteria and criteria.hotel_category else None

    ranked: list[RankedHotel] = []
    for cand in candidates:
        penalties: list[str] = []
        breakdown: dict[str, float] = {}

        # 1. Price comparability check: never compare mismatched currencies or date ranges
        comparable_nightly: int | None = None
        comparable_total: int | None = None
        dates_match = (
            cand.check_in_date == target_check_in and cand.check_out_date == target_check_out
        )
        currency_match = cand.currency == trip.currency
        if cand.price_paise is not None and dates_match and currency_match:
            if cand.price_basis == "per_night":
                comparable_nightly = cand.price_paise
                comparable_total = cand.price_paise * nights
            elif cand.price_basis == "total_stay":
                comparable_total = cand.price_paise
                comparable_nightly = int(round(cand.price_paise / nights))

        if comparable_nightly is not None:
            if max_nightly_paise is not None and comparable_nightly > max_nightly_paise:
                over_ratio = min(1.0, (comparable_nightly - max_nightly_paise) / max(1, max_nightly_paise))
                price_score = max(0.0, 20.0 * (1.0 - over_ratio))
                penalties.append("Exceeds target nightly price cap")
            else:
                budget_paise = int(trip.budget * 100)
                stay_ratio = (comparable_total or 0) / max(1, budget_paise)
                price_score = max(5.0, min(35.0, 35.0 * (1.0 - min(1.0, stay_ratio))))
        else:
            price_score = 5.0
            if cand.price_paise is None:
                penalties.append("Price unavailable")
            elif not currency_match:
                penalties.append(f"Currency mismatch ({cand.currency} vs {trip.currency})")
            elif not dates_match:
                penalties.append("Date range mismatch")
        breakdown["price"] = round(price_score, 2)

        # 2. Proximity to planned attractions
        avg_dist_km: float | None = None
        est_travel_min: float | None = None
        if cand.latitude is not None and cand.longitude is not None and anchor_points:
            h_pt = Point(latitude=cand.latitude, longitude=cand.longitude)
            dists = [_haversine_km(h_pt, a) for a in anchor_points]
            avg_dist_km = round(sum(dists) / len(dists), 2)
            # Conservative urban estimate (~25 km/h) for ranking only, never for CP-SAT
            est_travel_min = round((avg_dist_km / 25.0) * 60.0, 1)
            prox_score = max(0.0, 30.0 * max(0.0, 1.0 - (avg_dist_km / 15.0)))
        else:
            prox_score = 5.0
            if cand.latitude is None:
                penalties.append("Coordinates unavailable")
        breakdown["proximity"] = round(prox_score, 2)

        # 3. Rating & reviews
        if cand.rating is not None:
            rating_score = (cand.rating / 5.0) * 20.0
        else:
            rating_score = 5.0
            penalties.append("Rating unavailable")
        breakdown["rating"] = round(rating_score, 2)

        # 4. Amenities & category
        amenity_score = 10.0
        if req_amenities:
            lower_am = {a.casefold() for a in cand.amenities}
            matched = sum(1 for a in req_amenities if a in lower_am)
            amenity_score = 10.0 * (matched / len(req_amenities))
            if matched < len(req_amenities):
                penalties.append("Missing requested amenities")
        if req_cat:
            if cand.hotel_category and req_cat in cand.hotel_category.casefold():
                amenity_score += 5.0
            else:
                penalties.append("Category mismatch or unknown")
        else:
            amenity_score += 5.0
        breakdown["amenities_category"] = round(amenity_score, 2)

        total_score = round(sum(breakdown.values()), 2)
        parts = [f"score {total_score}/100"]
        if comparable_nightly is not None:
            parts.append(f"₹{comparable_nightly / 100:,.0f}/night")
        if avg_dist_km is not None:
            parts.append(f"avg {avg_dist_km} km from stops")
        if cand.rating is not None:
            parts.append(f"rated {cand.rating}/5")
        if penalties:
            parts.append("notes: " + "; ".join(penalties))

        ranked.append(
            RankedHotel(
                candidate=cand,
                score=total_score,
                comparable_nightly_paise=comparable_nightly,
                comparable_total_stay_paise=comparable_total,
                avg_distance_km=avg_dist_km,
                estimated_travel_minutes=est_travel_min,
                score_breakdown=breakdown,
                penalties=penalties,
                explanation=", ".join(parts),
            )
        )

    ranked.sort(key=lambda r: (-r.score, r.candidate.name))
    return ranked
