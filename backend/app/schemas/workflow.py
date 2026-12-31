"""API request/response schemas for trips, workflows and decisions."""

from datetime import date
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.modification import ItineraryModification
from app.schemas.travel import TravelRequest


class TripCreateRequest(TravelRequest):
    """Strict trip creation request."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class WorkflowSummary(BaseModel):
    workflow_id: UUID
    trip_id: UUID
    status: str
    workflow_status: str
    approval_status: str
    itinerary_version: int
    content_hash: str | None = None
    proposal: dict | None = None
    final_itinerary: dict | None = None
    human_feedback: list[str] = Field(default_factory=list)
    interrupted: bool = False
    next_nodes: list[str] = Field(default_factory=list)


class TripResponse(BaseModel):
    trip_id: UUID
    workflow_id: UUID
    status: str
    trip_mode: str = "city_to_city"
    origin: str | None = None
    destination: str
    departure_date: date
    return_date: date
    travellers: int
    budget: Decimal
    currency: str
    workflow: WorkflowSummary


class TripCreateResponse(BaseModel):
    """Asynchronous workflow creation response (202 Accepted)."""

    trip_id: UUID
    workflow_id: UUID
    status: str
    workflow_status: str
    approval_status: str
    itinerary_version: int
    content_hash: str | None = None
    proposal: dict | None = None
    # Returned exactly once. Store it client-side; only its SHA-256 is persisted.
    access_token: str


class ItineraryVersionSummary(BaseModel):
    version: int
    content_hash: str
    proposal: dict


class ItineraryResponse(BaseModel):
    workflow_id: UUID
    current_version: int
    content_hash: str | None = None
    proposal: dict | None = None
    versions: list[ItineraryVersionSummary] = Field(default_factory=list)


class DecisionRequest(BaseModel):
    """Human decision bound to a specific workflow, version and content hash."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    itinerary_version: int = Field(strict=True, gt=0)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["approve", "reject", "modify"]
    feedback: str = Field(default="", max_length=4000)
    modifications: list[ItineraryModification] | None = Field(
        default=None, min_length=1, max_length=10
    )
    idempotency_key: str | None = Field(
        default=None, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )

    @model_validator(mode="after")
    def validate_feedback(self) -> Self:
        if self.decision == "reject" and not self.feedback.strip():
            raise ValueError("Rejection requires feedback")
        if (
            self.decision == "modify"
            and not self.feedback.strip()
            and not self.modifications
        ):
            raise ValueError("Modification requires feedback or structured modifications")
        return self


class DecisionResponse(BaseModel):
    workflow_id: UUID
    status: str
    workflow_status: str
    approval_status: str
    itinerary_version: int
    content_hash: str | None = None
    interrupted: bool = False
    resume_status: Literal["pending", "resumed", "error"] = "resumed"


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ReadyResponse(BaseModel):
    status: Literal["ready"] = "ready"
    database: str
    checkpointer: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict | None = None
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
