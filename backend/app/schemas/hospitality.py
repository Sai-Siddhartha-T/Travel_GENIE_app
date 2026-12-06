"""Normalized hotel and restaurant discovery, ranking, and persistence schemas (Milestone 7.6)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.attraction import Hours

CandidateLifecycleStatus = Literal[
    "discovered",
    "compared",
    "recommended",
    "selected",
    "rejected",
    "expired",
]

PriceBasis = Literal["per_night", "total_stay", "unknown"]
AvailabilityStatus = Literal["available", "unavailable", "unknown"]
PriceVerificationStatus = Literal["provider_reported", "estimated", "unavailable"]


class HotelCandidate(BaseModel):
    """Normalized hotel discovery result. Never represents a confirmed booking."""

    model_config = ConfigDict(str_strip_whitespace=True)

    hotel_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    address: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    rating: float | None = Field(default=None, ge=0, le=5)
    review_count: int | None = Field(default=None, ge=0)
    price_paise: int | None = Field(default=None, ge=0)
    currency: str | None = None
    price_basis: PriceBasis = "unknown"
    check_in_date: date | None = None
    check_out_date: date | None = None
    guests: int = Field(default=2, ge=1, le=50)
    rooms: int = Field(default=1, ge=1, le=20)
    amenities: list[str] = Field(default_factory=list)
    hotel_category: str | None = None
    image_url: str | None = None
    availability_status: AvailabilityStatus = "unknown"
    price_verification: PriceVerificationStatus = "unavailable"
    source: str = "serpapi_hotels"
    retrieved_at: datetime
    is_booking_confirmed: Literal[False] = False

    @model_validator(mode="after")
    def validate_coords(self) -> "HotelCandidate":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Hotel latitude and longitude must both be present or both omitted")
        return self


class HotelSearchCriteria(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    destination: str | None = None
    check_in_date: date | None = None
    check_out_date: date | None = None
    guests: int | None = Field(default=None, ge=1, le=50)
    rooms: int = Field(default=1, ge=1, le=20)
    max_nightly_price_inr: float | None = Field(default=None, gt=0)
    preferred_location: str | None = None
    near_place_id: str | None = None
    hotel_category: str | None = None
    required_amenities: list[str] = Field(default_factory=list)


class RankedHotel(BaseModel):
    candidate: HotelCandidate
    score: float
    comparable_nightly_paise: int | None = None
    comparable_total_stay_paise: int | None = None
    avg_distance_km: float | None = None
    estimated_travel_minutes: float | None = None
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    penalties: list[str] = Field(default_factory=list)
    explanation: str


class RestaurantCandidate(BaseModel):
    """Normalized restaurant discovery result."""

    model_config = ConfigDict(str_strip_whitespace=True)

    place_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    address: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    cuisine: str | None = None
    price_level: int | None = Field(default=None, ge=1, le=4)
    estimated_meal_paise: int | None = Field(default=None, ge=0)
    currency: str | None = None
    rating: float | None = Field(default=None, ge=0, le=5)
    review_count: int | None = Field(default=None, ge=0)
    opening_hours_status: Literal["verified", "not_verified", "unavailable"] = "unavailable"
    opening_hours: Hours | None = None
    vegetarian_supported: bool | None = None
    dietary_tags: list[str] = Field(default_factory=list)
    source: str = "serpapi_google_maps"
    retrieved_at: datetime


class RestaurantSearchCriteria(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    day: int | None = Field(default=None, ge=1, le=30)
    near_place_id: str | None = None
    radius_meters: float = Field(default=3000.0, gt=0, le=50000)
    cuisine: str | None = None
    max_price_level: int | None = Field(default=None, ge=1, le=4)
    vegetarian_only: bool = False
    dietary_constraints: list[str] = Field(default_factory=list)
    meal_window: Literal["breakfast", "lunch", "dinner"] | None = None


class RankedRestaurant(BaseModel):
    candidate: RestaurantCandidate
    score: float
    distance_km: float | None = None
    meal_window_compatible: bool | None = None
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    penalties: list[str] = Field(default_factory=list)
    explanation: str


class TripHospitalityCandidateOut(BaseModel):
    id: UUID
    trip_id: UUID
    workflow_id: UUID
    candidate_type: Literal["hotel", "restaurant"]
    external_id: str
    name: str
    status: CandidateLifecycleStatus
    payload: dict
    provenance: dict
    created_at: datetime
    updated_at: datetime
