"""Attraction enrichment and deduplication service (Milestone 7.4)."""

from datetime import UTC, datetime
import math
from typing import Sequence

from pydantic import ValidationError

from app.schemas.attraction import Attraction, FieldProvenance
from app.tools.attraction_server import get_attraction_provider
from app.tools.providers import (
    AttractionProvider,
    ProviderError,
    canonical_category_for_types,
    merge_attraction_record,
)


class AttractionEnrichmentError(ValueError):
    """Structured error raised when an attraction cannot be enriched or validated."""

    def __init__(
        self,
        code: str,
        message: str,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {"code": code, "message": message}


def _norm_name(value: str) -> str:
    return " ".join(value.strip().casefold().split())


def _validate_coordinates(attr: Attraction) -> None:
    if (
        not math.isfinite(attr.latitude)
        or not math.isfinite(attr.longitude)
        or not (-90.0 <= attr.latitude <= 90.0)
        or not (-180.0 <= attr.longitude <= 180.0)
    ):
        raise AttractionEnrichmentError(
            "invalid_coordinates",
            f"Attraction {attr.place_id} has invalid coordinates ({attr.latitude}, {attr.longitude})",
            details={"place_id": attr.place_id},
        )


def _find_duplicate(
    *,
    place_id: str | None,
    query: str | None,
    existing: Sequence[Attraction],
) -> Attraction | None:
    if place_id:
        for item in existing:
            if item.place_id == place_id:
                return item
    if query:
        target = _norm_name(query)
        for item in existing:
            if _norm_name(item.name) == target:
                return item
    return None


def _apply_duration_and_provenance(
    attr: Attraction,
    *,
    user_visit_minutes: int | None = None,
) -> Attraction:
    now = attr.source_retrieved_at or datetime.now(UTC)
    prov = dict(attr.field_provenance or {})
    prov.setdefault(
        "place_identity",
        FieldProvenance(
            status="mock_fixture" if attr.source == "mock_fixture" else "verified_provider",
            source=attr.source,
            retrieved_at=now,
        ),
    )
    prov.setdefault(
        "coordinates",
        FieldProvenance(
            status="mock_fixture" if attr.source == "mock_fixture" else "verified_provider",
            source=attr.source,
            retrieved_at=now,
        ),
    )
    if "opening_hours" not in prov:
        oh_status = (
            "verified_provider"
            if attr.opening_hours_status == "verified"
            else ("mock_fixture" if attr.source == "mock_fixture" else "unknown")
        )
        prov["opening_hours"] = FieldProvenance(status=oh_status, source=attr.source, retrieved_at=now)

    visit_minutes = attr.visit_duration_minutes
    if user_visit_minutes is not None:
        visit_minutes = user_visit_minutes
        prov["visit_duration"] = FieldProvenance(
            status="user_provided",
            source="user",
            retrieved_at=datetime.now(UTC),
        )
    elif "visit_duration" not in prov:
        prov["visit_duration"] = FieldProvenance(
            status="unknown" if visit_minutes is None else "estimated",
            source=attr.source,
            retrieved_at=now,
        )

    canonical = attr.canonical_category or canonical_category_for_types(
        attr.primary_category, attr.secondary_categories, attr.category
    )
    has_hours = attr.opening_hours is not None
    completeness = "complete" if (has_hours and visit_minutes is not None and attr.rating is not None) else "partial"
    if attr.data_completeness == "complete":
        completeness = "complete"

    return attr.model_copy(
        update={
            "visit_duration_minutes": visit_minutes,
            "canonical_category": canonical,
            "field_provenance": prov,
            "data_completeness": completeness,
            "source_retrieved_at": now,
        }
    )


async def enrich_attraction(
    *,
    place_id: str | None = None,
    query: str | None = None,
    destination: str | None = None,
    existing_attractions: Sequence[Attraction] = (),
    attraction_provider: AttractionProvider | None = None,
    user_visit_minutes: int | None = None,
) -> tuple[Attraction, bool]:
    """Resolve, validate, deduplicate, and merge an attraction for itinerary planning.

    Returns ``(attraction, is_new_or_updated)``. Never fabricates coordinates,
    opening hours, ratings, or visit durations.
    """
    if not place_id and not query:
        raise AttractionEnrichmentError(
            "invalid_enrichment_request",
            "Either place_id or query must be provided to enrich an attraction.",
        )

    existing_match = _find_duplicate(
        place_id=place_id, query=query, existing=existing_attractions
    )
    if existing_match is not None:
        _validate_coordinates(existing_match)
        updated = _apply_duration_and_provenance(
            existing_match, user_visit_minutes=user_visit_minutes
        )
        return updated, False

    provider = attraction_provider or get_attraction_provider()
    resolved: Attraction | None = None
    try:
        if place_id:
            resolved = await provider.details(place_id)
        elif query:
            search_target = f"{query} {destination}".strip() if destination else query
            search_res = await provider.search(search_target, [], None, None, None)
            candidates = list(search_res.attractions)
            if not candidates and destination:
                fallback_res = await provider.search(destination, [], None, None, None)
                candidates = list(fallback_res.attractions)
            target_norm = _norm_name(query)
            for cand in candidates:
                if _norm_name(cand.name) == target_norm or target_norm in _norm_name(cand.name):
                    resolved = cand
                    break
            if resolved is None and candidates:
                resolved = candidates[0]
    except ProviderError as exc:
        code = str(exc) or "provider_unavailable"
        raise AttractionEnrichmentError(
            code,
            f"Attraction provider failed while resolving '{place_id or query}': {code}",
            details={"provider_error": code, "place_id": place_id, "query": query},
        ) from exc
    except ValidationError as exc:
        raise AttractionEnrichmentError(
            "invalid_provider_response",
            f"Attraction provider returned malformed data for '{place_id or query}'.",
            details={"place_id": place_id, "query": query},
        ) from exc

    if resolved is None:
        raise AttractionEnrichmentError(
            "place_not_found",
            f"Could not resolve attraction '{place_id or query}'.",
            details={"place_id": place_id, "query": query},
        )

    _validate_coordinates(resolved)
    normalized = _apply_duration_and_provenance(
        resolved, user_visit_minutes=user_visit_minutes
    )

    # Check again for deduplication by canonical place_id or normalized name
    dup = _find_duplicate(
        place_id=normalized.place_id,
        query=normalized.name,
        existing=existing_attractions,
    )
    if dup is not None:
        merged = merge_attraction_record(dup, normalized)
        return merged, merged != dup

    return normalized, True
