"""Structured itinerary modification contracts (Milestone 7.3)."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.optimization import Duration, Minute
from app.schemas.transport import TransportTimeline
from app.schemas.travel import HotelOrigin


class ItineraryModification(BaseModel):
    """A single validated itinerary modification request."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    operation: Literal[
        "add",
        "remove",
        "replace",
        "set_duration",
        "move_day",
        "update_preferences",
        "update_constraints",
        "set_hotel",
        "set_transport",
    ]
    place_id: str | None = None
    query: str | None = None
    replacement_place_id: str | None = None
    replacement_query: str | None = None
    day: int | None = Field(default=None, ge=1, le=30)
    visit_minutes: Duration | None = None
    preferred_start: Minute | None = None
    clear_preferred_start: bool = False
    priority: int | None = Field(default=None, ge=0, le=10)
    pin: bool | None = None

    # Scheduling constraint overrides (for update_constraints)
    max_daily_travel_minutes: Minute | None = None
    default_visit_minutes: Duration | None = None
    transition_buffer_minutes: Minute | None = None
    preferred_day_start: Minute | None = None
    preferred_day_end: Minute | None = None
    day_start: Minute | None = None
    day_end: Minute | None = None
    hotel: HotelOrigin | None = None
    transport_timeline: TransportTimeline | None = None

    @model_validator(mode="after")
    def validate_operation_fields(self) -> "ItineraryModification":
        op = self.operation
        if op == "set_hotel" and self.hotel is None:
            raise ValueError("Operation 'set_hotel' requires hotel")
        if op == "set_transport" and self.transport_timeline is None:
            raise ValueError("Operation 'set_transport' requires transport_timeline")
        if op == "add" and not (self.place_id or self.query):
            raise ValueError("Operation 'add' requires place_id or query")
        if op in ("remove", "set_duration", "move_day", "update_preferences", "replace"):
            if not self.place_id:
                raise ValueError(f"Operation '{op}' requires place_id")
        if op == "replace" and not (self.replacement_place_id or self.replacement_query):
            raise ValueError("Operation 'replace' requires replacement_place_id or replacement_query")
        if op == "set_duration" and self.visit_minutes is None:
            raise ValueError("Operation 'set_duration' requires visit_minutes")
        if op == "move_day" and self.day is None:
            raise ValueError("Operation 'move_day' requires day")
        if op == "update_constraints":
            has_any = any(
                val is not None
                for val in (
                    self.max_daily_travel_minutes,
                    self.default_visit_minutes,
                    self.transition_buffer_minutes,
                    self.preferred_day_start,
                    self.preferred_day_end,
                    self.day_start,
                    self.day_end,
                )
            )
            if not has_any:
                raise ValueError(
                    "Operation 'update_constraints' requires at least one constraint field"
                )
            if (
                self.preferred_day_start is not None
                and self.preferred_day_end is not None
                and self.preferred_day_start >= self.preferred_day_end
            ):
                raise ValueError("preferred_day_end must follow preferred_day_start")
            if (
                self.day_start is not None
                and self.day_end is not None
                and self.day_start >= self.day_end
            ):
                raise ValueError("day_end must follow day_start")
        return self


class ItineraryModificationBatch(BaseModel):
    """A sequence of structured modifications applied together before CP-SAT."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    operations: list[ItineraryModification] = Field(min_length=1, max_length=10)
