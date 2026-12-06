"""Deterministic restaurant discovery and meal-window recommendation service (Milestone 7.6)."""

from datetime import date
from math import asin, cos, radians, sin, sqrt
from typing import Literal, Sequence

from app.schemas.attraction import Attraction
from app.schemas.hospitality import (
    RankedRestaurant,
    RestaurantCandidate,
    RestaurantSearchCriteria,
)
from app.schemas.optimization import Selection
from app.schemas.route import Point
from app.schemas.travel import TravelRequest
from app.services.opening_windows import evaluate_windows
from app.tools.attraction_server import get_hotel_provider
from app.tools.serpapi_places import SerpApiPlacesProvider

MEAL_WINDOWS: dict[str, tuple[int, int]] = {
    "breakfast": (450, 630),   # 07:30 - 10:30
    "lunch": (720, 900),       # 12:00 - 15:00
    "dinner": (1140, 1350),    # 19:00 - 22:30
}


def _haversine_km(a: Point, b: Point) -> float:
    r = 6371.0
    d_lat = radians(b.latitude - a.latitude)
    d_lon = radians(b.longitude - a.longitude)
    h = (
        sin(d_lat / 2) ** 2
        + cos(radians(a.latitude)) * cos(radians(b.latitude)) * sin(d_lon / 2) ** 2
    )
    return 2 * r * asin(sqrt(min(1.0, h)))


async def discover_restaurants(
    criteria: RestaurantSearchCriteria,
    *,
    trip: TravelRequest,
    center: Point | None = None,
    provider: SerpApiPlacesProvider | None = None,
) -> list[RestaurantCandidate]:
    """Discover normalized restaurants near a stop or destination.

    Vegetarian filtering relies strictly on explicit provider-reported
    ``vegetarian_supported`` flags or ``dietary_tags``, never restaurant names.
    """
    active_provider = provider or get_hotel_provider()
    raw = await active_provider.search_restaurants(
        destination=trip.destination if center is None else None,
        center=center,
        cuisine=criteria.cuisine,
    )

    seen: set[str] = set()
    out: list[RestaurantCandidate] = []
    for cand in raw:
        if cand.place_id in seen:
            continue
        seen.add(cand.place_id)
        if center is not None:
            dist_m = _haversine_km(center, Point(latitude=cand.latitude, longitude=cand.longitude)) * 1000.0
            if dist_m > criteria.radius_meters:
                continue
        if criteria.vegetarian_only and cand.vegetarian_supported is not True:
            continue
        if (
            criteria.max_price_level is not None
            and cand.price_level is not None
            and cand.price_level > criteria.max_price_level
        ):
            continue
        if criteria.dietary_constraints:
            tags_low = {t.casefold() for t in cand.dietary_tags}
            if not any(d.casefold() in tags_low for d in criteria.dietary_constraints):
                continue
        out.append(cand)
    return out


def _check_meal_window_compatibility(
    cand: RestaurantCandidate,
    *,
    day_date: date | None,
    meal_window: Literal["breakfast", "lunch", "dinner"] | None,
) -> bool | None:
    if meal_window is None or day_date is None or cand.opening_hours_status != "verified" or cand.opening_hours is None:
        return None
    w_start, w_end = MEAL_WINDOWS[meal_window]
    dummy_attr = Attraction(
        place_id=cand.place_id,
        name=cand.name,
        latitude=cand.latitude,
        longitude=cand.longitude,
        category="restaurant",
        opening_hours_status=cand.opening_hours_status,
        opening_hours=cand.opening_hours,
        source=cand.source,
    )
    ev = evaluate_windows(Selection(attraction=dummy_attr), day_date)
    if ev.schedule_status == "closed" or not ev.intervals:
        return False
    # Need at least 45 minutes overlap with the meal window
    for a, b in ev.intervals:
        if min(b, w_end) - max(a, w_start) >= 45:
            return True
    return False


def rank_restaurants(
    candidates: Sequence[RestaurantCandidate],
    *,
    anchor_points: Sequence[Point] = (),
    criteria: RestaurantSearchCriteria | None = None,
    day_date: date | None = None,
) -> list[RankedRestaurant]:
    """Deterministically rank restaurants by proximity, rating, price, and meal-window fit."""
    meal_window = criteria.meal_window if criteria else None
    ranked: list[RankedRestaurant] = []
    for cand in candidates:
        penalties: list[str] = []
        breakdown: dict[str, float] = {}

        # 1. Proximity
        dist_km: float | None = None
        if anchor_points:
            pt = Point(latitude=cand.latitude, longitude=cand.longitude)
            dist_km = round(min(_haversine_km(pt, a) for a in anchor_points), 2)
            prox_score = max(0.0, 40.0 * max(0.0, 1.0 - (dist_km / 5.0)))
        else:
            prox_score = 20.0
        breakdown["proximity"] = round(prox_score, 2)

        # 2. Rating
        if cand.rating is not None:
            rating_score = (cand.rating / 5.0) * 35.0
        else:
            rating_score = 10.0
            penalties.append("Rating unavailable")
        breakdown["rating"] = round(rating_score, 2)

        # 3. Price level
        if cand.price_level is not None:
            price_score = max(5.0, 15.0 - (cand.price_level - 1) * 3.0)
        else:
            price_score = 5.0
            penalties.append("Price level unavailable")
        breakdown["price"] = round(price_score, 2)

        # 4. Meal window compatibility
        compat = _check_meal_window_compatibility(
            cand, day_date=day_date, meal_window=meal_window
        )
        if compat is True:
            window_score = 10.0
        elif compat is False:
            window_score = 0.0
            penalties.append(f"Closed during {meal_window} window")
        else:
            window_score = 5.0
            if meal_window is not None:
                penalties.append("Opening hours unverified for meal window")
        breakdown["meal_window"] = round(window_score, 2)

        total = round(sum(breakdown.values()), 2)
        parts = [f"score {total}/100"]
        if dist_km is not None:
            parts.append(f"{dist_km} km from itinerary stop")
        if cand.rating is not None:
            parts.append(f"rated {cand.rating}/5")
        if cand.vegetarian_supported is True:
            parts.append("vegetarian-verified")
        if penalties:
            parts.append("notes: " + "; ".join(penalties))

        ranked.append(
            RankedRestaurant(
                candidate=cand,
                score=total,
                distance_km=dist_km,
                meal_window_compatible=compat,
                score_breakdown=breakdown,
                penalties=penalties,
                explanation=", ".join(parts),
            )
        )
    ranked.sort(key=lambda r: (-r.score, r.candidate.name))
    return ranked
