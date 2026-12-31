"""Strict Pydantic input schemas for GENIE — CHITRAGUPT tools."""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.agents.specialists import SpecialistKind
from app.schemas.route import TravelMode

class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")


class CreateTripArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str = Field(min_length=2, max_length=120)
    destination: str = Field(min_length=2, max_length=120)
    departure_date: date
    return_date: date
    travellers: int = Field(default=1, ge=1, le=50)
    budget: float = Field(gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    interests: list[str] = Field(default_factory=lambda: ["Heritage", "Culture", "Food"])
    travel_mode: TravelMode = "DRIVE"


class TripIdArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    trip_id: UUID | None = None


class SearchDestinationsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str = Field(default="", max_length=120)


class SearchAttractionsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str = Field(min_length=2, max_length=120)
    interests: list[str] = Field(default_factory=list)


class SearchRestaurantsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str | None = Field(default=None, max_length=120)
    max_budget_per_day_inr: int | None = Field(default=None, ge=100)
    vegetarian_only: bool = False
    cuisine: str | None = Field(default=None, max_length=64)


class SearchTransportArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    departure_date: date | None = None
    passengers: int = Field(default=1, ge=1, le=50)
    max_price_inr: int | None = Field(default=None, ge=100)


class SearchCabsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    pickup_name: str = Field(min_length=2, max_length=160)
    drop_name: str = Field(min_length=2, max_length=160)
    category: str = Field(default="economy_sedan", max_length=40)


class CalculateRoutesArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin_lat: float = Field(ge=-90, le=90)
    origin_lng: float = Field(ge=-180, le=180)
    dest_lat: float = Field(ge=-90, le=90)
    dest_lng: float = Field(ge=-180, le=180)
    travel_mode: TravelMode = "DRIVE"


class SearchHotelsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    city: str | None = Field(default=None, max_length=120)
    max_nightly_inr: int | None = Field(default=None, ge=100)


class ModifyItineraryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    instruction: str = Field(min_length=3, max_length=400)


class SpecialistAnalysisArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    specialist_kind: SpecialistKind
    focus_note: str = Field(default="", max_length=240)


class PrepareBookingProposalArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    candidate_ref: str = Field(min_length=2, max_length=255)
    provider_name: str = Field(default="Travel-Genie Partner", max_length=120)
    booking_type: str = Field(default="hotel", max_length=40)
    total_amount_inr: int = Field(ge=1)
    summary: str = Field(default="Selected travel booking", max_length=300)


class ApproveItineraryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    feedback: str = Field(default="Approved via Chitragupt", max_length=400)


class AuthorizeBookingArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    proposal_id: UUID
    summary: str = Field(default="", max_length=300)


class InitiatePaymentArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    proposal_id: UUID
    amount_inr: int = Field(ge=1)


class SaveMemoryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    memory_type: str = Field(default="preference", max_length=40)
    memory_key: str = Field(min_length=2, max_length=120)
    content: str = Field(min_length=2, max_length=800)


class RecallMemoryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str = Field(default="", max_length=240)
    limit: int = Field(default=6, ge=1, le=20)


class CompareTransportArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    max_price_inr: int | None = Field(default=None, ge=100)


class NavigateArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    page: str = Field(min_length=1, max_length=64)
    day: int | None = Field(default=None, ge=1, le=30)


class UpdatePlanDraftArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120, description="Origin city name (e.g. Shimla)")
    destination: str | None = Field(default=None, max_length=120, description="Destination city name (e.g. Amritsar)")
    departure_date: date | None = Field(default=None, description="Departure date YYYY-MM-DD. NEVER guess or invent!")
    return_date: date | None = Field(default=None, description="Return date YYYY-MM-DD. NEVER guess or invent!")
    travellers: int | None = Field(default=None, ge=1, le=50)
    total_budget_inr: int | None = Field(default=None, ge=1000)
    travel_budget_inr: int | None = Field(default=None, ge=0)
    hotel_budget_inr: int | None = Field(default=None, ge=0)
    food_budget_inr: int | None = Field(default=None, ge=0)
    misc_budget_inr: int | None = Field(default=None, ge=0)
    intercity_mode: str | None = Field(default=None, description="FLIGHT, RAIL, BUS, or DRIVE")
    interests: list[str] | None = Field(default=None)
    day_places: list[str] | None = Field(default=None, description="Optional list of attraction names to distribute across days")
    constraints: list[str] | None = Field(
        default=None,
        description="Optional constraints e.g. middle_class_family, family_friendly, pure_veg, no_overnight_bus, relaxed_pace, breakfast_included, ac_train",
    )
    transport_strategy: str | None = Field(default=None, description="cost_efficient, fastest, or balanced")
    hotel_strategy: str | None = Field(default=None, description="best_rated, budget_friendly, or balanced")
    active_checkpoint: str | None = Field(default=None, description="cities, dates, travellers, travel_budget, hotel_budget, food_budget, misc_budget, places, or review")
    step: int | None = Field(default=None, ge=0, le=5, description="Optional target wizard step 0=Cities, 1=Dates, 2=Travellers, 3=Budget&Mode, 4=Places, 5=Review")


class SelectDiscoverCitiesArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str = Field(min_length=2, max_length=120, description="Origin city (e.g. Pune)")
    destination: str = Field(min_length=2, max_length=120, description="Destination city (e.g. Hyderabad)")
    auto_launch: bool = Field(default=True, description="Automatically click Launch Trip OS to enter Plan & Launch at Dates checkpoint")


class AutoFillPlacesArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    destination: str | None = Field(default=None, max_length=120)
    advance_to_review: bool = Field(default=True)


class JumpToCheckpointArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    checkpoint: str = Field(description="cities, dates, travellers, travel_budget, hotel_budget, food_budget, misc_budget, places, or review")


class PrepareOlaRideArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    drop_name: str = Field(min_length=2, max_length=200, description="Destination drop address/landmark for Ola ride")
    pickup_name: str | None = Field(default=None, max_length=200, description="Pickup address; defaults to user's hotel or city center")
    category: str = Field(default="economy_sedan", max_length=40, description="auto, micro, compact, economy_sedan, luxury_sedan, economy_suv, bike")
    when: str = Field(default="now", max_length=16, description="now or later")


class WorldKnowledgeArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str = Field(min_length=2, max_length=300, description="Any outside-world, travel, weather, visa, history, news, or general question")


class RouteInsightsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    day: int | None = Field(default=None, ge=1, le=30)


class FocusItineraryArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    day: int | None = Field(default=None, ge=1, le=30)
    place_name: str | None = Field(default=None, max_length=160)


class LaunchPlanArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    departure_date: date | None = Field(default=None, description="Required YYYY-MM-DD. NEVER invent if user did not specify!")
    return_date: date | None = Field(default=None, description="Required YYYY-MM-DD. NEVER invent if user did not specify!")
    travellers: int | None = Field(default=None, ge=1, le=50)
    total_budget_inr: int | None = Field(default=None, ge=1000)
    travel_budget_inr: int | None = Field(default=None, ge=0)
    hotel_budget_inr: int | None = Field(default=None, ge=0)
    food_budget_inr: int | None = Field(default=None, ge=0)
    misc_budget_inr: int | None = Field(default=None, ge=0)
    intercity_mode: str | None = Field(default=None, description="FLIGHT, RAIL, BUS, or DRIVE")
    interests: list[str] | None = Field(default=None)
    day_places: list[str] | None = Field(default=None)
    constraints: list[str] | None = Field(default=None)


