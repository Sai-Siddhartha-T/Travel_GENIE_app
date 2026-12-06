"""Typed intercity transport domain contracts (Milestone 7.7)."""

from datetime import date, datetime
from typing import Annotated, Literal, Union
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.schemas.route import Point

TransportMode = Literal["flight", "train", "bus"]
TransportVerificationStatus = Literal["provider_reported", "estimated", "unavailable"]
TransportAvailabilityStatus = Literal["available", "unavailable", "unknown"]
DeparturePreference = Literal["any", "morning", "afternoon", "evening", "overnight"]
TransportLifecycleStatus = Literal[
    "discovered",
    "compared",
    "recommended",
    "selected",
    "rejected",
    "expired",
]


class FlightLayover(BaseModel):
    airport_code: str = Field(min_length=2, max_length=16)
    duration_minutes: int = Field(ge=0)


class FlightCandidate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    candidate_id: str = Field(min_length=1, max_length=255)
    mode: Literal["flight"] = "flight"
    provider: str = Field(min_length=1, max_length=64)
    airline: str = Field(min_length=1, max_length=128)
    flight_number: str = Field(min_length=1, max_length=64)
    departure_airport: str = Field(min_length=2, max_length=64)
    arrival_airport: str = Field(min_length=2, max_length=64)
    departure_time: AwareDatetime
    arrival_time: AwareDatetime
    duration_minutes: int = Field(gt=0)
    stops: int = Field(default=0, ge=0)
    layovers: list[FlightLayover] = Field(default_factory=list)
    fare_paise: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    baggage_info: str | None = None
    availability_status: TransportAvailabilityStatus = "unknown"
    price_verification: TransportVerificationStatus = "unavailable"
    source: str = Field(min_length=1, max_length=64)
    retrieved_at: AwareDatetime
    is_booking_confirmed: Literal[False] = False

    @model_validator(mode="after")
    def validate_times_and_fare(self) -> "FlightCandidate":
        if self.arrival_time <= self.departure_time:
            raise ValueError("Flight arrival_time must follow departure_time")
        if self.fare_paise is not None and not self.currency:
            raise ValueError("currency is required when fare_paise is provided")
        return self


class TrainCandidate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    candidate_id: str = Field(min_length=1, max_length=255)
    mode: Literal["train"] = "train"
    provider: str = Field(min_length=1, max_length=64)
    train_number: str = Field(min_length=1, max_length=32)
    train_name: str = Field(min_length=1, max_length=128)
    departure_station: str = Field(min_length=2, max_length=128)
    arrival_station: str = Field(min_length=2, max_length=128)
    departure_time: AwareDatetime
    arrival_time: AwareDatetime
    duration_minutes: int = Field(gt=0)
    available_classes: list[str] = Field(default_factory=list)
    fare_paise: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    availability_status: TransportAvailabilityStatus = "unknown"
    price_verification: TransportVerificationStatus = "unavailable"
    source: str = Field(min_length=1, max_length=64)
    retrieved_at: AwareDatetime
    is_booking_confirmed: Literal[False] = False

    @model_validator(mode="after")
    def validate_times_and_fare(self) -> "TrainCandidate":
        if self.arrival_time <= self.departure_time:
            raise ValueError("Train arrival_time must follow departure_time")
        if self.fare_paise is not None and not self.currency:
            raise ValueError("currency is required when fare_paise is provided")
        return self


class BusCandidate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    candidate_id: str = Field(min_length=1, max_length=255)
    mode: Literal["bus"] = "bus"
    provider: str = Field(min_length=1, max_length=64)
    operator: str = Field(min_length=1, max_length=128)
    service_id: str = Field(min_length=1, max_length=64)
    departure_terminal: str = Field(min_length=2, max_length=128)
    arrival_terminal: str = Field(min_length=2, max_length=128)
    departure_time: AwareDatetime
    arrival_time: AwareDatetime
    duration_minutes: int = Field(gt=0)
    seat_class: str | None = None
    fare_paise: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    availability_status: TransportAvailabilityStatus = "unknown"
    price_verification: TransportVerificationStatus = "unavailable"
    source: str = Field(min_length=1, max_length=64)
    retrieved_at: AwareDatetime
    is_booking_confirmed: Literal[False] = False

    @model_validator(mode="after")
    def validate_times_and_fare(self) -> "BusCandidate":
        if self.arrival_time <= self.departure_time:
            raise ValueError("Bus arrival_time must follow departure_time")
        if self.fare_paise is not None and not self.currency:
            raise ValueError("currency is required when fare_paise is provided")
        return self


TransportCandidate = Annotated[
    Union[FlightCandidate, TrainCandidate, BusCandidate],
    Field(discriminator="mode"),
]


class TransportSearchCriteria(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    origin: str | None = None
    destination: str | None = None
    travel_date: date | None = None
    passengers: int | None = Field(default=None, ge=1, le=50)
    modes: list[TransportMode] = Field(default_factory=lambda: ["flight", "train", "bus"])
    max_fare_inr: float | None = Field(default=None, gt=0)
    departure_preference: DeparturePreference = "any"
    direct_only: bool = False


class CategorySearchStatus(BaseModel):
    mode: TransportMode
    status: Literal["ok", "no_results", "provider_unavailable", "provider_error", "unimplemented"]
    provider: str | None = None
    error_code: str | None = None
    message: str | None = None


class RankedTransportOption(BaseModel):
    candidate: TransportCandidate
    score: float
    total_fare_paise: int | None = None
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    penalties: list[str] = Field(default_factory=list)
    explanation: str


class TransportSearchResponse(BaseModel):
    origin: str
    destination: str
    travel_date: date
    passengers: int
    category_statuses: list[CategorySearchStatus]
    ranked_options: list[RankedTransportOption]


class TransferLegSummary(BaseModel):
    origin_label: str
    destination_label: str
    distance_meters: int | None = None
    duration_seconds: float | None = None
    route_status: str
    source: str | None = None


class TransferEstimate(BaseModel):
    status: Literal["complete", "incomplete"]
    terminal_name: str
    legs: list[TransferLegSummary] = Field(default_factory=list)
    total_duration_minutes: float | None = None
    total_distance_meters: int | None = None
    reason: str | None = None


class TripTransportCandidateOut(BaseModel):
    id: UUID
    trip_id: UUID
    workflow_id: UUID
    mode: TransportMode
    external_id: str
    status: TransportLifecycleStatus
    payload: dict
    transfer_estimate: dict | None = None
    provenance: dict
    created_at: datetime
    updated_at: datetime


class TransportLegConstraint(BaseModel):
    """Authoritative timezone-aware intercity journey leg."""

    model_config = ConfigDict(str_strip_whitespace=True)

    selected_candidate_id: UUID | None = None
    mode: TransportMode
    departure_location: str = Field(min_length=1, max_length=255)
    arrival_location: str = Field(min_length=1, max_length=255)
    departure_time: AwareDatetime
    arrival_time: AwareDatetime
    departure_timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    arrival_timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    departure_terminal_name: str | None = None
    arrival_terminal_name: str | None = None
    departure_terminal_coords: Point | None = None
    arrival_terminal_coords: Point | None = None
    passengers: int = Field(default=1, ge=1, le=50)
    fare_paise: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    price_verification: TransportVerificationStatus = "unavailable"
    source: str = Field(default="unknown", min_length=1, max_length=64)
    retrieved_at: AwareDatetime

    @model_validator(mode="after")
    def check_times(self) -> "TransportLegConstraint":
        if self.arrival_time <= self.departure_time:
            raise ValueError("Transport leg arrival_time must follow departure_time")
        return self


class TransportTimeline(BaseModel):
    """Authoritative selected intercity transport constraints for a trip."""

    model_config = ConfigDict(str_strip_whitespace=True)

    outbound: TransportLegConstraint
    return_leg: TransportLegConstraint | None = None
    transfer_duration_minutes: int | None = Field(default=None, ge=0)
    return_transfer_duration_minutes: int | None = Field(default=None, ge=0)
    transfer_cost_paise: int | None = Field(default=None, ge=0)
    transfer_cost_provenance: Literal["confirmed", "quoted", "estimated", "unknown"] = "unknown"
    arrival_buffer_minutes: int = Field(default=30, ge=0, le=360)
    departure_buffer_minutes: int = Field(default=90, ge=0, le=360)
