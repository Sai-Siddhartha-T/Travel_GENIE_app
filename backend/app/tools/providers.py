"""Provider contract, category mapping, provenance merging, and deterministic local implementation."""
from datetime import UTC, datetime
from math import asin, cos, radians, sin, sqrt
import re
from typing import Protocol

from pydantic import BaseModel, model_validator
from app.schemas.route import Point
from app.schemas.attraction import (
    PROVENANCE_FIELDS,
    Attraction,
    AttractionSearchResult,
    FieldProvenance,
    ProvenanceStatus,
    is_attraction_stale,
)
from app.tools.attraction_data import MOCK_ATTRACTIONS

GOOGLE_TYPE_PATTERN = re.compile(r"^[a-z0-9_]+$")

# Canonical category -> ordered tuple of Google Places API (New) types.
CATEGORY_TO_GOOGLE_TYPES: dict[str, tuple[str, ...]] = {
    "historical landmarks": ("historical_landmark", "monument", "historical_place"),
    "museums": ("museum", "art_gallery"),
    "religious sites": (
        "hindu_temple",
        "mosque",
        "church",
        "gurudwara",
        "place_of_worship",
        "buddhist_temple",
        "jain_temple",
        "synagogue",
    ),
    "parks and gardens": ("park", "garden", "botanical_garden", "national_park"),
    "nature and viewpoints": ("scenic_spot", "natural_feature", "hiking_area", "wildlife_park", "national_park"),
    "entertainment": (
        "amusement_park",
        "zoo",
        "aquarium",
        "water_park",
        "performing_arts_theater",
        "movie_theater",
    ),
    "shopping areas": ("shopping_mall", "market", "market_place", "department_store"),
    "cultural attractions": ("cultural_landmark", "cultural_center", "art_gallery", "performing_arts_theater"),
}

CATEGORY_PRIMARY_GOOGLE_TYPE: dict[str, str] = {
    "historical landmarks": "historical_landmark",
    "museums": "museum",
    "religious sites": "place_of_worship",
    "parks and gardens": "park",
    "nature and viewpoints": "scenic_spot",
    "entertainment": "tourist_attraction",
    "shopping areas": "shopping_mall",
    "cultural attractions": "cultural_landmark",
}

CATEGORY_ALIASES: dict[str, str] = {
    "historical landmarks": "historical landmarks",
    "historical": "historical landmarks",
    "landmarks": "historical landmarks",
    "museums": "museums",
    "museum": "museums",
    "religious sites": "religious sites",
    "religious": "religious sites",
    "temples": "religious sites",
    "parks and gardens": "parks and gardens",
    "parks": "parks and gardens",
    "gardens": "parks and gardens",
    "nature and viewpoints": "nature and viewpoints",
    "nature": "nature and viewpoints",
    "viewpoints": "nature and viewpoints",
    "entertainment": "entertainment",
    "shopping areas": "shopping areas",
    "shopping": "shopping areas",
    "markets": "shopping areas",
    "cultural attractions": "cultural attractions",
    "cultural": "cultural attractions",
    "culture": "cultural attractions",
}

PROVENANCE_RANK: dict[ProvenanceStatus, int] = {
    "verified_provider": 4,
    "user_provided": 3,
    "estimated": 2,
    "mock_fixture": 1,
    "unknown": 0,
}


def _normalize_token(value: str) -> str:
    return " ".join(value.strip().casefold().replace("-", " ").split())


def resolve_canonical_category(category: str | None) -> str | None:
    """Resolve a user category, alias, or Google primaryType into one of the 8 canonical categories."""
    if not category:
        return None
    norm = _normalize_token(category)
    if norm in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[norm]
    snake = norm.replace(" ", "_")
    for canonical, primary in CATEGORY_PRIMARY_GOOGLE_TYPE.items():
        if snake == primary:
            return canonical
    for canonical, google_types in CATEGORY_TO_GOOGLE_TYPES.items():
        if snake in google_types:
            return canonical
    return None


def canonical_category_for_types(
    primary_type: str | None, types: list[str] | None = None, raw_category: str | None = None
) -> str | None:
    """Determine the canonical category for a normalized place from its types or raw category."""
    if primary_type:
        resolved = resolve_canonical_category(primary_type)
        if resolved:
            return resolved
    for item in types or ():
        resolved = resolve_canonical_category(item)
        if resolved:
            return resolved
    return resolve_canonical_category(raw_category)


def category_matches(attraction: Attraction, wanted: str) -> bool:
    """Return True if an attraction matches a requested category/interest token."""
    norm_wanted = _normalize_token(wanted)
    if not norm_wanted:
        return False
    canonical_wanted = resolve_canonical_category(wanted)
    candidates = [
        attraction.category,
        attraction.primary_category or "",
        attraction.canonical_category or "",
        *attraction.secondary_categories,
    ]
    for candidate in candidates:
        if not candidate:
            continue
        if _normalize_token(candidate) == norm_wanted:
            return True
        if canonical_wanted and resolve_canonical_category(candidate) == canonical_wanted:
            return True
    return False


def _utc_ts(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _infer_field_provenance(attraction: Attraction, field_key: str) -> FieldProvenance:
    existing = attraction.field_provenance.get(field_key)
    if existing is not None:
        return existing.model_copy(
            update={
                "source": existing.source or attraction.source,
                "retrieved_at": existing.retrieved_at or attraction.source_retrieved_at,
            }
        )

    is_mock = attraction.source == "mock_fixture"
    is_provider = attraction.source == "google_places" or attraction.verification_status == "provider_reported"

    if is_mock:
        if field_key in ("place_identity", "coordinates", "categories"):
            return FieldProvenance(status="mock_fixture", source=attraction.source, retrieved_at=attraction.source_retrieved_at)
        if field_key == "opening_hours":
            return FieldProvenance(
                status="mock_fixture" if (attraction.opening_hours is not None or attraction.opening_hours_status == "not_verified") else "unknown",
                source=attraction.source,
                retrieved_at=attraction.source_retrieved_at,
                note="Mock fixture opening hours are unverified",
            )
        has_val = {
            "visit_duration": attraction.visit_duration_minutes is not None,
            "admission_price": attraction.admission_price_paise is not None,
            "accessibility": attraction.accessibility is not None,
            "rating": attraction.rating is not None or attraction.review_count is not None,
            "business_status": attraction.business_status != "unknown",
        }[field_key]
        return FieldProvenance(
            status="mock_fixture" if has_val else "unknown",
            source=attraction.source,
            retrieved_at=attraction.source_retrieved_at,
        )

    if is_provider:
        has_val = {
            "place_identity": True,
            "coordinates": True,
            "opening_hours": attraction.opening_hours is not None or attraction.opening_hours_status == "verified",
            "visit_duration": attraction.visit_duration_minutes is not None,
            "admission_price": attraction.admission_price_paise is not None,
            "accessibility": attraction.accessibility is not None,
            "categories": bool(attraction.primary_category or attraction.secondary_categories or attraction.canonical_category),
            "rating": attraction.rating is not None or attraction.review_count is not None,
            "business_status": attraction.business_status != "unknown",
        }[field_key]
        return FieldProvenance(
            status="verified_provider" if has_val else "unknown",
            source=attraction.source,
            retrieved_at=attraction.source_retrieved_at,
            verified_at=attraction.last_verified_at,
        )

    return FieldProvenance(status="unknown", source=attraction.source, retrieved_at=attraction.source_retrieved_at)


def _should_take_incoming(cur: FieldProvenance, inc: FieldProvenance) -> bool:
    cur_rank = PROVENANCE_RANK[cur.status]
    inc_rank = PROVENANCE_RANK[inc.status]
    if inc_rank > cur_rank:
        return True
    if inc_rank < cur_rank:
        return False
    if inc.status == "unknown":
        return False
    cur_ts = _utc_ts(cur.retrieved_at)
    inc_ts = _utc_ts(inc.retrieved_at)
    if cur_ts is not None and inc_ts is None:
        return False
    if cur_ts is None and inc_ts is not None:
        return True
    if cur_ts is not None and inc_ts is not None:
        return inc_ts > cur_ts
    return False


def merge_attraction_record(existing: Attraction, incoming: Attraction) -> Attraction:
    """Merge an incoming attraction update into an existing record with field-level overwrite protection."""
    merged_data = existing.model_dump()
    merged_prov: dict[str, FieldProvenance] = {}
    chosen_from_incoming: dict[str, bool] = {}

    for key in PROVENANCE_FIELDS:
        cur_p = _infer_field_provenance(existing, key)
        inc_p = _infer_field_provenance(incoming, key)
        take_inc = _should_take_incoming(cur_p, inc_p)
        chosen_from_incoming[key] = take_inc
        merged_prov[key] = inc_p if take_inc else cur_p

    if chosen_from_incoming["place_identity"]:
        for attr in ("place_id", "name", "formatted_address", "city", "state", "country"):
            merged_data[attr] = getattr(incoming, attr)
    if chosen_from_incoming["coordinates"]:
        merged_data["latitude"] = incoming.latitude
        merged_data["longitude"] = incoming.longitude
    if chosen_from_incoming["opening_hours"]:
        merged_data["opening_hours"] = incoming.opening_hours.model_dump() if incoming.opening_hours else None
        merged_data["opening_hours_status"] = incoming.opening_hours_status
        merged_data["utc_offset_minutes"] = incoming.utc_offset_minutes
    if chosen_from_incoming["visit_duration"]:
        merged_data["visit_duration_minutes"] = incoming.visit_duration_minutes
    if chosen_from_incoming["admission_price"]:
        merged_data["admission_price_paise"] = incoming.admission_price_paise
        if incoming.price_level is not None:
            merged_data["price_level"] = incoming.price_level
    elif merged_data.get("price_level") is None and incoming.price_level is not None:
        # Preserve provider price_level tier if existing had none, without fabricating admission_price_paise.
        if PROVENANCE_RANK[_infer_field_provenance(incoming, "place_identity").status] >= PROVENANCE_RANK[_infer_field_provenance(existing, "place_identity").status]:
            merged_data["price_level"] = incoming.price_level
    if chosen_from_incoming["accessibility"]:
        merged_data["accessibility"] = incoming.accessibility
    if chosen_from_incoming["categories"]:
        merged_data["category"] = incoming.category
        merged_data["primary_category"] = incoming.primary_category
        merged_data["canonical_category"] = incoming.canonical_category
        merged_data["secondary_categories"] = list(incoming.secondary_categories)
    if chosen_from_incoming["rating"]:
        merged_data["rating"] = incoming.rating
        merged_data["review_count"] = incoming.review_count
    if chosen_from_incoming["business_status"]:
        merged_data["business_status"] = incoming.business_status

    # Top-level source / timestamp / photos / freshness metadata follow the highest-authority identity/provider record.
    take_top = chosen_from_incoming["place_identity"]
    if take_top:
        merged_data["source"] = incoming.source
        merged_data["source_retrieved_at"] = incoming.source_retrieved_at
        merged_data["verification_status"] = incoming.verification_status
        merged_data["cache_ttl_seconds"] = incoming.cache_ttl_seconds
        merged_data["cache_expires_at"] = incoming.cache_expires_at
        if incoming.photos:
            merged_data["photos"] = [p.model_dump() for p in incoming.photos]
    elif not merged_data.get("photos") and incoming.photos:
        merged_data["photos"] = [p.model_dump() for p in incoming.photos]

    # Preserve latest non-None verification timestamp if verified_provider won anywhere.
    cur_ver = _utc_ts(existing.last_verified_at)
    inc_ver = _utc_ts(incoming.last_verified_at)
    if cur_ver and inc_ver:
        merged_data["last_verified_at"] = incoming.last_verified_at if inc_ver >= cur_ver else existing.last_verified_at
    else:
        merged_data["last_verified_at"] = incoming.last_verified_at or existing.last_verified_at

    # Deduplicate provider_errors while preserving order.
    seen_errors: list[dict] = []
    for err in [*existing.provider_errors, *incoming.provider_errors]:
        if err not in seen_errors:
            seen_errors.append(err)
    merged_data["provider_errors"] = seen_errors
    merged_data["field_provenance"] = {k: v.model_dump() for k, v in merged_prov.items()}

    result = Attraction.model_validate(merged_data)
    is_complete = (
        all(
            v is not None
            for v in (
                result.formatted_address,
                result.city,
                result.country,
                result.state,
                result.primary_category,
                result.rating,
                result.review_count,
                result.price_level,
                result.opening_hours,
            )
        )
        and bool(result.photos)
    )
    return result.model_copy(update={"data_completeness": "complete" if is_complete else "partial"})


class ProviderError(RuntimeError):
    """Safe machine-readable error code suitable for an MCP tool error."""


class Bounds(BaseModel):
    low: Point
    high: Point

    @model_validator(mode="after")
    def ordered(self):
        if self.low.latitude > self.high.latitude:
            raise ValueError("South latitude must precede north latitude")
        return self

    def contains(self, place: Attraction) -> bool:
        west, east = self.low.longitude, self.high.longitude
        inside = west <= place.longitude <= east if west <= east else place.longitude >= west or place.longitude <= east
        return inside and self.low.latitude <= place.latitude <= self.high.latitude


class AttractionProvider(Protocol):
    async def search(self, destination: str, interests: list[str], category: str | None,
                     bounds: Bounds | None, page_token: str | None) -> AttractionSearchResult: ...
    async def details(self, place_id: str) -> Attraction: ...
    async def nearby(self, center: Point, radius: float, category: str | None) -> AttractionSearchResult: ...


class MockProvider:
    def records(self, city: str) -> list[Attraction]:
        out: list[Attraction] = []
        for raw in MOCK_ATTRACTIONS.get(city.strip().casefold(), []):
            item = Attraction.model_validate(raw)
            canonical = item.canonical_category or resolve_canonical_category(item.category)
            prov = {
                "place_identity": FieldProvenance(status="mock_fixture", source=item.source),
                "coordinates": FieldProvenance(status="mock_fixture", source=item.source),
                "categories": FieldProvenance(status="mock_fixture", source=item.source),
                "opening_hours": FieldProvenance(
                    status="mock_fixture" if (item.opening_hours is not None or item.opening_hours_status == "not_verified") else "unknown",
                    source=item.source,
                    note="Mock fixture opening hours are unverified",
                ),
                "visit_duration": FieldProvenance(status="unknown", source=item.source),
                "admission_price": FieldProvenance(status="unknown", source=item.source),
                "accessibility": FieldProvenance(status="unknown", source=item.source),
                "rating": FieldProvenance(status="unknown", source=item.source),
                "business_status": FieldProvenance(status="unknown", source=item.source),
            }
            out.append(item.model_copy(update={"canonical_category": canonical, "field_provenance": prov}))
        return out

    async def search(self, destination, interests, category, bounds, page_token):
        if page_token:
            raise ProviderError("invalid_page_token")
        records = self.records(destination)
        wanted = [i.strip() for i in interests if i.strip()]
        matches = [p for p in records if any(category_matches(p, token) for token in wanted)]
        selected = [
            p
            for p in (matches or records)
            if (not category or category_matches(p, category)) and (not bounds or bounds.contains(p))
        ]
        return AttractionSearchResult(destination=destination, attractions=selected)

    async def details(self, place_id):
        for city in MOCK_ATTRACTIONS:
            for record in self.records(city):
                if record.place_id == place_id:
                    return record
        raise ProviderError("place_not_found")

    async def nearby(self, center, radius, category):
        matches = []
        for city in MOCK_ATTRACTIONS:
            for p in self.records(city):
                a = sin(radians(p.latitude - center.latitude) / 2) ** 2 + cos(radians(center.latitude)) * cos(
                    radians(p.latitude)
                ) * sin(radians(p.longitude - center.longitude) / 2) ** 2
                distance = 12742000 * asin(sqrt(min(a, 1)))
                if distance <= radius and (not category or category_matches(p, category)):
                    matches.append((distance, p))
        return AttractionSearchResult(
            destination="nearby",
            attractions=[p for _, p in sorted(matches, key=lambda m: m[0])],
        )


__all__ = [
    "AttractionProvider",
    "Bounds",
    "CATEGORY_ALIASES",
    "CATEGORY_PRIMARY_GOOGLE_TYPE",
    "CATEGORY_TO_GOOGLE_TYPES",
    "GOOGLE_TYPE_PATTERN",
    "MockProvider",
    "PROVENANCE_RANK",
    "ProviderError",
    "canonical_category_for_types",
    "category_matches",
    "is_attraction_stale",
    "merge_attraction_record",
    "resolve_canonical_category",
]

