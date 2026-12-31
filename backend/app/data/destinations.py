"""Centralized 50-Destination Canonical Indian Travel Registry.

Single source of truth consumed by:
- Within-City, Multi-Destination, and City-to-City planning engines
- Live trip replanning and destination reordering
- Catalog DB seeding & lookup
- Landmark fallback provenance (`source="curated_city_catalog"`)
- MCP discovery & planner servers
- Chitragupt voice/text tool resolver
- Frontend Discover OS & Plan Wizard (`GET /api/v1/destinations`)

Never fabricates live provider fares, availability, or opening hours.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

DestinationType = Literal["city", "town", "hill_station", "region", "coastal_region"]


class LandmarkSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    category: str
    latitude: float = Field(ge=6.0, le=38.0)
    longitude: float = Field(ge=68.0, le=98.0)
    rating: float = Field(ge=1.0, le=5.0)
    visit_duration_minutes: int = Field(ge=15, le=480)


class DestinationSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    state: str
    region: str
    airport_code: str
    destination_type: DestinationType = "city"
    latitude: float = Field(ge=6.0, le=38.0)
    longitude: float = Field(ge=68.0, le=98.0)
    planning_radius_km: float = Field(default=35.0, ge=5.0, le=120.0)
    default_hub_name: str | None = None
    aliases: tuple[str, ...] = ()
    categories: tuple[str, ...] = ("Heritage", "Culture", "Food")
    languages: tuple[str, ...] = ("Hindi", "English")
    description: str
    visual_theme: str
    accent_color: str
    landmark_style: str = "fort"
    is_original_twenty: bool = False
    hero_image_url: str | None = None
    landmarks: tuple[LandmarkSpec, ...] = ()
    provider_coverage_notes: str = "Live search available when API keys are enabled; verified landmark guide available."


from app.data.destinations_data import build_fifty_destinations

FIFTY_DESTINATIONS: tuple[DestinationSpec, ...] = build_fifty_destinations(DestinationSpec, LandmarkSpec)

DESTINATIONS_BY_ID: dict[str, DestinationSpec] = {d.id: d for d in FIFTY_DESTINATIONS}

_ALIAS_INDEX: dict[str, str] = {}
for _d in FIFTY_DESTINATIONS:
    _ALIAS_INDEX[_d.id.casefold()] = _d.id
    _ALIAS_INDEX[_d.name.casefold()] = _d.id
    for _a in _d.aliases:
        _ALIAS_INDEX[_a.casefold()] = _d.id


_AIRPORT_HUB_IDS: frozenset[str] = frozenset({
    "pune", "hyderabad", "chennai", "goa", "kolkata", "bengaluru", "mumbai",
    "delhi", "jaipur", "kochi", "udaipur", "varanasi", "agra", "amritsar",
    "ahmedabad", "jodhpur", "srinagar", "shimla", "lucknow", "indore", "bhopal",
    "nagpur", "surat", "vadodara", "thiruvananthapuram", "kozhikode", "madurai",
    "coimbatore", "visakhapatnam", "bhubaneswar", "leh", "jaisalmer", "dharamshala",
})


def _resolve_by_airport_code(q: str) -> DestinationSpec | None:
    for d in FIFTY_DESTINATIONS:
        if d.airport_code.casefold() == q and d.id in _AIRPORT_HUB_IDS:
            return d
    return None


def _matches_destination_substring(d: DestinationSpec, q: str) -> bool:
    name_cf = d.name.casefold()
    if q in name_cf or name_cf in q:
        return True
    return any(len(a) >= 4 and (q in a.casefold() or a.casefold() in q) for a in d.aliases)


def resolve_destination(raw: str | None) -> DestinationSpec | None:
    """Resolve any canonical ID, display name, airport code, or alias to its DestinationSpec."""
    if not raw:
        return None
    q = " ".join(str(raw).strip().casefold().split())
    if not q:
        return None
    if q in _ALIAS_INDEX:
        return DESTINATIONS_BY_ID[_ALIAS_INDEX[q]]
    by_code = _resolve_by_airport_code(q)
    if by_code is not None:
        return by_code
    return next((d for d in FIFTY_DESTINATIONS if _matches_destination_substring(d, q)), None)


def resolve_destination_name(raw: str | None) -> str | None:
    spec = resolve_destination(raw)
    if spec is not None:
        return spec.name
    return raw.strip().title() if raw and raw.strip() else None


def get_landmarks_for_destination(raw: str) -> list[dict[str, Any]]:
    spec = resolve_destination(raw)
    if spec is None:
        return []
    return [
        {
            "place_id": f"curated-{spec.id}-{idx}",
            "name": lm.name,
            "category": lm.category,
            "latitude": lm.latitude,
            "longitude": lm.longitude,
            "rating": lm.rating,
            "opening_hours_status": "not_verified",
            "source": "curated_city_catalog",
            "visit_duration_minutes": lm.visit_duration_minutes,
            "city": spec.name,
            "destination_id": spec.id,
        }
        for idx, lm in enumerate(spec.landmarks, start=1)
    ]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in km between two WGS84 coordinates."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))


def estimate_leg_transport(origin: DestinationSpec, dest: DestinationSpec) -> dict[str, Any]:
    """Deterministic distance & travel-mode advisory for planning when live fare feeds aren't queried."""
    km = round(haversine_km(origin.latitude, origin.longitude, dest.latitude, dest.longitude) * 1.18, 1)
    if km < 260:
        suggested = "DRIVE"
        duration_min = max(45, int(round(km / 52.0 * 60)))
    elif km < 700:
        suggested = "RAIL"
        duration_min = max(180, int(round(km / 65.0 * 60)))
    else:
        suggested = "FLIGHT"
        duration_min = max(95, int(round(km / 650.0 * 60)) + 90)
    return {
        "origin_id": origin.id,
        "origin_name": origin.name,
        "destination_id": dest.id,
        "destination_name": dest.name,
        "distance_km": km,
        "suggested_mode": suggested,
        "estimated_duration_minutes": duration_min,
        "is_live_quote": False,
        "source": "haversine_estimate",
    }


def _validate_destination_aliases(
    dest: DestinationSpec,
    aliases_seen: dict[str, str],
    errors: list[str],
) -> None:
    for key in (dest.id.casefold(), dest.name.casefold(), *(a.casefold() for a in dest.aliases)):
        prev = aliases_seen.get(key)
        if prev is not None and prev != dest.id:
            errors.append(f"Duplicate alias '{key}' shared by {prev} and {dest.id}")
        aliases_seen[key] = dest.id


def validate_destination_registry() -> dict[str, Any]:
    """Validate all 50 destinations for completeness, coordinate bounds & duplicate aliases."""
    ids_seen: set[str] = set()
    aliases_seen: dict[str, str] = {}
    errors: list[str] = []
    for d in FIFTY_DESTINATIONS:
        if d.id in ids_seen:
            errors.append(f"Duplicate id: {d.id}")
        ids_seen.add(d.id)
        if not (6.0 <= d.latitude <= 38.0 and 68.0 <= d.longitude <= 98.0):
            errors.append(f"Out-of-India coords for {d.id}: ({d.latitude}, {d.longitude})")
        if not d.landmarks:
            errors.append(f"Missing landmarks for {d.id}")
        _validate_destination_aliases(d, aliases_seen, errors)
    return {
        "valid": len(errors) == 0,
        "count": len(FIFTY_DESTINATIONS),
        "original_twenty_count": sum(1 for d in FIFTY_DESTINATIONS if d.is_original_twenty),
        "new_destinations_count": sum(1 for d in FIFTY_DESTINATIONS if not d.is_original_twenty),
        "errors": errors,
    }


def serialize_destination(d: DestinationSpec) -> dict[str, Any]:
    return {
        "id": d.id,
        "name": d.name,
        "state": d.state,
        "region": d.region,
        "airport_code": d.airport_code,
        "destination_type": d.destination_type,
        "latitude": d.latitude,
        "longitude": d.longitude,
        "planning_radius_km": d.planning_radius_km,
        "default_hub_name": d.default_hub_name or d.name,
        "aliases": list(d.aliases),
        "categories": list(d.categories),
        "languages": list(d.languages),
        "description": d.description,
        "visual_theme": d.visual_theme,
        "accent_color": d.accent_color,
        "landmark_style": d.landmark_style,
        "is_original_twenty": d.is_original_twenty,
        "hero_image_url": d.hero_image_url,
        "landmarks": [lm.model_dump() for lm in d.landmarks],
        "landmark_names": [lm.name for lm in d.landmarks],
        "provider_coverage_notes": d.provider_coverage_notes,
    }
