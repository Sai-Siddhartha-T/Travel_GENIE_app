import hashlib
import json
from datetime import date, timedelta
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, Field, model_validator
from typing import Self

from app.schemas.attraction import AttractionSearchResult
from app.schemas.travel import TravelRequest


class Visit(BaseModel):
    date: date
    place_id: str


class State(BaseModel):
    workflow_id: UUID
    travel_request: dict
    extracted_requirements: TravelRequest
    discovered_attractions: AttractionSearchResult
    proposed_itinerary: list[Visit]
    itinerary_version: int = 1
    approval_status: Literal["pending", "approved", "rejected"] = "pending"
    human_feedback: list[str] = Field(default_factory=list)
    final_itinerary: list[Visit] | None = None
    workflow_status: Literal["awaiting_review", "completed", "rejected", "no_attractions"]

    @property
    def content_hash(self) -> str:
        content = self.model_dump(mode="json", include={
            "extracted_requirements", "discovered_attractions", "proposed_itinerary"
        })
        return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


class Decision(BaseModel):
    workflow_id: UUID
    itinerary_version: int = Field(strict=True, gt=0)
    content_hash: str = Field(pattern="^[a-f0-9]{64}$")
    decision: Literal["approve", "reject", "modify"]
    feedback: str = ""

    @model_validator(mode="after")
    def validate_feedback(self) -> Self:
        if self.decision != "approve" and not self.feedback.strip():
            raise ValueError("Rejection and modification require feedback")
        return self

    def check(self, state: State) -> None:
        if (state.workflow_status != "awaiting_review" or self.workflow_id != state.workflow_id
            or self.itinerary_version != state.itinerary_version or self.content_hash != state.content_hash):
            raise ValueError("Decision does not match the current pending itinerary")


class Planner(Protocol):
    def plan(self, trip: TravelRequest, ids: list[str]) -> list[Visit]: ...


class DeterministicPlanner:
    def plan(self, trip: TravelRequest, ids: list[str]) -> list[Visit]:
        days = (trip.return_date - trip.departure_date).days + 1
        return [Visit(date=trip.departure_date + timedelta(days=index * days // len(ids)), place_id=pid)
                for index, pid in enumerate(ids)]
