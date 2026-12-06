"""Unit tests for field-level provenance, overwrite protection, category resolution, and cache TTL freshness."""
import asyncio
from datetime import UTC, datetime, timedelta

from app.schemas.attraction import Attraction, FieldProvenance, Hours, is_attraction_stale
from app.tools.providers import (
    PROVENANCE_RANK,
    MockProvider,
    merge_attraction_record,
    resolve_canonical_category,
)


def _google_attraction(**overrides) -> Attraction:
    now = overrides.pop("source_retrieved_at", datetime(2027, 1, 10, 10, 0, tzinfo=UTC))
    base = {
        "place_id": "hyd_real_001",
        "name": "Charminar",
        "latitude": 17.3616,
        "longitude": 78.4747,
        "category": "historical_landmark",
        "primary_category": "historical_landmark",
        "canonical_category": "historical landmarks",
        "opening_hours_status": "verified",
        "opening_hours": Hours(
            regular_periods=[{"open": {"day": 1, "hour": 9, "minute": 30}, "close": {"day": 1, "hour": 17, "minute": 30}}]
        ),
        "business_status": "operational",
        "rating": 4.5,
        "review_count": 1200,
        "source": "google_places",
        "source_retrieved_at": now,
        "verification_status": "provider_reported",
        "field_provenance": {
            "place_identity": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "coordinates": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "opening_hours": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "visit_duration": FieldProvenance(status="unknown", source="google_places", retrieved_at=now),
            "admission_price": FieldProvenance(status="unknown", source="google_places", retrieved_at=now),
            "accessibility": FieldProvenance(status="unknown", source="google_places", retrieved_at=now),
            "categories": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "rating": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
            "business_status": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=now),
        },
    }
    base.update(overrides)
    return Attraction.model_validate(base)


def test_provenance_authority_rank_order() -> None:
    assert (
        PROVENANCE_RANK["verified_provider"]
        > PROVENANCE_RANK["user_provided"]
        > PROVENANCE_RANK["estimated"]
        > PROVENANCE_RANK["mock_fixture"]
        > PROVENANCE_RANK["unknown"]
    )


def test_mock_estimated_and_unknown_never_overwrite_verified_provider() -> None:
    verified = _google_attraction()
    mock_incoming = Attraction.model_validate(
        {
            "place_id": "hyd_real_001",
            "name": "Stale Mock Charminar",
            "latitude": 17.0,
            "longitude": 78.0,
            "category": "Historical",
            "opening_hours_status": "not_verified",
            "source": "mock_fixture",
            "source_retrieved_at": datetime(2028, 1, 1, tzinfo=UTC),
        }
    )

    merged = merge_attraction_record(verified, mock_incoming)
    assert merged.name == "Charminar"
    assert merged.latitude == 17.3616 and merged.longitude == 78.4747
    assert merged.opening_hours_status == "verified"
    assert merged.opening_hours is not None
    assert merged.source == "google_places"
    assert merged.field_provenance["coordinates"].status == "verified_provider"
    assert merged.field_provenance["opening_hours"].status == "verified_provider"

    # Estimated incoming also cannot overwrite verified_provider coordinates/hours
    estimated_incoming = _google_attraction(
        name="Estimated Name",
        source="estimator",
        source_retrieved_at=datetime(2028, 1, 1, tzinfo=UTC),
        field_provenance={
            "place_identity": FieldProvenance(status="estimated", source="estimator"),
            "coordinates": FieldProvenance(status="estimated", source="estimator"),
            "opening_hours": FieldProvenance(status="estimated", source="estimator"),
        },
    )
    merged_est = merge_attraction_record(verified, estimated_incoming)
    assert merged_est.name == "Charminar"
    assert merged_est.field_provenance["place_identity"].status == "verified_provider"


def test_newer_verified_provider_updates_older_verified_provider_not_vice_versa() -> None:
    older_ts = datetime(2027, 1, 10, 10, 0, tzinfo=UTC)
    newer_ts = datetime(2027, 1, 11, 10, 0, tzinfo=UTC)
    older = _google_attraction(rating=4.3, source_retrieved_at=older_ts)
    newer = _google_attraction(rating=4.7, source_retrieved_at=newer_ts)

    up = merge_attraction_record(older, newer)
    assert up.rating == 4.7
    assert up.source_retrieved_at == newer_ts

    # Older incoming must NOT downgrade newer existing
    down = merge_attraction_record(newer, older)
    assert down.rating == 4.7
    assert down.source_retrieved_at == newer_ts

    # Undated incoming must NOT overwrite timestamped existing
    undated = _google_attraction(rating=3.1, source_retrieved_at=None, field_provenance={
        "rating": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=None),
    })
    keep = merge_attraction_record(newer, undated)
    assert keep.rating == 4.7


def test_user_provided_supplements_fill_unknown_without_clobbering_verified_fields() -> None:
    verified = _google_attraction(price_level="PRICE_LEVEL_INEXPENSIVE")
    user_supplement = Attraction.model_validate(
        {
            "place_id": "hyd_real_001",
            "name": "User Renamed Charminar",
            "latitude": 17.5,
            "longitude": 78.5,
            "category": "Historical",
            "opening_hours_status": "unavailable",
            "source": "user_input",
            "visit_duration_minutes": 75,
            "admission_price_paise": 2500,
            "field_provenance": {
                "place_identity": FieldProvenance(status="user_provided", source="user_input"),
                "coordinates": FieldProvenance(status="user_provided", source="user_input"),
                "opening_hours": FieldProvenance(status="unknown", source="user_input"),
                "visit_duration": FieldProvenance(status="user_provided", source="user_input"),
                "admission_price": FieldProvenance(status="user_provided", source="user_input"),
            },
        }
    )

    merged = merge_attraction_record(verified, user_supplement)
    # Verified identity, coordinates, and opening hours remain untouched
    assert merged.name == "Charminar"
    assert merged.latitude == 17.3616
    assert merged.opening_hours_status == "verified"
    assert merged.price_level == "PRICE_LEVEL_INEXPENSIVE"
    # Unknown duration & admission price are enriched by user_provided data
    assert merged.visit_duration_minutes == 75
    assert merged.admission_price_paise == 2500
    assert merged.field_provenance["visit_duration"].status == "user_provided"
    assert merged.field_provenance["admission_price"].status == "user_provided"


def test_mock_provider_preserves_fixtures_and_resolves_canonical_categories() -> None:
    mock = MockProvider()
    hyderabad = mock.records("Hyderabad")
    assert len(hyderabad) == 3
    assert all(item.opening_hours_status == "not_verified" for item in hyderabad)
    assert hyderabad[0].canonical_category == "historical landmarks"
    assert hyderabad[2].canonical_category == "museums"
    assert hyderabad[0].field_provenance["place_identity"].status == "mock_fixture"
    assert hyderabad[0].field_provenance["admission_price"].status == "unknown"

    res = asyncio.run(mock.search("Hyderabad", ["historical landmarks"], None, None, None))
    assert [a.place_id for a in res.attractions] == ["hyd_001", "hyd_002"]
    assert resolve_canonical_category("temples") == "religious sites"
    assert resolve_canonical_category("parks") == "parks and gardens"

    jaipur = mock.records("Jaipur")
    assert len(jaipur) == 1
    assert jaipur[0].opening_hours_status == "unavailable"
    assert jaipur[0].field_provenance["opening_hours"].status == "unknown"

    google_unavail = _google_attraction(
        place_id="mock_jaipur_001",
        opening_hours_status="unavailable",
        opening_hours=None,
        field_provenance={
            "place_identity": FieldProvenance(status="verified_provider", source="google_places"),
            "coordinates": FieldProvenance(status="verified_provider", source="google_places"),
            "opening_hours": FieldProvenance(status="unknown", source="google_places"),
        },
    )
    merged = merge_attraction_record(google_unavail, jaipur[0])
    assert merged.opening_hours_status == "unavailable"
    assert merged.field_provenance["opening_hours"].status == "unknown"


def test_is_attraction_stale_ttl_and_expiry_checks() -> None:
    t0 = datetime(2027, 1, 10, 10, 0, tzinfo=UTC)
    fresh = _google_attraction(
        source_retrieved_at=t0,
        cache_ttl_seconds=300,
        cache_expires_at=t0 + timedelta(seconds=300),
    )
    assert not is_attraction_stale(fresh, now=t0 + timedelta(seconds=299))
    assert is_attraction_stale(fresh, now=t0 + timedelta(seconds=300))
    assert is_attraction_stale(fresh, now=t0 + timedelta(seconds=301))

    ttl_only = _google_attraction(source_retrieved_at=t0, cache_ttl_seconds=60, cache_expires_at=None)
    assert not is_attraction_stale(ttl_only, now=t0 + timedelta(seconds=59))
    assert is_attraction_stale(ttl_only, now=t0 + timedelta(seconds=60))

    no_ttl = _google_attraction(source_retrieved_at=t0, cache_ttl_seconds=None, cache_expires_at=None)
    assert not is_attraction_stale(no_ttl, now=t0 + timedelta(days=30))


def test_merge_newer_google_missing_hours_keeps_verified_and_handles_naive_timestamps() -> None:
    t1_aware = datetime(2027, 1, 10, 10, 0, tzinfo=UTC)
    t2_naive = datetime(2027, 1, 11, 10, 0)  # naive UTC > t1_aware
    existing = _google_attraction(source_retrieved_at=t1_aware, rating=4.4)

    # Newer Google record lacks opening_hours ("unknown" provenance) but updates rating
    incoming = Attraction.model_validate(
        {
            "place_id": "hyd_real_001",
            "name": "Charminar",
            "latitude": 17.3616,
            "longitude": 78.4747,
            "category": "historical_landmark",
            "opening_hours_status": "unavailable",
            "opening_hours": None,
            "rating": 4.8,
            "review_count": 1500,
            "source": "google_places",
            "source_retrieved_at": t2_naive,
            "verification_status": "provider_reported",
            "field_provenance": {
                "place_identity": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=t2_naive),
                "coordinates": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=t2_naive),
                "opening_hours": FieldProvenance(status="unknown", source="google_places", retrieved_at=t2_naive),
                "rating": FieldProvenance(status="verified_provider", source="google_places", retrieved_at=t2_naive),
            },
        }
    )

    merged = merge_attraction_record(existing, incoming)
    assert merged.opening_hours_status == "verified"
    assert merged.opening_hours is not None
    assert merged.field_provenance["opening_hours"].status == "verified_provider"
    assert merged.rating == 4.8
    assert merged.review_count == 1500
    assert not is_attraction_stale(merged, now=datetime(2027, 1, 12, 10, 0))
