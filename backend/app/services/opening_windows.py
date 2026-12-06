"""Translate Google Places periods into visit windows on one India-local date."""
from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel

from app.schemas.optimization import Selection

try:
    INDIA_TZ: tzinfo = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:  # pragma: no cover - fallback if system tzdata is unavailable
    INDIA_TZ = timezone(timedelta(hours=5, minutes=30))

INDIA = timezone(timedelta(hours=5, minutes=30))
IST_OFFSET_MINUTES = 330


class WindowEvaluation(BaseModel):
    intervals: list[tuple[int, int]]
    warning: str | None = None
    schedule_status: Literal["verified", "conditional", "closed", "unparseable"]
    reason: str | None = None


def _to_india_time(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(INDIA_TZ)


def _minute(point: dict) -> int:
    hour, minute = point.get("hour", 0), point.get("minute", 0)
    if type(hour) is not int or type(minute) is not int or not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError("Invalid opening-hour clock")
    return hour * 60 + minute


def _offset(point: dict) -> int:
    weekday = point["day"]
    if type(weekday) is not int or not 0 <= weekday <= 6:
        raise ValueError("Invalid opening weekday")
    return weekday * 1440 + _minute(point)


def _dated(point: dict, day: date) -> int:
    value = point["date"]
    return (date(value["year"], value["month"], value["day"]) - day).days * 1440 + _minute(point)


def _periods(periods: list[dict], day: date, dated: bool, *, hours_truncated: bool = False) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for period in periods:
        if not isinstance(period, dict):
            raise TypeError("Period must be a dict")
        opening = period["open"]
        if not isinstance(opening, dict):
            raise TypeError("Period open must be a dict")
        if "close" not in period or period["close"] is None:
            if not dated:
                if _offset(opening) == 0:
                    spans.append((0, 1440))  # Google's canonical always-open weekly period.
                    continue
                raise ValueError("Weekly period missing close without 24h canonical start")
            # Dated currentOpeningHours period without close:
            is_truncated = bool(
                period.get("truncated") or opening.get("truncated") or hours_truncated
            )
            is_canonical_24h = _minute(opening) == 0 and (is_truncated or len(periods) == 1)
            if is_truncated or is_canonical_24h:
                start_offset = _dated(opening, day)
                end_offset = (start_offset - _minute(opening)) + 1440
                if start_offset < 1440 and end_offset > 0:
                    spans.append((start_offset, end_offset))
                continue
            raise ValueError("Dated period missing close without truncation or canonical 24h marker")
        closing = period["close"]
        if not isinstance(closing, dict):
            raise TypeError("Period close must be a dict")
        if dated:
            spans.append((_dated(opening, day), _dated(closing, day)))
        else:
            start, end = _offset(opening), _offset(closing)
            if end < start:
                end += 10080
            offset = ((day.weekday() + 1) % 7) * 1440
            spans.extend((start - offset + shift, end - offset + shift) for shift in (0, -10080))
    merged: list[tuple[int, int]] = []
    for a, b in sorted((max(0, a), min(1440, b)) for a, b in spans if max(0, a) < min(1440, b)):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


def _special_day_match(special_days: list[dict] | None, day: date) -> tuple[bool, bool]:
    """Return (matched, explicitly_closed) for `day` in Google specialDays."""
    if not special_days:
        return False, False
    for entry in special_days:
        if not isinstance(entry, dict):
            continue
        raw_date = entry.get("date")
        if not isinstance(raw_date, dict):
            continue
        try:
            parsed = date(raw_date["year"], raw_date["month"], raw_date["day"])
        except (KeyError, TypeError, ValueError):
            continue
        if parsed == day:
            return True, bool(entry.get("closed"))
    return False, False


def _utc_offset_warning(utc_offset_minutes: int | None) -> str | None:
    if utc_offset_minutes is not None and utc_offset_minutes != IST_OFFSET_MINUTES:
        return f"Provider UTC offset ({utc_offset_minutes}m) differs from IST ({IST_OFFSET_MINUTES}m)"
    return None


def evaluate_windows(selection: Selection, day: date) -> WindowEvaluation:
    """Evaluate India-local visit windows with structured schedule status and reason."""
    place = selection.attraction
    if place.business_status in ("closed_permanently", "closed_temporarily"):
        msg = f"Attraction is {place.business_status.replace('_', ' ')}"
        return WindowEvaluation(intervals=[], warning=msg, schedule_status="closed", reason=msg)

    tz_warning = _utc_offset_warning(place.utc_offset_minutes)
    explicit = selection.verified_windows.get(day)
    provided = [(w.start, w.end) for w in explicit] if explicit is not None else None

    if place.opening_hours_status == "verified":
        hours = place.opening_hours
        periods = hours.regular_periods if hours else None
        dated = False
        current_active = False
        if hours and hours.current_periods is not None and place.source_retrieved_at:
            age = (day - _to_india_time(place.source_retrieved_at).date()).days
            if 0 <= age < 7:
                periods, dated = hours.current_periods, True
                current_active = True

        special_matched, special_closed = _special_day_match(hours.special_days if hours else None, day)
        if special_matched and (special_closed or not current_active):
            msg = "Closed on special date per provider schedule"
            return WindowEvaluation(intervals=[], warning=msg, schedule_status="closed", reason=msg)

        if periods is not None:
            try:
                verified = _periods(
                    periods,
                    day,
                    dated,
                    hours_truncated=bool(hours and hours.truncated),
                )
            except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
                msg = "Verified opening periods cannot be interpreted"
                return WindowEvaluation(intervals=[], warning=msg, schedule_status="unparseable", reason=msg)

            if special_matched and not verified:
                msg = "Closed on special date per provider schedule"
                return WindowEvaluation(intervals=[], warning=msg, schedule_status="closed", reason=msg)

            final_intervals = (
                verified
                if provided is None
                else [(max(a, c), min(b, d)) for a, b in provided for c, d in verified if max(a, c) < min(b, d)]
            )
            if not final_intervals:
                return WindowEvaluation(
                    intervals=[],
                    warning=None,
                    schedule_status="closed",
                    reason="Closed on this date per verified schedule",
                )
            return WindowEvaluation(
                intervals=final_intervals,
                warning=tz_warning,
                schedule_status="verified",
                reason=tz_warning,
            )

        if provided is None:
            msg = "Verified hours require dated windows or machine-readable periods"
            return WindowEvaluation(intervals=[], warning=msg, schedule_status="unparseable", reason=msg)

    if provided is not None:
        if not provided:
            return WindowEvaluation(
                intervals=[],
                warning=None,
                schedule_status="closed",
                reason="Closed on this date per caller-verified windows",
            )
        return WindowEvaluation(
            intervals=provided,
            warning=tz_warning,
            schedule_status="verified",
            reason=tz_warning,
        )

    msg = "Opening hours unverified: schedule is conditional and must be confirmed before travel"
    if tz_warning:
        msg = f"{msg} ({tz_warning})"
    return WindowEvaluation(
        intervals=[(0, 1440)],
        warning=msg,
        schedule_status="conditional",
        reason="Opening hours unavailable or unverified",
    )


def windows(selection: Selection, day: date) -> tuple[list[tuple[int, int]], str | None]:
    evaluation = evaluate_windows(selection, day)
    return evaluation.intervals, evaluation.warning
