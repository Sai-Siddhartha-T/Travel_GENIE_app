"""Synthetic Google response shapes; all HTTP requests terminate in MockTransport."""
import asyncio
from datetime import UTC, datetime, timedelta
import json

import httpx
import pytest
from pydantic import SecretStr

from app.schemas.attraction import is_attraction_stale
from app.tools.google_places import DETAIL_MASK, FIELDS, GooglePlaces
from app.tools.providers import Bounds, Point, ProviderError

PLACE = {"id": "example_id", "displayName": {"text": "Synthetic museum"},
         "location": {"latitude": 12.3, "longitude": 77.6}, "primaryType": "museum",
         "rating": 4.2, "userRatingCount": 15, "priceLevel": "PRICE_LEVEL_MODERATE",
         "addressComponents": [{"longText": "Bengaluru", "types": ["locality"]}],
         "currentOpeningHours": {"openNow": False}, "regularOpeningHours": {"weekdayDescriptions": ["Test hours"]},
         "photos": [{"name": "places/example_id/photos/test", "authorAttributions": [{"displayName": "Test author"}]}]}


def provider(handler, ttl=0):
    return GooglePlaces(SecretStr("test-only"), ttl, httpx.MockTransport(handler))


def test_text_search_normalization_and_paging():
    def handle(request):
        assert request.method == "POST" and request.url.path == "/v1/places:searchText"
        assert request.headers["X-Goog-Api-Key"] == "test-only"
        assert "places.regularOpeningHours" in request.headers["X-Goog-FieldMask"]
        body = json.loads(request.content)
        assert body["includedType"] == "museum" and body["pageToken"] == "page1"
        assert "Bengaluru" in body["textQuery"] and "art" in body["textQuery"]
        assert body["locationRestriction"]["rectangle"]["low"]["latitude"] == 12
        return httpx.Response(200, json={"places": [PLACE, PLACE, {"id": "incomplete"}], "nextPageToken": "page2"})

    bounds = Bounds(low=Point(latitude=12, longitude=77), high=Point(latitude=13, longitude=78))
    result = asyncio.run(provider(handle).search("Bengaluru", ["art"], "museum", bounds, "page1"))
    assert not result.is_mock and result.next_page_token == "page2" and result.omitted_records == 1
    place, = result.attractions
    assert place.source == "google_places" and place.place_id == PLACE["id"] and place.city == "Bengaluru"
    assert place.rating == 4.2 and place.review_count == 15 and place.price_level == PLACE["priceLevel"]
    assert place.opening_hours.open_now is False and place.opening_hours.regular == ["Test hours"]
    assert place.photos[0].authorAttributions[0].displayName == "Test author"
    assert place.source_retrieved_at and place.last_verified_at is None


def test_nearby_and_unknown_hours():
    def handle(request):
        assert request.url.path.endswith(":searchNearby")
        body = json.loads(request.content)
        assert body["locationRestriction"]["circle"]["radius"] == 500
        assert body["includedTypes"] == ["museum"]
        return httpx.Response(200, json={"places": [{k: PLACE[k] for k in ("id", "displayName", "location")}]})

    result = asyncio.run(provider(handle).nearby(Point(latitude=12, longitude=77), 500, "museum"))
    place, = result.attractions
    assert place.opening_hours_status == "unavailable" and place.opening_hours is None
    assert place.rating is None and place.data_completeness == "partial"


def test_cache_uses_only_ids_and_refreshes_expired_search(monkeypatch):
    now = [100]
    monkeypatch.setattr("app.tools.google_places.monotonic", lambda: now[0])
    paths = []

    def handle(request):
        paths.append(request.url.path)
        if request.method == "GET":
            assert request.headers["X-Goog-FieldMask"].startswith("id,")
            return httpx.Response(200, json=PLACE | {"rating": 3.5})
        return httpx.Response(200, json={"places": [PLACE]})

    client = provider(handle, ttl=10)
    def search():
        return asyncio.run(client.search("Bengaluru", [], None, None, None))
    assert search().attractions[0].rating == 4.2
    assert search().attractions[0].rating == 3.5
    now[0] += 10
    assert search().attractions[0].rating == 4.2
    assert paths == ["/v1/places:searchText", "/v1/places/example_id", "/v1/places:searchText"]


@pytest.mark.parametrize("status,reason,code,count", [
    (429, "RATE_LIMIT_EXCEEDED", "provider_rate_limited", 2),
    (429, "QUOTA_EXCEEDED", "provider_quota_exhausted", 1),
    (503, "", "provider_unavailable", 2), (404, "", "place_not_found", 1),
    (403, "", "provider_access_denied", 1)])
def test_classified_failure(status, reason, code, count):
    calls = []
    def handle(request):
        calls.append(request.url.path)
        return httpx.Response(status, json={"error": {"message": "sensitive upstream message",
                                                     "details": [{"reason": reason}]}})
    with pytest.raises(ProviderError) as exc:
        asyncio.run(provider(handle).details("example_id"))
    assert str(exc.value) == code and len(calls) == count


def test_timeout_and_malformed_detail():
    def timeout(request):
        raise httpx.ReadTimeout("private upstream text")
    with pytest.raises(ProviderError, match="^provider_timeout$"):
        asyncio.run(provider(timeout).details("example_id"))
    with pytest.raises(ProviderError, match="invalid_provider_response"):
        asyncio.run(provider(lambda r: httpx.Response(200, json={})).details("example_id"))


def test_fields_include_business_status_utc_offset_and_accessibility():
    assert FIELDS[0] == "id"
    assert "regularOpeningHours" in FIELDS
    for required in ("businessStatus", "utcOffsetMinutes", "accessibilityOptions"):
        assert required in FIELDS
        assert required in DETAIL_MASK


@pytest.mark.parametrize("user_category,expected_primary,expected_nearby", [
    ("historical landmarks", "historical_landmark", ["historical_landmark", "monument", "historical_place"]),
    ("Historical", "historical_landmark", ["historical_landmark", "monument", "historical_place"]),
    ("museums", "museum", ["museum", "art_gallery"]),
    ("religious sites", "place_of_worship", ["hindu_temple", "mosque", "church", "gurudwara", "place_of_worship", "buddhist_temple", "jain_temple", "synagogue"]),
    ("parks and gardens", "park", ["park", "garden", "botanical_garden", "national_park"]),
    ("nature and viewpoints", "scenic_spot", ["scenic_spot", "natural_feature", "hiking_area", "wildlife_park", "national_park"]),
    ("entertainment", "tourist_attraction", ["amusement_park", "zoo", "aquarium", "water_park", "performing_arts_theater", "movie_theater"]),
    ("shopping areas", "shopping_mall", ["shopping_mall", "market", "market_place", "department_store"]),
    ("cultural attractions", "cultural_landmark", ["cultural_landmark", "cultural_center", "art_gallery", "performing_arts_theater"]),
])
def test_eight_canonical_categories_mapping(user_category, expected_primary, expected_nearby):
    seen_bodies = []

    def handle(request):
        seen_bodies.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"places": []})

    client = provider(handle)
    res_search = asyncio.run(client.search("Jaipur", [], user_category, None, None))
    res_nearby = asyncio.run(client.nearby(Point(latitude=26.9, longitude=75.8), 1500, user_category))
    assert res_search.attractions == [] and not res_search.is_mock
    assert res_nearby.attractions == [] and not res_nearby.is_mock
    assert seen_bodies[0][1]["includedType"] == expected_primary
    assert seen_bodies[0][1]["strictTypeFiltering"] is True
    assert seen_bodies[1][1]["includedTypes"] == expected_nearby


def test_freeform_category_uses_text_query_without_invalid_included_type():
    captured = {}

    def handle(request):
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"places": []})

    res = asyncio.run(provider(handle).search("Hampi", ["heritage"], "ancient ruins & caves", None, None))
    assert res.attractions == []
    assert "includedType" not in captured["body"]
    assert "ancient ruins & caves" in captured["body"]["textQuery"]


def test_normalization_preserves_missing_values_and_provenance():
    payload = {
        "id": "hyd_real_1",
        "displayName": {"text": "Golconda Fort"},
        "location": {"latitude": 17.3833, "longitude": 78.4011},
        "primaryType": "historical_landmark",
        "types": ["historical_landmark", "tourist_attraction"],
        "businessStatus": "CLOSED_TEMPORARILY",
        "utcOffsetMinutes": 330,
        "priceLevel": "PRICE_LEVEL_FREE",
        "accessibilityOptions": {"wheelchairAccessibleEntrance": True, "wheelchairAccessibleParking": False},
        "regularOpeningHours": {
            "weekdayDescriptions": ["Monday: 9:00 AM - 5:30 PM"],
            "periods": [{"open": {"day": 1, "hour": 9}, "close": {"day": 1, "hour": 17, "minute": 30}}],
            "specialDays": [{"date": {"year": 2027, "month": 1, "day": 26}}],
        },
        "currentOpeningHours": {"truncated": True},
    }

    def handle(_request):
        return httpx.Response(200, json=payload)

    place = asyncio.run(provider(handle, ttl=120).details("hyd_real_1"))
    assert place.business_status == "closed_temporarily"
    assert place.utc_offset_minutes == 330
    assert place.canonical_category == "historical landmarks"
    assert place.category == "historical_landmark"
    assert place.accessibility == {"wheelchairAccessibleEntrance": True, "wheelchairAccessibleParking": False}
    assert place.opening_hours.special_days == [{"date": {"year": 2027, "month": 1, "day": 26}}]
    assert place.opening_hours.truncated is True
    # Never fabricate zero-cost admission from PRICE_LEVEL_FREE or zero rating when missing.
    assert place.admission_price_paise is None
    assert place.visit_duration_minutes is None
    assert place.rating is None
    assert place.review_count is None
    assert place.last_verified_at is None
    assert place.cache_ttl_seconds == 120
    assert place.cache_expires_at is not None
    assert not is_attraction_stale(place)
    assert is_attraction_stale(place, now=datetime.now(UTC) + timedelta(seconds=121))
    assert place.field_provenance["place_identity"].status == "verified_provider"
    assert place.field_provenance["business_status"].status == "verified_provider"
    assert place.field_provenance["accessibility"].status == "verified_provider"
    assert place.field_provenance["admission_price"].status == "unknown"
    assert place.field_provenance["visit_duration"].status == "unknown"
    assert place.field_provenance["rating"].status == "unknown"


def test_cached_listing_records_per_id_not_found_in_provider_errors(monkeypatch):
    now = [100]
    monkeypatch.setattr("app.tools.google_places.monotonic", lambda: now[0])
    place_two = PLACE | {"id": "second_id", "displayName": {"text": "Second Place"}}

    def handle(request):
        if request.method == "POST":
            return httpx.Response(200, json={"places": [PLACE, place_two]})
        if request.url.path == "/v1/places/second_id":
            return httpx.Response(404, json={"error": {"message": "not found"}})
        return httpx.Response(200, json=PLACE)

    client = provider(handle, ttl=60)
    first = asyncio.run(client.search("Bengaluru", [], None, None, None))
    assert [a.place_id for a in first.attractions] == ["example_id", "second_id"]

    cached = asyncio.run(client.search("Bengaluru", [], None, None, None))
    assert [a.place_id for a in cached.attractions] == ["example_id"]
    assert cached.provider_errors == [{"place_id": "second_id", "error": "place_not_found"}]


def test_closed_permanently_missing_hours_empty_places_and_all_404_cache_eviction(monkeypatch):
    now = [200]
    monkeypatch.setattr("app.tools.google_places.monotonic", lambda: now[0])
    calls = []

    closed_place = {
        "id": "closed_perm_1",
        "displayName": {"text": "Closed Monument"},
        "location": {"latitude": 17.36, "longitude": 78.47},
        "businessStatus": "CLOSED_PERMANENTLY",
    }

    def handle(request):
        calls.append((request.method, request.url.path))
        if request.method == "POST":
            body = json.loads(request.content)
            if "EmptyCity" in body["textQuery"]:
                return httpx.Response(200, json={"places": []})
            return httpx.Response(200, json={"places": [closed_place]})
        return httpx.Response(404, json={"error": {"message": "not found"}})

    client = provider(handle, ttl=60)
    empty_res = asyncio.run(client.search("EmptyCity", [], None, None, None))
    assert empty_res.attractions == [] and empty_res.is_mock is False

    first = asyncio.run(client.search("Hyderabad", [], None, None, None))
    assert len(first.attractions) == 1
    attr = first.attractions[0]
    assert attr.business_status == "closed_permanently"
    assert attr.opening_hours is None and attr.opening_hours_status == "unavailable"
    assert attr.rating is None and attr.review_count is None

    # Cache hit where every cached ID returns 404 evicts the cache entry
    second = asyncio.run(client.search("Hyderabad", [], None, None, None))
    assert second.attractions == []
    assert second.provider_errors == [{"place_id": "closed_perm_1", "error": "place_not_found"}]

    # Subsequent call re-queries :searchText because cache entry was evicted
    third = asyncio.run(client.search("Hyderabad", [], None, None, None))
    assert len(third.attractions) == 1
    assert [m for m, _ in calls] == ["POST", "POST", "GET", "POST"]
