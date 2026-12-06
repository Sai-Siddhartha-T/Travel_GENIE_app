"""Google Places API (New). Cache only place IDs; always fetch fresh place content."""
import asyncio
from collections import OrderedDict
from datetime import UTC, datetime, timedelta
import json
import re
from time import monotonic

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationError

from app.schemas.attraction import (
    Attraction,
    AttractionSearchResult,
    BusinessStatus,
    FieldProvenance,
    Hours,
    Photo,
    is_attraction_stale,
)
from .providers import (
    CATEGORY_PRIMARY_GOOGLE_TYPE,
    CATEGORY_TO_GOOGLE_TYPES,
    GOOGLE_TYPE_PATTERN,
    Bounds,
    Point,
    ProviderError,
    canonical_category_for_types,
    resolve_canonical_category,
)

FIELDS = (
    "id",
    "displayName",
    "location",
    "formattedAddress",
    "addressComponents",
    "primaryType",
    "types",
    "businessStatus",
    "utcOffsetMinutes",
    "rating",
    "userRatingCount",
    "regularOpeningHours",
    "currentOpeningHours",
    "priceLevel",
    "accessibilityOptions",
    "photos",
)
DETAIL_MASK = ",".join(FIELDS)
SEARCH_MASK = ",".join("places." + field for field in FIELDS)
BASE = "https://places.googleapis.com/v1/places"
PLACE_ID = re.compile(r"[A-Za-z0-9_-]{1,255}")

ALL_GOOGLE_TYPES: frozenset[str] = frozenset(
    t for types in CATEGORY_TO_GOOGLE_TYPES.values() for t in types
) | frozenset(CATEGORY_PRIMARY_GOOGLE_TYPE.values())

BUSINESS_STATUS_MAP: dict[str, BusinessStatus] = {
    "OPERATIONAL": "operational",
    "CLOSED_TEMPORARILY": "closed_temporarily",
    "CLOSED_PERMANENTLY": "closed_permanently",
}


class Localized(BaseModel):
    text: str = Field(min_length=1)


class Component(BaseModel):
    longText: str
    types: list[str]


class Opening(BaseModel):
    weekdayDescriptions: list[str] | None = None
    openNow: bool | None = None
    periods: list[dict] | None = None
    specialDays: list[dict] | None = None
    truncated: bool | None = None


class Place(BaseModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,255}$")
    displayName: Localized
    location: Point
    formattedAddress: str | None = None
    addressComponents: list[Component] = Field(default_factory=list)
    primaryType: str | None = None
    types: list[str] = Field(default_factory=list)
    businessStatus: str | None = None
    utcOffsetMinutes: int | None = None
    rating: float | None = Field(default=None, ge=1, le=5)
    userRatingCount: int | None = Field(default=None, ge=0)
    regularOpeningHours: Opening | None = None
    currentOpeningHours: Opening | None = None
    priceLevel: str | None = None
    accessibilityOptions: dict[str, bool | None] | None = None
    photos: list[Photo] = Field(default_factory=list)

    def normalize(self, ttl: int = 0) -> Attraction:
        address = {kind: c.longText for c in self.addressComponents for kind in c.types}
        regular, current = self.regularOpeningHours or Opening(), self.currentOpeningHours or Opening()
        special_days: list[dict] | None = None
        if regular.specialDays is not None or current.specialDays is not None:
            combined: list[dict] = []
            for entry in [*(regular.specialDays or []), *(current.specialDays or [])]:
                if entry not in combined:
                    combined.append(entry)
            special_days = combined
        truncated = current.truncated if current.truncated is not None else regular.truncated
        hours = Hours(
            regular=regular.weekdayDescriptions,
            current=current.weekdayDescriptions,
            regular_periods=regular.periods,
            current_periods=current.periods,
            open_now=current.openNow,
            special_days=special_days,
            truncated=truncated,
        )
        available = any(value is not None for value in hours.model_dump().values())
        now = datetime.now(UTC)
        business_status: BusinessStatus = BUSINESS_STATUS_MAP.get(self.businessStatus or "", "unknown")
        accessibility = dict(self.accessibilityOptions) if isinstance(self.accessibilityOptions, dict) else None
        canonical_category = canonical_category_for_types(self.primaryType, self.types)
        cache_ttl = ttl if ttl > 0 else None
        cache_expires = (now + timedelta(seconds=ttl)) if ttl > 0 else None

        price_note = (
            "Exact admission price not provided by Google Places"
            if self.priceLevel is None
            else f"Only priceLevel ({self.priceLevel}) reported; exact INR admission unknown"
        )
        field_provenance = {
            "place_identity": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "coordinates": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "opening_hours": FieldProvenance(
                status="verified_provider" if available else "unknown",
                source="google_places",
                retrieved_at=now,
            ),
            "visit_duration": FieldProvenance(
                status="unknown",
                source="google_places",
                retrieved_at=now,
                note="Visit duration not provided by Google Places",
            ),
            "admission_price": FieldProvenance(
                status="unknown",
                source="google_places",
                retrieved_at=now,
                note=price_note,
            ),
            "accessibility": FieldProvenance(
                status="verified_provider" if accessibility is not None else "unknown",
                source="google_places",
                retrieved_at=now,
            ),
            "categories": FieldProvenance(
                status="verified_provider" if (self.primaryType or self.types) else "unknown",
                source="google_places",
                retrieved_at=now,
            ),
            "rating": FieldProvenance(
                status="verified_provider" if (self.rating is not None or self.userRatingCount is not None) else "unknown",
                source="google_places",
                retrieved_at=now,
            ),
            "business_status": FieldProvenance(
                status="verified_provider" if business_status != "unknown" else "unknown",
                source="google_places",
                retrieved_at=now,
            ),
        }

        return Attraction(
            place_id=self.id,
            name=self.displayName.text,
            **self.location.model_dump(),
            formatted_address=self.formattedAddress,
            city=address.get("locality"),
            state=address.get("administrative_area_level_1"),
            country=address.get("country"),
            category=self.primaryType or "unknown",
            primary_category=self.primaryType,
            canonical_category=canonical_category,
            secondary_categories=[t for t in self.types if t != self.primaryType],
            business_status=business_status,
            utc_offset_minutes=self.utcOffsetMinutes,
            rating=self.rating,
            review_count=self.userRatingCount,
            price_level=self.priceLevel,
            visit_duration_minutes=None,
            admission_price_paise=None,
            accessibility=accessibility,
            photos=self.photos,
            opening_hours=hours if available else None,
            opening_hours_status="verified" if available else "unavailable",
            source="google_places",
            source_retrieved_at=now,
            last_verified_at=None,
            verification_status="provider_reported",
            data_completeness="complete"
            if all(
                v is not None
                for v in (
                    self.formattedAddress,
                    address.get("locality"),
                    address.get("country"),
                    address.get("administrative_area_level_1"),
                    self.primaryType,
                    self.rating,
                    self.userRatingCount,
                    self.priceLevel,
                )
            )
            and available
            and self.photos
            else "partial",
            field_provenance=field_provenance,
            cache_ttl_seconds=cache_ttl,
            cache_expires_at=cache_expires,
        )


def _resolve_search_category(category: str | None) -> tuple[str | None, str | None]:
    """Return (includedType, fallback_query_term) for :searchText."""
    if not category or not category.strip():
        return None, None
    raw = category.strip()
    canonical = resolve_canonical_category(raw)
    if raw in ALL_GOOGLE_TYPES:
        return raw, None
    if canonical is not None:
        return CATEGORY_PRIMARY_GOOGLE_TYPE[canonical], None
    if GOOGLE_TYPE_PATTERN.fullmatch(raw):
        return raw, None
    return None, raw


def _resolve_nearby_types(category: str | None) -> list[str]:
    """Return includedTypes list for :searchNearby."""
    if not category or not category.strip():
        return ["tourist_attraction"]
    raw = category.strip()
    if raw in ALL_GOOGLE_TYPES:
        return [raw]
    canonical = resolve_canonical_category(raw)
    if canonical is not None:
        return list(CATEGORY_TO_GOOGLE_TYPES[canonical])
    if GOOGLE_TYPE_PATTERN.fullmatch(raw):
        return [raw]
    return ["tourist_attraction"]


class GooglePlaces:
    def __init__(self, key: SecretStr | None, ttl: int = 0, transport: httpx.AsyncBaseTransport | None = None):
        self.key = key
        self.ttl = ttl
        self.transport = transport
        self.cache: OrderedDict[str, tuple[float, list[str]]] = OrderedDict()

    async def request(self, suffix: str, mask: str, body: dict | None = None) -> dict:
        if not self.key or not self.key.get_secret_value():
            raise ProviderError("google_places_unconfigured")
        headers = {"X-Goog-Api-Key": self.key.get_secret_value(), "X-Goog-FieldMask": mask}
        async with httpx.AsyncClient(transport=self.transport, timeout=4, trust_env=False) as client:
            for attempt in range(2):
                retry_delay = 0.2
                try:
                    response = await client.request(
                        "GET" if body is None else "POST", BASE + suffix, headers=headers, json=body
                    )
                except httpx.TimeoutException:
                    error = "provider_timeout"
                except httpx.RequestError:
                    error = "provider_unavailable"
                else:
                    if response.is_success:
                        try:
                            payload = response.json()
                        except ValueError:
                            payload = None
                        if not isinstance(payload, dict):
                            raise ProviderError("invalid_provider_response")
                        return payload
                    code = response.status_code
                    if code == 429 or code == 403:
                        try:
                            reasons = {
                                d.get("reason")
                                for d in response.json()["error"].get("details", [])
                                if isinstance(d, dict)
                            }
                        except (ValueError, KeyError, AttributeError, TypeError):
                            reasons = set()
                        if reasons & {"QUOTA_EXCEEDED", "DAILY_LIMIT_EXCEEDED", "BILLING_DISABLED"}:
                            raise ProviderError("provider_quota_exhausted")
                    if code == 429:
                        error = "provider_rate_limited"
                        retry = response.headers.get("Retry-After")
                        if retry:
                            if not retry.isdecimal() or int(retry) > 1:
                                raise ProviderError(error)
                            retry_delay = float(retry)
                    elif code >= 500:
                        error = "provider_unavailable"
                    else:
                        raise ProviderError(
                            {403: "provider_access_denied", 401: "provider_access_denied", 404: "place_not_found"}.get(
                                code, "invalid_provider_request"
                            )
                        )
                if attempt:
                    raise ProviderError(error)
                await asyncio.sleep(retry_delay)
        raise ProviderError("provider_unavailable")

    async def details(self, place_id: str) -> Attraction:
        if not PLACE_ID.fullmatch(place_id):
            raise ProviderError("invalid_place_id")
        raw = await self.request("/" + place_id, DETAIL_MASK)
        try:
            place = Place.model_validate(raw)
            if place.id == place_id:
                return place.normalize(ttl=self.ttl)
        except ValidationError:
            pass
        raise ProviderError("invalid_provider_response")

    async def _details_or_not_found(self, place_id: str) -> tuple[Attraction | None, dict | None]:
        try:
            return await self.details(place_id), None
        except ProviderError as exc:
            if str(exc) == "place_not_found":
                return None, {"place_id": place_id, "error": "place_not_found"}
            raise

    async def listing(self, destination: str, suffix: str, body: dict) -> AttractionSearchResult:
        cache_key = json.dumps([suffix, body], sort_keys=True)
        cached = self.cache.get(cache_key)
        if cached:
            if cached[0] > monotonic():
                try:
                    async with asyncio.timeout(20):
                        outcomes = await asyncio.gather(*(self._details_or_not_found(pid) for pid in cached[1]))
                    records = [rec for rec, err in outcomes if rec is not None]
                    errors = [err for rec, err in outcomes if err is not None]
                    if errors:
                        if records:
                            self.cache[cache_key] = cached[0], [r.place_id for r in records]
                        else:
                            self.cache.pop(cache_key, None)
                    return AttractionSearchResult(
                        destination=destination,
                        attractions=records,
                        is_mock=False,
                        provider_errors=errors,
                    )
                except TimeoutError:
                    raise ProviderError("provider_timeout") from None
            self.cache.pop(cache_key, None)
        mask = SEARCH_MASK + (",nextPageToken" if suffix == ":searchText" else "")
        raw = await self.request(suffix, mask, body)
        places = raw.get("places", [])
        token = raw.get("nextPageToken")
        if not isinstance(places, list) or token is not None and not isinstance(token, str):
            raise ProviderError("invalid_provider_response")
        unique: dict[str, Attraction] = {}
        omitted = 0
        for item in places:
            try:
                place = Place.model_validate(item).normalize(ttl=self.ttl)
            except ValidationError:
                omitted += 1
                continue
            unique.setdefault(place.place_id, place)
        if self.ttl and not token and "pageToken" not in body and not omitted:
            self.cache[cache_key] = monotonic() + self.ttl, list(unique)
            if len(self.cache) > 128:
                self.cache.popitem(last=False)
        return AttractionSearchResult(
            destination=destination,
            attractions=list(unique.values()),
            is_mock=False,
            next_page_token=token,
            omitted_records=omitted,
        )

    async def search(
        self,
        destination: str,
        interests: list[str],
        category: str | None,
        bounds: Bounds | None,
        page_token: str | None,
    ) -> AttractionSearchResult:
        included_type, fallback_term = _resolve_search_category(category)
        terms = [*interests]
        if fallback_term:
            terms.append(fallback_term)
        query = " ".join([*terms, "attractions in", destination])
        body: dict[str, object] = {"textQuery": query, "pageSize": 10, "regionCode": "IN"}
        if included_type:
            body.update(includedType=included_type, strictTypeFiltering=True)
        if bounds:
            body["locationRestriction"] = {"rectangle": bounds.model_dump()}
        if page_token:
            body["pageToken"] = page_token
        return await self.listing(destination, ":searchText", body)

    async def nearby(self, center: Point, radius: float, category: str | None) -> AttractionSearchResult:
        return await self.listing(
            "nearby",
            ":searchNearby",
            {
                "includedTypes": _resolve_nearby_types(category),
                "maxResultCount": 10,
                "locationRestriction": {"circle": {"center": center.model_dump(), "radius": radius}},
            },
        )


__all__ = [
    "ALL_GOOGLE_TYPES",
    "BASE",
    "BUSINESS_STATUS_MAP",
    "CATEGORY_TO_GOOGLE_TYPES",
    "Component",
    "DETAIL_MASK",
    "FIELDS",
    "GooglePlaces",
    "Localized",
    "Opening",
    "PLACE_ID",
    "Place",
    "SEARCH_MASK",
    "is_attraction_stale",
]
