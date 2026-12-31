"""MCP Planner Tool Server for GENIE — CHITRAGUPT Interactive Plan & Launch Orchestration.

Provides strict, reusable MCP-compatible planner tools (usable by both Gemini Live 1
voice, text/SSE orchestration, and AutoGen agents) backed by the authoritative
20-city PostgreSQL catalog and verified landmark coordinates.
"""

from __future__ import annotations

from typing import Any, Literal

from app.db.catalog_db import (
    TWENTY_CITIES,
    query_food_cafes,
    query_hotels,
    query_travel_modes,
)
from app.db.city_landmarks import get_landmark_names_for_city

CHECKPOINT_ORDER: tuple[str, ...] = (
    "cities",
    "dates",
    "travellers",
    "travel_budget",
    "hotel_budget",
    "food_budget",
    "misc_budget",
    "places",
    "review",
)

CHECKPOINT_TO_STEP: dict[str, int] = {
    "cities": 0,
    "dates": 1,
    "travellers": 2,
    "travel_budget": 3,
    "hotel_budget": 3,
    "food_budget": 3,
    "misc_budget": 3,
    "places": 4,
    "review": 5,
}


def resolve_city_name(raw: str | None) -> str | None:
    if not raw:
        return None
    q = raw.strip().lower()
    aliases = {
        "bangalore": "Bengaluru",
        "mysore": "Mysuru",
        "bombay": "Mumbai",
        "calcutta": "Kolkata",
        "madras": "Chennai",
        "puducherry": "Pondicherry",
    }
    if q in aliases:
        return aliases[q]
    for c in TWENTY_CITIES:
        if c["name"].lower() == q or c["id"].lower() == q or c["code"].lower() == q:
            return str(c["name"])
    for c in TWENTY_CITIES:
        if q in c["name"].lower():
            return str(c["name"])
    return raw.strip().title()


def pick_best_transport(
    *,
    origin: str,
    destination: str,
    travellers: int,
    max_total_budget_inr: int | None = None,
    preferred_mode: str | None = None,
    strategy: Literal["cost_efficient", "fastest", "balanced"] = "cost_efficient",
    no_overnight_bus: bool = False,
    ac_train: bool = False,
) -> dict[str, Any] | None:
    """Select the best budget-fitting intercity transport option across modes or for one mode."""
    opts = query_travel_modes(origin=origin, destination=destination)
    if no_overnight_bus:
        non_bus = [t for t in opts if str(t.get("mode_type", "")).upper() != "BUS"]
        if non_bus:
            opts = non_bus
    if preferred_mode and preferred_mode.upper() in ("FLIGHT", "RAIL", "BUS"):
        pm = preferred_mode.upper()
        mode_opts = [t for t in opts if str(t.get("mode_type", "")).upper() == pm]
        if mode_opts:
            opts = mode_opts
        elif pm == "RAIL":
            return {
                "id": f"rail-family-{origin.lower()}-{destination.lower()}",
                "title": f"IRCTC Superfast Express (3A AC) • {origin} → {destination}",
                "subtitle": "AC 3-Tier • Reserved Berths",
                "duration": "6h 15m",
                "priceInr": 680 * max(1, travellers),
                "imageUrl": f"/cities/{destination.lower()}/place-1.jpg",
                "mode": "RAIL",
                "providerName": "IRCTC Railways",
                "serviceCode": "3A-AC",
            }
    if not opts:
        return None
    if ac_train:
        ac_only = [
            t for t in opts
            if any(k in f"{t.get('cabin_class','')} {t.get('tier','')}".upper() for k in ("AC", "3A", "2A", "1A", "CC", "EC"))
        ]
        if ac_only:
            opts = ac_only

    pax = max(1, travellers)
    fitting = [t for t in opts if int(t["price_inr"]) * pax <= max_total_budget_inr] if max_total_budget_inr else opts
    pool = fitting if fitting else opts
    if strategy == "balanced":
        chosen = min(pool, key=lambda x: (int(x["price_inr"]) * (1.25 if str(x.get("mode_type", "")).upper() == "BUS" else 1.0)))
    elif strategy == "fastest":
        chosen = min(pool, key=lambda x: (0 if str(x.get("mode_type", "")).upper() == "FLIGHT" else (1 if str(x.get("mode_type", "")).upper() == "RAIL" else 2), int(x["price_inr"])))
    else:
        # cost_efficient: lowest total INR fare fitting budget across all allowed modes
        chosen = min(pool, key=lambda x: int(x["price_inr"]))

    mode_str = str(chosen.get("mode_type", "RAIL")).upper()
    return {
        "id": chosen["id"],
        "title": f"{chosen['provider_name']} ({chosen['service_code']})",
        "subtitle": f"{chosen['tier'].upper()} • {chosen['cabin_class']} • {chosen['departure_time']} → {chosen['arrival_time']}",
        "duration": chosen["duration_label"],
        "priceInr": int(chosen["price_inr"]) * pax,
        "imageUrl": chosen["image_url"],
        "mode": mode_str,
        "providerName": chosen["provider_name"],
        "serviceCode": chosen["service_code"],
        "fits_budget": (int(chosen["price_inr"]) * pax <= max_total_budget_inr) if max_total_budget_inr else True,
    }


def pick_best_hotel(
    *,
    city: str,
    nights: int,
    max_total_budget_inr: int | None = None,
    strategy: Literal["best_rated", "budget_friendly", "balanced"] = "best_rated",
    family_friendly: bool = False,
) -> dict[str, Any] | None:
    """Pick the best-rated / most budget-friendly hotel inside the stay budget."""
    hotels = query_hotels(city=city)
    if not hotels:
        return None
    n = max(1, nights)
    fitting = [h for h in hotels if int(h["nightly_inr"]) * n <= max_total_budget_inr] if max_total_budget_inr else hotels
    pool = fitting if fitting else hotels
    if family_friendly:
        non_hostels = [h for h in pool if not any(bad in h["hotel_name"].lower() for bad in ("backpacker", "hostel", "dorm"))]
        if non_hostels:
            pool = non_hostels
    if strategy == "budget_friendly":
        chosen = min(pool, key=lambda h: int(h["nightly_inr"]))
    elif strategy == "balanced":
        chosen = max(pool, key=lambda h: float(h.get("star_rating", 0)) / max(1.0, float(h["nightly_inr"]) / 1000.0))
    else:
        chosen = max(pool, key=lambda h: (float(h.get("star_rating", 0)), -int(h["nightly_inr"])))
    return {
        "id": chosen["id"],
        "name": chosen["hotel_name"],
        "tier": f"{chosen['tier'].upper()} • {chosen['neighbourhood']}",
        "nightlyInr": int(chosen["nightly_inr"]),
        "rating": float(chosen.get("star_rating", 4.0)),
        "totalStayInr": int(chosen["nightly_inr"]) * n,
        "imageUrl": chosen["image_url"],
        "fits_budget": (int(chosen["nightly_inr"]) * n <= max_total_budget_inr) if max_total_budget_inr else True,
    }


def pick_best_food_cafes(
    *,
    city: str,
    travellers: int,
    total_food_budget_inr: int | None,
    duration_days: int,
    pure_veg: bool = False,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Select top rated cafes & restaurants fitting inside the daily food budget."""
    foods = query_food_cafes(city=city)
    if not foods:
        return []
    pax = max(1, travellers)
    days = max(1, duration_days)
    daily_cap = round(int(total_food_budget_inr) / days) if total_food_budget_inr else 999999
    fitting = [f for f in foods if max(200, round((f["avg_cost_for_two_inr"] / 2) * pax)) <= daily_cap] or foods
    if pure_veg:
        veg = [
            f for f in fitting
            if any(k in f"{f['name']} {f['category']} {f.get('signature_dish','')}".lower()
                   for k in ("thali", "veg", "dining hall", "cafe", "tea", "street food", "coffee", "dairy", "sweet", "dosa", "tiffin", "irani"))
            and "meat" not in f"{f['name']} {f.get('signature_dish','')}".lower()
            and "biryani" not in f"{f['name']}".lower()
        ]
        if veg:
            fitting = veg
    ranked = sorted(fitting, key=lambda x: (-float(x.get("rating", 4.0)), int(x.get("avg_cost_for_two_inr", 500))))
    return [
        {
            "id": str(f["id"]),
            "name": f["name"],
            "category": f["category"],
            "rating": float(f.get("rating", 4.5)),
            "daily_est_inr": max(200, round((f["avg_cost_for_two_inr"] / 2) * pax)),
        }
        for f in ranked[:limit]
    ]


def build_auto_filled_day_places(city: str, duration_days: int) -> dict[str, list[str]]:
    """Build balanced day-wise sightseeing + cafe schedule using verified landmark coordinates."""
    landmarks = get_landmark_names_for_city(city)
    if not landmarks:
        foods = query_food_cafes(city=city)
        landmarks = [f["name"] for f in foods[:6]]
    total_d = max(1, duration_days)
    dp: dict[str, list[str]] = {}
    if not landmarks:
        return dp
    per_day = max(1, min(3, max(2, len(landmarks) // total_d)))
    idx = 0
    for d in range(1, total_d + 1):
        picks: list[str] = []
        for _ in range(per_day):
            cand = landmarks[idx % len(landmarks)]
            if cand not in picks:
                picks.append(cand)
            idx += 1
        dp[str(d)] = picks
    return dp


def compute_next_checkpoint(draft: dict[str, Any]) -> str:
    """Return the exact next missing interactive checkpoint inside Plan & Launch."""
    if not draft.get("origin") or not draft.get("destination"):
        return "cities"
    if not draft.get("departure_date") or not draft.get("return_date"):
        return "dates"
    if not draft.get("travellers"):
        return "travellers"
    if not draft.get("travel_budget"):
        return "travel_budget"
    if not draft.get("hotel_budget"):
        return "hotel_budget"
    if not draft.get("food_budget"):
        return "food_budget"
    if draft.get("misc_budget") is None:
        return "misc_budget"
    if not draft.get("day_places"):
        return "places"
    return "review"


def list_mcp_planner_tools() -> list[dict[str, Any]]:
    """MCP tool manifest describing the interactive Plan & Launch orchestration tools."""
    return [
        {"name": "select_discover_cities", "description": "Select Origin & Destination visibly on Discover OS and launch Plan & Launch."},
        {"name": "set_plan_checkpoint", "description": "Update any Plan & Launch checkpoint or sub-checkpoint (dates, travellers, travel/hotel/food/misc budgets, mode, places)."},
        {"name": "pick_best_option", "description": "Autonomously select most cost-efficient transport or best-rated budget hotel/cafes inside user budget."},
        {"name": "auto_fill_city_places", "description": "Trigger AI Auto-Fill Places day-wise across all trip days."},
        {"name": "download_plan_summary", "description": "Trigger instant JSON download of the current Plan & Launch itinerary."},
        {"name": "edit_plan_checkpoint", "description": "Jump directly back to any checkpoint to edit dates, travellers, mode, hotel, food, misc, or places."},
    ]
