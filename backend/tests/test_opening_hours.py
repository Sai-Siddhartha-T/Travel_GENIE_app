"""Deterministic unit tests for India-local opening-hours intelligence."""
from datetime import date, datetime

import pytest

from app.schemas.attraction import Attraction, Hours
from app.schemas.optimization import Selection
from app.services.opening_windows import INDIA, INDIA_TZ, evaluate_windows, windows

MON = date(2027, 1, 4)
TUE = date(2027, 1, 5)
SAT = date(2027, 1, 9)
SUN = date(2027, 1, 10)


def _selection(**attraction_overrides) -> Selection:
    base = {
        "place_id": "test_place",
        "name": "Test Monument",
        "latitude": 17.3616,
        "longitude": 78.4747,
        "category": "historical_landmark",
        "opening_hours_status": "verified",
        "source": "google_places",
        "country": "India",
    }
    base.update(attraction_overrides)
    return Selection(attraction=Attraction.model_validate(base))


def test_india_timezone_and_naive_retrieved_at_normalization() -> None:
    assert INDIA_TZ.utcoffset(datetime(2027, 1, 4, 12, 0)) == INDIA.utcoffset(None)
    # Naive 2027-01-03T20:00:00 UTC == 2027-01-04T01:30:00 IST -> age on MON (2027-01-04) is 0 days!
    sel = _selection(
        source_retrieved_at=datetime(2027, 1, 3, 20, 0, 0),
        opening_hours=Hours(
            regular_periods=[],
            current_periods=[
                {
                    "open": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 10, "minute": 0},
                    "close": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 17, "minute": 0},
                }
            ],
        ),
    )
    ev = evaluate_windows(sel, MON)
    assert ev.schedule_status == "verified"
    assert ev.intervals == [(600, 1020)]
    assert ev.warning is None


def test_non_ist_utc_offset_attaches_diagnostic_warning() -> None:
    sel = _selection(
        utc_offset_minutes=240,
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": 1, "hour": 9, "minute": 0}, "close": {"day": 1, "hour": 17, "minute": 0}}
            ]
        ),
    )
    ev = evaluate_windows(sel, MON)
    assert ev.schedule_status == "verified"
    assert ev.intervals == [(540, 1020)]
    assert ev.warning is not None and "UTC offset" in ev.warning


def test_multiple_periods_per_day_and_lunch_gap_preserved() -> None:
    sel = _selection(
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": 1, "hour": 8, "minute": 0}, "close": {"day": 1, "hour": 12, "minute": 0}},
                {"open": {"day": 1, "hour": 11, "minute": 30}, "close": {"day": 1, "hour": 13, "minute": 0}},
                {"open": {"day": 1, "hour": 16, "minute": 0}, "close": {"day": 1, "hour": 20, "minute": 0}},
            ]
        )
    )
    ev = evaluate_windows(sel, MON)
    assert ev.schedule_status == "verified"
    assert ev.intervals == [(480, 780), (960, 1200)]


def test_after_midnight_closure_weekly_and_dated() -> None:
    # Weekly: Saturday (day=6) 20:00 -> Sunday (day=0) 02:00
    weekly = _selection(
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": 6, "hour": 20, "minute": 0}, "close": {"day": 0, "hour": 2, "minute": 0}}
            ]
        )
    )
    assert evaluate_windows(weekly, SAT).intervals == [(1200, 1440)]
    assert evaluate_windows(weekly, SUN).intervals == [(0, 120)]
    assert evaluate_windows(weekly, MON).intervals == []
    assert evaluate_windows(weekly, MON).schedule_status == "closed"

    # Dated current_periods spanning midnight from SAT 21:00 to SUN 01:30
    dated = _selection(
        source_retrieved_at=datetime(2027, 1, 9, 4, 0, tzinfo=INDIA),
        opening_hours=Hours(
            regular_periods=[],
            current_periods=[
                {
                    "open": {"date": {"year": 2027, "month": 1, "day": 9}, "hour": 21, "minute": 0},
                    "close": {"date": {"year": 2027, "month": 1, "day": 10}, "hour": 1, "minute": 30},
                }
            ],
        ),
    )
    assert evaluate_windows(dated, SAT).intervals == [(1260, 1440)]
    assert evaluate_windows(dated, SUN).intervals == [(0, 90)]


def test_weekday_closure_returns_empty_with_no_error_warning() -> None:
    # Open Tuesday only -> closed on Monday
    sel = _selection(
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": 2, "hour": 10, "minute": 0}, "close": {"day": 2, "hour": 17, "minute": 0}}
            ]
        )
    )
    intervals, warning = windows(sel, MON)
    assert intervals == []
    assert warning is None
    assert evaluate_windows(sel, MON).schedule_status == "closed"
    assert evaluate_windows(sel, TUE).intervals == [(600, 1020)]


@pytest.mark.parametrize("status,expected_text", [
    ("closed_permanently", "closed permanently"),
    ("closed_temporarily", "closed temporarily"),
])
def test_business_status_closures_rejected(status, expected_text) -> None:
    sel = _selection(
        business_status=status,
        opening_hours=Hours(regular_periods=[{"open": {"day": 0, "hour": 0, "minute": 0}}]),
    )
    ev = evaluate_windows(sel, MON)
    assert ev.intervals == []
    assert ev.schedule_status == "closed"
    assert ev.warning is not None and expected_text in ev.warning


def test_special_days_closure_and_current_override() -> None:
    # Special day with no active current_periods covering that day -> closed
    closed_special = _selection(
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": 1, "hour": 9, "minute": 0}, "close": {"day": 1, "hour": 18, "minute": 0}}
            ],
            special_days=[{"date": {"year": 2027, "month": 1, "day": 4}}],
        )
    )
    ev_closed = evaluate_windows(closed_special, MON)
    assert ev_closed.intervals == []
    assert ev_closed.schedule_status == "closed"
    assert ev_closed.warning == "Closed on special date per provider schedule"

    # Special day with active current_periods giving modified hours -> verified modified hours
    modified_special = _selection(
        source_retrieved_at=datetime(2027, 1, 4, 2, 0, tzinfo=INDIA),
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": 1, "hour": 9, "minute": 0}, "close": {"day": 1, "hour": 18, "minute": 0}}
            ],
            current_periods=[
                {
                    "open": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 11, "minute": 0},
                    "close": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 14, "minute": 0},
                }
            ],
            special_days=[{"date": {"year": 2027, "month": 1, "day": 4}}],
        ),
    )
    ev_mod = evaluate_windows(modified_special, MON)
    assert ev_mod.schedule_status == "verified"
    assert ev_mod.intervals == [(660, 840)]


def test_24_hour_confirmed_vs_missing_unverified_distinction() -> None:
    confirmed_24h = _selection(
        opening_hours_status="verified",
        opening_hours=Hours(regular_periods=[{"open": {"day": 0, "hour": 0, "minute": 0}}]),
    )
    ev_24 = evaluate_windows(confirmed_24h, MON)
    assert ev_24.schedule_status == "verified"
    assert ev_24.intervals == [(0, 1440)]
    assert ev_24.warning is None

    for missing_status in ("unavailable", "not_verified"):
        missing = _selection(opening_hours_status=missing_status, opening_hours=None)
        ev_missing = evaluate_windows(missing, MON)
        assert ev_missing.schedule_status == "conditional"
        assert ev_missing.intervals == [(0, 1440)]
        assert ev_missing.warning is not None and "Opening hours unverified" in ev_missing.warning


def test_dated_missing_close_requires_truncated_or_canonical_24h() -> None:
    # Dated period missing close WITHOUT truncated=True and not hour=0 -> unparseable (never invent close)
    untruncated = _selection(
        source_retrieved_at=datetime(2027, 1, 4, 2, 0, tzinfo=INDIA),
        opening_hours=Hours(
            regular_periods=[],
            current_periods=[
                {"open": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 9, "minute": 0}}
            ],
        ),
    )
    ev_bad = evaluate_windows(untruncated, MON)
    assert ev_bad.schedule_status == "unparseable"
    assert ev_bad.intervals == []
    assert ev_bad.warning == "Verified opening periods cannot be interpreted"

    # Dated period missing close WITH truncated=True -> valid open-ended through end of day
    truncated = _selection(
        source_retrieved_at=datetime(2027, 1, 4, 2, 0, tzinfo=INDIA),
        opening_hours=Hours(
            regular_periods=[],
            current_periods=[
                {"open": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 9, "minute": 0}, "truncated": True}
            ],
        ),
    )
    ev_trunc = evaluate_windows(truncated, MON)
    assert ev_trunc.schedule_status == "verified"
    assert ev_trunc.intervals == [(540, 1440)]


def test_text_only_and_malformed_verified_hours_are_unparseable() -> None:
    text_only = _selection(opening_hours=Hours(regular=["Mon: 9-5"]))
    ev_text = evaluate_windows(text_only, MON)
    assert ev_text.schedule_status == "unparseable"
    assert ev_text.intervals == []
    assert ev_text.warning == "Verified hours require dated windows or machine-readable periods"

    malformed = _selection(
        opening_hours=Hours(
            regular_periods=[
                {"open": {"day": 1, "hour": 25, "minute": 0}, "close": {"day": 1, "hour": 17, "minute": 0}}
            ]
        )
    )
    ev_bad = evaluate_windows(malformed, MON)
    assert ev_bad.schedule_status == "unparseable"
    assert ev_bad.intervals == []
    assert ev_bad.warning == "Verified opening periods cannot be interpreted"


def test_truncated_dated_period_does_not_bleed_into_subsequent_days() -> None:
    # Day 1 (MON 2027-01-04) is truncated=True at 09:00; Day 2 (TUE 2027-01-05) has 10:00-14:00.
    with_day2 = _selection(
        source_retrieved_at="2027-01-04T03:00:00Z",
        opening_hours=Hours(
            regular_periods=[],
            current_periods=[
                {"open": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 9, "minute": 0}, "truncated": True},
                {
                    "open": {"date": {"year": 2027, "month": 1, "day": 5}, "hour": 10, "minute": 0},
                    "close": {"date": {"year": 2027, "month": 1, "day": 5}, "hour": 14, "minute": 0},
                },
            ],
        ),
    )
    ev_day1 = evaluate_windows(with_day2, MON)
    assert ev_day1.schedule_status == "verified"
    assert ev_day1.intervals == [(540, 1440)]

    ev_day2 = evaluate_windows(with_day2, TUE)
    assert ev_day2.schedule_status == "verified"
    assert ev_day2.intervals == [(600, 840)]

    # When Day 2 has no period at all, Day 1's truncated period must NOT bleed into Day 2.
    day1_only = _selection(
        source_retrieved_at="2027-01-04T03:00:00Z",
        opening_hours=Hours(
            regular_periods=[],
            current_periods=[
                {"open": {"date": {"year": 2027, "month": 1, "day": 4}, "hour": 9, "minute": 0}, "truncated": True},
            ],
        ),
    )
    ev_closed = evaluate_windows(day1_only, TUE)
    assert ev_closed.schedule_status == "closed"
    assert ev_closed.intervals == []
