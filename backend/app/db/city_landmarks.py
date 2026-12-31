"""Curated 50-destination verified attraction catalog (delegates to centralized registry).

Used ONLY as a fallback when live Google Places / SerpApi discovery returns
zero attractions or fails due to upstream rate-limiting (HTTP 429/502).
All fallback records carry explicit ``source="curated_city_catalog"`` provenance.
"""

from __future__ import annotations

from typing import Any

from app.data.destinations import (
    get_landmarks_for_destination,
    resolve_destination,
)


def get_curated_landmarks_for_city(city_name: str) -> list[dict[str, Any]]:
    """Return validated attraction dicts with real coordinates for all 50 Indian destinations."""
    return get_landmarks_for_destination(city_name)


def get_landmark_names_for_city(city_name: str) -> list[str]:
    spec = resolve_destination(city_name)
    if spec is None:
        return []
    return [lm.name for lm in spec.landmarks]
