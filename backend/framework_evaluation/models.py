from __future__ import annotations

from datetime import time
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EvaluationScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: str
    category: str
    user_input: str
    travel_request: dict[str, Any] | None = None
    constraints: dict[str, Any] = Field(default_factory=dict)
    mcp_mode: Literal["normal", "unavailable", "timeout"] = "normal"
    live_eligible: bool = True
    mocked_output: str | None = None


class ProposedVisit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    place_id: str
    name: str
    day: int = Field(strict=True, ge=1)
    start_time: time | None = None
    duration_minutes: int | None = Field(default=None, strict=True, ge=1)
    estimated_cost: float | None = Field(default=None, ge=0, allow_inf_nan=False)


class ModelProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visits: list[ProposedVisit]
    estimated_total_cost: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    clarifying_questions: list[str] = Field(default_factory=list)


class HumanDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: UUID
    itinerary_version: int = Field(strict=True, ge=1)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["approve", "reject", "modify"]
    feedback: str = ""
    revision: ModelProposal | None = None

    @model_validator(mode="after")
    def validate_decision_payload(self) -> HumanDecision:
        if self.decision == "modify":
            if self.revision is None:
                raise ValueError("A modified proposal is required")
            if not self.feedback.strip():
                raise ValueError("Modification requires feedback")
        elif self.revision is not None:
            raise ValueError("Only modification decisions may include a revision")
        if self.decision == "reject" and not self.feedback.strip():
            raise ValueError("Rejection requires feedback")
        return self
