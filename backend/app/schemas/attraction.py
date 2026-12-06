from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

ProvenanceStatus = Literal[
    "verified_provider",
    "user_provided",
    "estimated",
    "unknown",
    "mock_fixture",
]

BusinessStatus = Literal[
    "operational",
    "closed_temporarily",
    "closed_permanently",
    "unknown",
]

PROVENANCE_FIELDS: tuple[str, ...] = (
    "place_identity",
    "coordinates",
    "opening_hours",
    "visit_duration",
    "admission_price",
    "accessibility",
    "categories",
    "rating",
    "business_status",
)


class FieldProvenance(BaseModel):
    status: ProvenanceStatus
    source: str | None = None
    retrieved_at: datetime | None = None
    verified_at: datetime | None = None
    note: str | None = None


class Hours(BaseModel):
    regular: list[str] | None = None
    current: list[str] | None = None
    regular_periods: list[dict] | None = None
    current_periods: list[dict] | None = None
    open_now: bool | None = None
    special_days: list[dict] | None = None
    truncated: bool | None = None


class Attribution(BaseModel):
    displayName: str | None = None
    uri: str | None = None


class Photo(BaseModel):
    name: str
    authorAttributions: list[Attribution] = Field(default_factory=list)


class Attraction(BaseModel):
    place_id: str
    name: str
    latitude: float = Field(strict=True, ge=-90, le=90)
    longitude: float = Field(strict=True, ge=-180, le=180)
    category: str
    opening_hours_status: Literal["verified", "not_verified", "unavailable"]
    source: str
    formatted_address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    primary_category: str | None = None
    canonical_category: str | None = None
    secondary_categories: list[str] = Field(default_factory=list)
    business_status: BusinessStatus = "unknown"
    utc_offset_minutes: int | None = None
    rating: float | None = Field(default=None, ge=1, le=5)
    review_count: int | None = Field(default=None, ge=0)
    opening_hours: Hours | None = None
    price_level: str | None = None
    visit_duration_minutes: int | None = Field(default=None, gt=0, le=1440)
    admission_price_paise: int | None = Field(default=None, ge=0)
    accessibility: dict[str, bool | None] | None = None
    photos: list[Photo] = Field(default_factory=list)
    source_retrieved_at: datetime | None = None
    last_verified_at: datetime | None = None
    verification_status: Literal["unverified", "provider_reported"] = "unverified"
    data_completeness: Literal["partial", "complete"] = "partial"
    field_provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
    cache_ttl_seconds: int | None = Field(default=None, ge=0)
    cache_expires_at: datetime | None = None
    provider_errors: list[dict] = Field(default_factory=list)


class AttractionSearchResult(BaseModel):
    destination: str
    attractions: list[Attraction]
    is_mock: bool = True
    next_page_token: str | None = None
    omitted_records: int = 0
    provider_errors: list[dict] = Field(default_factory=list)


class OpeningHoursResult(BaseModel):
    place_id: str
    source: str
    is_mock: bool
    opening_hours_status: Literal["verified", "not_verified", "unavailable"]
    opening_hours: Hours | None
    source_retrieved_at: datetime | None


def is_attraction_stale(attraction: Attraction, now: datetime | None = None) -> bool:
    """Return True if an attraction's cache TTL or expiry timestamp has elapsed."""
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)

    if attraction.cache_expires_at is not None:
        expires = attraction.cache_expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        return expires <= current

    ttl = attraction.cache_ttl_seconds
    if ttl is not None and ttl > 0 and attraction.source_retrieved_at is not None:
        retrieved = attraction.source_retrieved_at
        if retrieved.tzinfo is None:
            retrieved = retrieved.replace(tzinfo=UTC)
        return (current - retrieved).total_seconds() >= ttl

    return False

