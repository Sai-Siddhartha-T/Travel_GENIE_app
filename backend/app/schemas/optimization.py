"""Independent scheduling contract. Minutes are India-local minutes from midnight."""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.attraction import Attraction
from app.schemas.route import Point, Route, TravelMode
from app.schemas.travel import HotelOrigin, TravelRequest, TripCostInputs

Minute = Annotated[int, Field(strict=True, ge=0, le=1440)]
Duration = Annotated[int, Field(strict=True, gt=0, le=1440)]
Paise = Annotated[int, Field(strict=True, ge=0, le=10**12)]
SolverOptimality = Literal["optimal", "feasible", "infeasible", "incomplete", "not_run"]


class Window(BaseModel):
    start: Minute
    end: Minute

    @model_validator(mode="after")
    def ordered(self):
        if self.start >= self.end:
            raise ValueError("Window end must follow its start")
        return self


class AvailableDay(Window):
    date: date
    blocked: bool = False


class Selection(BaseModel):
    attraction: Attraction
    confirmed_country: Literal["IN"] | None = None
    visit_minutes: Duration | None = None
    # Known admission for one traveller. None means unknown; zero means confirmed free.
    admission_paise: Paise | None = None
    priority: int = Field(default=0, ge=0, le=10)
    preferred_start: Minute | None = None
    pinned_day: int | None = Field(default=None, ge=1, le=30)
    # Authoritative dated windows supplied by the caller; [] means confirmed closed.
    verified_windows: dict[date, list[Window]] = Field(default_factory=dict)


class OptimizationRequest(BaseModel):
    trip: TravelRequest
    selected: list[Selection] = Field(min_length=1, max_length=30)
    days: list[AvailableDay] = Field(min_length=1, max_length=30)
    hotel: HotelOrigin | Point | None = None
    routes: list[Route]
    travel_mode: TravelMode
    max_daily_travel_minutes: Minute
    default_visit_minutes: Duration | None = None
    other_trip_cost_paise: Paise | None = None
    preserve_selection_order: bool = False
    allow_exclusions: bool = False
    mandated_place_ids: list[str] = Field(default_factory=list)
    transition_buffer_minutes: Minute = 0
    return_to_hotel_on_checkout: bool = True
    preferred_day_start: Minute = 510
    preferred_day_end: Minute = 1170
    optimize_for: Literal["balanced", "budget", "fastest"] = "balanced"
    cost_inputs: TripCostInputs | None = None

    @model_validator(mode="after")
    def check_selection(self):
        if self.preserve_selection_order and self.allow_exclusions:
            raise ValueError("An explicitly ordered selection must retain every stop")
        dates = [day.date for day in self.days]
        if dates != sorted(set(dates)) or not self.trip.departure_date <= dates[0] <= dates[-1] <= self.trip.return_date:
            raise ValueError("Available dates must be distinct, ordered and within the trip")
        ids = [s.attraction.place_id for s in self.selected]
        if len(ids) != len(set(ids)):
            raise ValueError("Each selected attraction must have a unique place ID")
        id_set = set(ids)
        unknown_mandated = [pid for pid in self.mandated_place_ids if pid not in id_set]
        if unknown_mandated:
            raise ValueError(
                "Mandated place IDs must be included in selected attractions: "
                + ", ".join(unknown_mandated)
            )
        for s in self.selected:
            if s.pinned_day is not None and s.pinned_day > len(self.days):
                raise ValueError(
                    f"Pinned day {s.pinned_day} for {s.attraction.place_id} exceeds available trip days ({len(self.days)})"
                )
        if self.preferred_day_start >= self.preferred_day_end:
            raise ValueError("Preferred day end must follow preferred day start")
        if isinstance(self.hotel, Point):
            self.hotel = HotelOrigin(
                latitude=self.hotel.latitude,
                longitude=self.hotel.longitude,
                provenance="user_provided",
            )
        if isinstance(self.hotel, HotelOrigin):
            if self.hotel.check_in_date is not None and not (
                self.trip.departure_date <= self.hotel.check_in_date <= self.trip.return_date
            ):
                raise ValueError("Hotel check-in date must fall within the trip dates")
            if self.hotel.check_out_date is not None and not (
                self.trip.departure_date <= self.hotel.check_out_date <= self.trip.return_date
            ):
                raise ValueError("Hotel check-out date must fall within the trip dates")
        return self


class ScheduledVisit(BaseModel):
    place_id: str
    name: str
    arrival: datetime  # Scheduled visit start, after any waiting.
    departure: datetime
    visit_minutes: int
    duration_estimated: bool


class OptimizedDay(BaseModel):
    day_number: int
    date: date
    visits: list[ScheduledVisit]
    legs: list[Route]
    travel_seconds: float
    distance_meters: int
    status: Literal["scheduled", "conditional"]
    warnings: list[str]


class OptimizationResult(BaseModel):
    status: Literal["optimized", "feasible", "conditional", "incomplete", "infeasible"]
    solver_status: str
    solver_optimality: SolverOptimality = "not_run"
    days: list[OptimizedDay] = Field(default_factory=list)
    excluded_place_ids: list[str] = Field(default_factory=list)
    missing_route_pairs: list[dict] = Field(default_factory=list)
    known_cost_paise: int | None = None
    budget_verified: bool = False
    objective_values: dict[str, float] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)

