"""Itinerary proposal schemas (deterministic, provider-agnostic)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.travel import (
    BudgetCategory,
    BudgetConfidence,
    CostProvenance,
    HotelOrigin,
    TravelRequest,
)

BudgetFit = Literal["within_budget", "over_budget", "unknown"]
OpeningHoursStatus = Literal["verified", "not_verified", "unavailable"]


class BudgetLineItem(BaseModel):
    """Single categorized cost line item with explicit provenance."""

    model_config = ConfigDict(extra="forbid")

    category: BudgetCategory
    amount_paise: int | None = Field(default=None, ge=0)
    provenance: CostProvenance = "unknown"
    note: str | None = None


class BudgetBreakdown(BaseModel):
    """Honest trip budget breakdown distinguishing confirmed, estimated, and unknown costs."""

    model_config = ConfigDict(extra="forbid")

    total_budget_paise: int = Field(ge=0)
    currency: Literal["INR"] = "INR"
    items: list[BudgetLineItem]
    known_subtotal_paise: int = Field(ge=0)
    estimated_subtotal_paise: int = Field(ge=0)
    total_accounted_paise: int = Field(ge=0)
    unknown_categories: list[BudgetCategory]
    budget_remaining_paise: int | None = None
    remaining_after_known_paise: int
    budget_confidence: BudgetConfidence
    budget_fit: BudgetFit
    warnings: list[str] = Field(default_factory=list)


class PlannedVisit(BaseModel):
    """A single planned attraction visit inside an itinerary version."""

    model_config = ConfigDict(extra="forbid")

    day: int = Field(strict=True, ge=1)
    date: date
    place_id: str
    name: str
    latitude: float
    longitude: float
    category: str
    opening_hours_status: OpeningHoursStatus
    source: str
    estimated_cost: Decimal | None = None
    arrival: datetime | None = None
    departure: datetime | None = None
    visit_minutes: int | None = None
    duration_estimated: bool = False


class ItineraryProposal(BaseModel):
    """Immutable itinerary proposal content for one version."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: UUID
    itinerary_version: int = Field(strict=True, ge=1)
    request: TravelRequest
    visits: list[PlannedVisit] = Field(min_length=1)
    estimated_total_cost: Decimal | None = None
    budget_fit: BudgetFit = "unknown"
    assumptions: list[str] = Field(default_factory=list)
    is_mock_data: bool = True
    solver_status: str | None = None
    objective_values: dict[str, float] = Field(default_factory=dict)
    routes: list[dict] = Field(default_factory=list)
    optimization_request: dict | None = None
    optimization_warnings: list[str] = Field(default_factory=list)
    infeasibility_reason: str | None = None
    budget_breakdown: BudgetBreakdown | None = None
    budget_confidence: BudgetConfidence = "unknown"
    hotel_origin: HotelOrigin | None = None
    solver_optimality: Literal["optimal", "feasible", "infeasible", "incomplete", "not_run"] | None = None
    schedule_status: Literal["verified", "conditional"] | None = None
