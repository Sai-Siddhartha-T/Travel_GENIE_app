"""Pydantic schemas for Within-City, Multi-Destination, Progress, Replanning & 50 Destinations."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

TripModeLiteral = Literal["within_city", "multi_destination", "city_to_city"]
ProgressStatus = Literal[
    "NOT_STARTED",
    "IN_PROGRESS",
    "COMPLETED",
    "SKIPPED",
    "CANCELLED",
    "RESCHEDULED",
]
ReplanScope = Literal[
    "remaining_days",
    "selected_day",
    "remaining_destinations",
    "extend_trip",
    "shorten_trip",
    "restore_version",
]


class WithinCityTripCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    destination: str = Field(min_length=2, max_length=120)
    departure_date: date
    return_date: date
    travellers: int = Field(default=1, ge=1, le=50)
    budget: float = Field(gt=0)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    interests: list[str] = Field(default_factory=lambda: ["Heritage", "Food", "Culture"])
    local_transport_preference: str = Field(default="DRIVE", max_length=32)
    pinned_places: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _dates_valid(self) -> "WithinCityTripCreateRequest":
        if self.return_date < self.departure_date:
            raise ValueError("End date must be on or after start date")
        return self


class DestinationStopInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    destination: str = Field(min_length=2, max_length=120)
    stay_days: int = Field(default=2, ge=1, le=14)
    transport_mode_in: str | None = Field(default=None, max_length=32)
    allocated_budget: float | None = Field(default=None, ge=0)
    pinned_places: list[str] = Field(default_factory=list, max_length=15)


class MultiDestinationTripCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    destinations: list[DestinationStopInput] = Field(min_length=2, max_length=25)
    start_date: date
    travellers: int = Field(default=1, ge=1, le=50)
    total_budget: float = Field(gt=0)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    interests: list[str] = Field(default_factory=lambda: ["Heritage", "Nature", "Food"])
    allow_reordering: bool = False


class UpdateDestinationsRequest(BaseModel):
    destinations: list[DestinationStopInput] = Field(min_length=1, max_length=25)
    start_date: date | None = None
    total_budget: float | None = Field(default=None, gt=0)
    preserve_pinned: bool = True
    regenerate_segment_index: int | None = None


class ActivityProgressUpdateRequest(BaseModel):
    status: ProgressStatus
    day: int = Field(ge=1, le=60)
    place_name: str = Field(default="", max_length=255)
    is_pinned: bool | None = None
    notes: str | None = Field(default=None, max_length=500)


class TripProgressUpdateRequest(BaseModel):
    status: ProgressStatus | None = None
    current_day: int | None = Field(default=None, ge=1, le=60)
    current_destination_id: str | None = None
    last_known_lat: float | None = Field(default=None, ge=-90, le=90)
    last_known_lng: float | None = Field(default=None, ge=-180, le=180)


class ReplanPreviewRequest(BaseModel):
    scope: ReplanScope = "remaining_days"
    instruction: str = Field(min_length=2, max_length=1000)
    target_day: int | None = Field(default=None, ge=1, le=60)
    remaining_budget_inr: float | None = Field(default=None, gt=0)
    new_interests: list[str] | None = None
    extend_or_shorten_days: int | None = Field(default=None, ge=-14, le=14)
    skip_destination: str | None = None
    new_destination: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)


class RestoreVersionRequest(BaseModel):
    reason: str = Field(default="Restored earlier approved plan", max_length=300)


class DestinationParitySummary(BaseModel):
    valid: bool
    count: int
    original_twenty_count: int
    new_destinations_count: int
    errors: list[str]
    providers: dict[str, Any]
    coverage_counts: dict[str, int] = Field(default_factory=dict)
    destinations: list[dict[str, Any]]
    updated_at: datetime | None = None
