"""SerpApi Google Maps & Google Hotels discovery provider."""

from collections import OrderedDict
from datetime import UTC, datetime
import hashlib
import math
from time import monotonic

import httpx
from pydantic import BaseModel, Field, SecretStr

from app.schemas.attraction import Attraction, AttractionSearchResult, FieldProvenance
from app.schemas.hospitality import RestaurantCandidate
from app.schemas.route import Point
from app.tools.providers import Bounds, ProviderError, canonical_category_for_types

SERPAPI_URL = "https://serpapi.com/search.json"


class HotelOption(BaseModel):
    hotel_id: str | None = None
    name: str
    latitude: float | None = None
    longitude: float | None = None
    address: str | None = None
    rating: float | None = None
    review_count: int | None = None
    price_paise: int | None = None
    currency: str | None = None
    price_basis: str = "unknown"
    amenities: list[str] = Field(default_factory=list)
    hotel_category: str | None = None
    image_url: str | None = None
    availability_status: str = "unknown"
    price_verification: str = "unavailable"
    source: str = "serpapi_hotels"
    retrieved_at: datetime


class SerpApiPlacesProvider:
    """Async SerpApi provider for attractions, hotels, restaurants, and place details."""

    def __init__(
        self,
        api_key: SecretStr | None,
        ttl: int = 0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.key = api_key
        self.ttl = ttl
        self.transport = transport
        self.cache: OrderedDict[str, tuple[float, list[Attraction]]] = OrderedDict()
        self.hotel_cache: OrderedDict[str, tuple[float, list[HotelOption]]] = OrderedDict()

    async def _get(self, params: dict) -> dict:
        if self.key is None or not self.key.get_secret_value().strip():
            raise ProviderError("serpapi_unconfigured")
        query = {**params, "api_key": self.key.get_secret_value()}
        async with httpx.AsyncClient(
            transport=self.transport, timeout=8.0, trust_env=False
        ) as client:
            for attempt in range(2):
                try:
                    res = await client.get(SERPAPI_URL, params=query)
                except httpx.TimeoutException:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_timeout") from None
                except httpx.RequestError:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_unavailable") from None

                if res.status_code in (401, 403):
                    raise ProviderError("provider_access_denied")
                if res.status_code == 429:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_rate_limited")
                if res.status_code >= 500:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_unavailable")
                if not res.is_success:
                    raise ProviderError("invalid_provider_request")
                try:
                    data = res.json()
                except ValueError:
                    raise ProviderError("invalid_provider_response") from None
                if not isinstance(data, dict):
                    raise ProviderError("invalid_provider_response")
                return data
        raise ProviderError("provider_unavailable")

    def _normalize_place(self, raw: dict, category_hint: str) -> Attraction | None:
        coords = raw.get("gps_coordinates")
        if not isinstance(coords, dict):
            return None
        lat, lon = coords.get("latitude"), coords.get("longitude")
        if (
            not isinstance(lat, (int, float))
            or isinstance(lat, bool)
            or not isinstance(lon, (int, float))
            or isinstance(lon, bool)
            or not math.isfinite(lat)
            or not math.isfinite(lon)
            or not (-90 <= lat <= 90)
            or not (-180 <= lon <= 180)
        ):
            return None
        place_id = str(raw.get("place_id") or raw.get("data_id") or "").strip()
        title = str(raw.get("title") or "").strip()
        if not place_id or not title:
            return None
        now = datetime.now(UTC)
        raw_type = raw.get("type")
        canonical = canonical_category_for_types(
            str(raw_type) if raw_type else None,
            raw.get("types") if isinstance(raw.get("types"), list) else None,
            category_hint,
        )
        rating = (
            float(raw["rating"])
            if isinstance(raw.get("rating"), (int, float))
            and not isinstance(raw.get("rating"), bool)
            and 1 <= float(raw["rating"]) <= 5
            else None
        )
        review_count = (
            int(raw["reviews"])
            if isinstance(raw.get("reviews"), int)
            and not isinstance(raw.get("reviews"), bool)
            and raw["reviews"] >= 0
            else None
        )
        has_hours = bool(raw.get("hours") or raw.get("operating_hours"))
        prov = {
            "place_identity": FieldProvenance(status="verified_provider", source="serpapi_google_maps", retrieved_at=now),
            "coordinates": FieldProvenance(status="verified_provider", source="serpapi_google_maps", retrieved_at=now),
            "categories": FieldProvenance(status="verified_provider" if raw_type else "estimated", source="serpapi_google_maps", retrieved_at=now),
            "opening_hours": FieldProvenance(status="unknown" if not has_hours else "estimated", source="serpapi_google_maps", retrieved_at=now, note="SerpApi hours text is unverified"),
            "visit_duration": FieldProvenance(status="unknown", source="serpapi_google_maps", retrieved_at=now),
            "rating": FieldProvenance(status="verified_provider" if rating is not None else "unknown", source="serpapi_google_maps", retrieved_at=now),
        }
        return Attraction(
            place_id=place_id,
            name=title,
            latitude=float(lat),
            longitude=float(lon),
            formatted_address=raw.get("address"),
            category=str(raw_type or category_hint),
            primary_category=raw_type if isinstance(raw_type, str) else None,
            canonical_category=canonical,
            rating=rating,
            review_count=review_count,
            opening_hours_status="not_verified" if has_hours else "unavailable",
            source="serpapi_google_maps",
            source_retrieved_at=now,
            verification_status="provider_reported",
            data_completeness="partial",
            field_provenance=prov,
        )

    async def search(
        self,
        destination: str,
        interests: list[str],
        category: str | None,
        bounds: Bounds | None,
        page_token: str | None,
    ) -> AttractionSearchResult:
        cache_key = f"{destination}:{category}:{','.join(interests)}:{page_token}"
        if self.ttl > 0 and cache_key in self.cache:
            ts, cached = self.cache[cache_key]
            if monotonic() - ts < self.ttl:
                return AttractionSearchResult(
                    destination=destination, attractions=cached, is_mock=False
                )

        q = f"{category or 'tourist attractions'} in {destination}, India"
        params = {"engine": "google_maps", "q": q, "type": "search"}
        if page_token:
            params["start"] = page_token
        data = await self._get(params)
        raw_list = data.get("local_results") or []
        seen: set[str] = set()
        results: list[Attraction] = []
        for item in raw_list:
            if not isinstance(item, dict):
                continue
            attr = self._normalize_place(item, category or "attraction")
            if attr and attr.place_id not in seen:
                if bounds and not bounds.contains(attr):
                    continue
                seen.add(attr.place_id)
                results.append(attr)

        if self.ttl > 0:
            self.cache[cache_key] = (monotonic(), results)
        return AttractionSearchResult(
            destination=destination, attractions=results, is_mock=False
        )

    async def details(self, place_id: str) -> Attraction:
        data = await self._get(
            {"engine": "google_maps", "type": "place", "place_id": place_id}
        )
        raw = data.get("place_results")
        if not isinstance(raw, dict):
            raise ProviderError("place_not_found")
        attr = self._normalize_place(raw, "attraction")
        if attr is None:
            raise ProviderError("invalid_provider_response")
        return attr

    async def nearby(
        self, center: Point, radius: float, category: str | None
    ) -> AttractionSearchResult:
        q = category or "restaurants"
        data = await self._get(
            {
                "engine": "google_maps",
                "q": q,
                "ll": f"@{center.latitude},{center.longitude},14z",
                "type": "search",
            }
        )
        seen: set[str] = set()
        results: list[Attraction] = []
        for item in data.get("local_results") or []:
            if not isinstance(item, dict):
                continue
            a = self._normalize_place(item, q)
            if a is not None and a.place_id not in seen:
                seen.add(a.place_id)
                results.append(a)
        return AttractionSearchResult(
            destination="nearby", attractions=results, is_mock=False
        )

    async def search_hotels(
        self,
        destination: str,
        check_in: str,
        check_out: str,
        *,
        guests: int = 2,
        rooms: int = 1,
    ) -> list[HotelOption]:
        cache_key = f"hotels:{destination}:{check_in}:{check_out}:{guests}:{rooms}"
        if self.ttl > 0 and cache_key in self.hotel_cache:
            ts, cached = self.hotel_cache[cache_key]
            if monotonic() - ts < self.ttl:
                return cached

        data = await self._get(
            {
                "engine": "google_hotels",
                "q": f"Hotels in {destination}, India",
                "check_in_date": check_in,
                "check_out_date": check_out,
                "adults": guests,
                "currency": "INR",
            }
        )
        now = datetime.now(UTC)
        hotels: list[HotelOption] = []
        for prop in data.get("properties") or []:
            if not isinstance(prop, dict) or not prop.get("name"):
                continue
            name = str(prop["name"]).strip()
            gps = prop.get("gps_coordinates") or {}
            lat = gps.get("latitude")
            lon = gps.get("longitude")
            if not (
                isinstance(lat, (int, float))
                and not isinstance(lat, bool)
                and isinstance(lon, (int, float))
                and not isinstance(lon, bool)
                and math.isfinite(lat)
                and math.isfinite(lon)
                and -90 <= lat <= 90
                and -180 <= lon <= 180
            ):
                lat, lon = None, None

            rate_per_night = prop.get("rate_per_night") or {}
            total_rate = prop.get("total_rate") or {}
            price_paise: int | None = None
            price_basis = "unknown"
            price_ver = "unavailable"
            currency: str | None = None
            if isinstance(rate_per_night, dict) and isinstance(
                rate_per_night.get("extracted_lowest"), (int, float)
            ):
                price_paise = int(round(float(rate_per_night["extracted_lowest"]) * 100))
                price_basis = "per_night"
                price_ver = "provider_reported"
                currency = str(prop.get("currency") or "INR")
            elif isinstance(total_rate, dict) and isinstance(
                total_rate.get("extracted_lowest"), (int, float)
            ):
                price_paise = int(round(float(total_rate["extracted_lowest"]) * 100))
                price_basis = "total_stay"
                price_ver = "provider_reported"
                currency = str(prop.get("currency") or "INR")

            raw_id = prop.get("property_token") or prop.get("hotel_id")
            if not raw_id:
                digest = hashlib.sha1(f"{name.casefold()}:{lat}:{lon}".encode("utf-8")).hexdigest()[:12]
                raw_id = f"hotel_{digest}"

            amenities = [
                str(a) for a in (prop.get("amenities") or []) if isinstance(a, str) and a.strip()
            ]
            reviews = prop.get("reviews")
            review_count = (
                int(reviews)
                if isinstance(reviews, int) and not isinstance(reviews, bool) and reviews >= 0
                else None
            )
            rating_val = prop.get("overall_rating")
            rating = (
                float(rating_val)
                if isinstance(rating_val, (int, float))
                and not isinstance(rating_val, bool)
                and 0 <= float(rating_val) <= 5
                else None
            )
            avail = "available" if price_paise is not None else "unknown"
            images = prop.get("images") or []
            image_url: str | None = None
            if isinstance(images, list) and images:
                first_img = images[0]
                if isinstance(first_img, dict):
                    raw_img = first_img.get("thumbnail") or first_img.get("original_image")
                    if isinstance(raw_img, str) and raw_img.strip():
                        image_url = raw_img.strip()
            if not image_url and isinstance(prop.get("thumbnail"), str) and prop["thumbnail"].strip():
                image_url = prop["thumbnail"].strip()

            hotels.append(
                HotelOption(
                    hotel_id=str(raw_id),
                    name=name,
                    latitude=float(lat) if lat is not None else None,
                    longitude=float(lon) if lon is not None else None,
                    address=prop.get("description") or prop.get("address"),
                    rating=rating,
                    review_count=review_count,
                    price_paise=price_paise,
                    currency=currency,
                    price_basis=price_basis,
                    amenities=amenities,
                    hotel_category=str(prop["hotel_class"]) if prop.get("hotel_class") else None,
                    image_url=image_url,
                    availability_status=avail,
                    price_verification=price_ver,
                    retrieved_at=now,
                )
            )
        if self.ttl > 0:
            self.hotel_cache[cache_key] = (monotonic(), hotels)
        return hotels

    async def search_restaurants(
        self,
        *,
        destination: str | None = None,
        center: Point | None = None,
        cuisine: str | None = None,
    ) -> list[RestaurantCandidate]:
        q = f"{cuisine + ' ' if cuisine else ''}restaurants"
        params: dict = {"engine": "google_maps", "q": q, "type": "search"}
        if center is not None:
            params["ll"] = f"@{center.latitude},{center.longitude},14z"
        elif destination:
            params["q"] = f"{q} in {destination}, India"
        data = await self._get(params)
        now = datetime.now(UTC)
        seen: set[str] = set()
        results: list[RestaurantCandidate] = []
        for item in data.get("local_results") or []:
            if not isinstance(item, dict):
                continue
            coords = item.get("gps_coordinates")
            if not isinstance(coords, dict):
                continue
            lat, lon = coords.get("latitude"), coords.get("longitude")
            if (
                not isinstance(lat, (int, float))
                or isinstance(lat, bool)
                or not isinstance(lon, (int, float))
                or isinstance(lon, bool)
                or not math.isfinite(lat)
                or not math.isfinite(lon)
                or not (-90 <= lat <= 90)
                or not (-180 <= lon <= 180)
            ):
                continue
            pid = str(item.get("place_id") or item.get("data_id") or "").strip()
            title = str(item.get("title") or "").strip()
            if not pid or not title or pid in seen:
                continue
            seen.add(pid)
            # Vegetarian classification ONLY from explicit provider tags/extensions, NEVER from name
            ext_tags: list[str] = []
            for raw_tag in [
                *(item.get("types") or [] if isinstance(item.get("types"), list) else []),
                *(item.get("service_options") or [] if isinstance(item.get("service_options"), list) else []),
                *(item.get("extensions") or [] if isinstance(item.get("extensions"), list) else []),
            ]:
                if isinstance(raw_tag, str) and raw_tag.strip():
                    ext_tags.append(raw_tag.strip())
            veg_supported: bool | None = None
            if any("vegetarian" in t.casefold() or "vegan" in t.casefold() for t in ext_tags):
                veg_supported = True
            elif item.get("vegetarian_options") is True:
                veg_supported = True
            elif item.get("vegetarian_options") is False:
                veg_supported = False

            price_str = item.get("price")
            price_level = len(price_str) if isinstance(price_str, str) and set(price_str) == {"$"} and 1 <= len(price_str) <= 4 else None
            if price_level is None and isinstance(item.get("price_level"), int) and 1 <= item["price_level"] <= 4:
                price_level = item["price_level"]

            rating = (
                float(item["rating"])
                if isinstance(item.get("rating"), (int, float))
                and not isinstance(item.get("rating"), bool)
                and 0 <= float(item["rating"]) <= 5
                else None
            )
            review_count = (
                int(item["reviews"])
                if isinstance(item.get("reviews"), int)
                and not isinstance(item.get("reviews"), bool)
                and item["reviews"] >= 0
                else None
            )
            results.append(
                RestaurantCandidate(
                    place_id=pid,
                    name=title,
                    address=item.get("address"),
                    latitude=float(lat),
                    longitude=float(lon),
                    cuisine=str(item.get("type") or cuisine or "restaurant"),
                    price_level=price_level,
                    estimated_meal_paise=item.get("estimated_meal_paise")
                    if isinstance(item.get("estimated_meal_paise"), int)
                    else None,
                    currency="INR" if isinstance(item.get("estimated_meal_paise"), int) else None,
                    rating=rating,
                    review_count=review_count,
                    opening_hours_status="not_verified" if item.get("hours") else "unavailable",
                    vegetarian_supported=veg_supported,
                    dietary_tags=ext_tags,
                    source="serpapi_google_maps",
                    retrieved_at=now,
                )
            )
        return results
