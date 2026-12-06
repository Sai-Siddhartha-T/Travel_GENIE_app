"""Travel-day availability derivation and hotel/transport consistency checks (Milestone 7.8)."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.schemas.optimization import AvailableDay
from app.schemas.transport import TransportTimeline
from app.schemas.travel import HotelOrigin
from app.services.opening_windows import INDIA_TZ


def _tz(name: str):
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return INDIA_TZ


def validate_hotel_transport_consistency(
    hotel: HotelOrigin | None,
    timeline: TransportTimeline | None,
) -> None:
    """Ensure hotel check-in/check-out dates do not conflict with selected transport."""
    if hotel is None or timeline is None:
        return
    arr_local = timeline.outbound.arrival_time.astimezone(
        _tz(timeline.outbound.arrival_timezone)
    )
    if hotel.check_in_date is not None and arr_local.date() > hotel.check_in_date:
        raise ValueError(
            f"Hotel check-in date ({hotel.check_in_date}) precedes transport arrival ({arr_local.date()})."
        )
    if timeline.return_leg is not None and hotel.check_out_date is not None:
        ret_dep_local = timeline.return_leg.departure_time.astimezone(
            _tz(timeline.return_leg.departure_timezone)
        )
        if ret_dep_local.date() < hotel.check_out_date:
            raise ValueError(
                f"Hotel check-out date ({hotel.check_out_date}) follows return transport departure ({ret_dep_local.date()})."
            )


def apply_transport_timeline_to_days(
    days: list[AvailableDay],
    timeline: TransportTimeline,
) -> tuple[list[AvailableDay], list[str]]:
    """Constrain AvailableDay windows from outbound arrival and return departure times."""
    arr_local = timeline.outbound.arrival_time.astimezone(
        _tz(timeline.outbound.arrival_timezone)
    )
    arr_date = arr_local.date()
    arr_min = arr_local.hour * 60 + arr_local.minute
    transfer_in = timeline.transfer_duration_minutes or 0
    earliest_start = arr_min + transfer_in + timeline.arrival_buffer_minutes

    ret_date = None
    latest_end = None
    if timeline.return_leg is not None:
        ret_local = timeline.return_leg.departure_time.astimezone(
            _tz(timeline.return_leg.departure_timezone)
        )
        ret_date = ret_local.date()
        ret_min = ret_local.hour * 60 + ret_local.minute
        transfer_out = (
            timeline.return_transfer_duration_minutes
            if timeline.return_transfer_duration_minutes is not None
            else transfer_in
        )
        latest_end = ret_min - transfer_out - timeline.departure_buffer_minutes

    warnings: list[str] = []
    if timeline.transfer_duration_minutes is None:
        warnings.append(
            "Terminal transfer duration is unavailable; arrival/departure windows use explicit buffer only."
        )

    out_days: list[AvailableDay] = []
    for day in days:
        d = day.model_copy()
        if d.date < arr_date:
            d.blocked = True
            warnings.append(f"Day {d.date} blocked: before transport arrival ({arr_date}).")
        elif d.date == arr_date:
            new_start = max(d.start, earliest_start)
            if new_start >= d.end:
                d.blocked = True
                warnings.append(
                    f"Arrival day {d.date} has no available sightseeing window after arrival and transfer."
                )
            else:
                d.start = new_start

        if not d.blocked and ret_date is not None and latest_end is not None:
            if d.date > ret_date:
                d.blocked = True
                warnings.append(f"Day {d.date} blocked: after return departure ({ret_date}).")
            elif d.date == ret_date:
                new_end = min(d.end, latest_end)
                if new_end <= d.start:
                    d.blocked = True
                    warnings.append(
                        f"Departure day {d.date} has no available sightseeing window before departure and transfer."
                    )
                else:
                    d.end = new_end
        out_days.append(d)

    return out_days, warnings
