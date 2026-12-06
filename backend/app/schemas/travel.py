from datetime import date
from typing import Literal, Self

from iso4217 import Currency
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.route import Point, TravelMode
from app.schemas.transport import TransportTimeline

ProvenanceStatus = Literal[
    "verified_provider",
    "user_provided",
    "estimated",
    "unknown",
    "mock_fixture",
]
BudgetCategory = Literal["admission", "transport", "hotel", "meals", "other"]
CostProvenance = Literal["confirmed", "quoted", "estimated", "unknown"]
BudgetConfidence = Literal["verified", "conditional", "unknown"]


class TripCostInputs(BaseModel):
    """Optional structured trip-level cost inputs supplied by caller/user."""

    model_config = ConfigDict(extra="forbid")

    transport_paise: int | None = Field(default=None, strict=True, ge=0, le=10**12)
    transport_provenance: CostProvenance = "unknown"
    hotel_paise: int | None = Field(default=None, strict=True, ge=0, le=10**12)
    hotel_provenance: CostProvenance = "unknown"
    meals_paise: int | None = Field(default=None, strict=True, ge=0, le=10**12)
    meals_provenance: CostProvenance = "unknown"
    other_paise: int | None = Field(default=None, strict=True, ge=0, le=10**12)
    other_provenance: CostProvenance = "unknown"


class HotelOrigin(BaseModel):
    """Structured optional hotel origin without inventing missing coordinates."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, max_length=255)
    hotel_ref: str | None = Field(default=None, max_length=255)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    address: str | None = Field(default=None, max_length=500)
    check_in_date: date | None = None
    check_out_date: date | None = None
    provenance: ProvenanceStatus = "user_provided"
    user_provided_location: str | None = Field(default=None, max_length=500)
    estimated_nightly_cost_paise: int | None = Field(default=None, ge=0)
    cost_provenance: CostProvenance = "unknown"

    @model_validator(mode="after")
    def validate_coordinates_and_dates(self) -> Self:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Hotel latitude and longitude must both be provided or both omitted")
        if self.check_in_date and self.check_out_date and self.check_out_date <= self.check_in_date:
            raise ValueError("Hotel check-out date must follow check-in date")
        return self

    @property
    def has_coordinates(self) -> bool:
        return self.latitude is not None and self.longitude is not None

    @property
    def point(self) -> Point | None:
        if not self.has_coordinates:
            return None
        return Point(latitude=self.latitude, longitude=self.longitude)


class TravelRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    origin: str = Field(min_length=2, max_length=255)
    destination: str = Field(min_length=2, max_length=255)
    departure_date: date
    return_date: date
    travellers: int = Field(strict=True, ge=1, le=50)
    interests: list[str] = Field(default_factory=list, max_length=50)
    budget: float = Field(strict=True, gt=0, allow_inf_nan=False)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    hotel: HotelOrigin | Point | None = None
    travel_mode: TravelMode = "DRIVE"
    cost_inputs: TripCostInputs | None = None
    transport_timeline: TransportTimeline | None = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        try:
            Currency(value)
        except ValueError:
            raise ValueError("Expected a recognized ISO 4217 currency code")
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.return_date <= self.departure_date:
            raise ValueError("Return date must be after departure date")
        if isinstance(self.hotel, Point):
            self.hotel = HotelOrigin(
                latitude=self.hotel.latitude,
                longitude=self.hotel.longitude,
                provenance="user_provided",
            )
        if isinstance(self.hotel, HotelOrigin):
            if self.hotel.check_in_date is not None and not (
                self.departure_date <= self.hotel.check_in_date <= self.return_date
            ):
                raise ValueError("Hotel check-in date must fall within the trip dates")
            if self.hotel.check_out_date is not None and not (
                self.departure_date <= self.hotel.check_out_date <= self.return_date
            ):
                raise ValueError("Hotel check-out date must fall within the trip dates")
        return self
