"""Pydantic v2 schemas for trip-scoped conversation API."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

MessageRole = Literal["user", "assistant"]
MessageType = Literal["text", "clarification", "action_suggestion"]
MessageStatus = Literal["accepted", "processing", "completed", "failed"]

IntentCategory = Literal[
    "trip_information",
    "destination_information",
    "attraction_information",
    "itinerary_question",
    "budget_question",
    "schedule_question",
    "trip_modification_request",
    "workflow_status",
    "clarification_required",
    "unsupported_request",
]

ActionKind = Literal[
    "add_attraction",
    "remove_attraction",
    "change_preferences",
    "adjust_budget",
    "reoptimize",
]


class ActionRequest(BaseModel):
    action: ActionKind
    parameters: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    missing_parameters: list[str] = Field(default_factory=list)


class IntentClassification(BaseModel):
    intent: IntentCategory
    confidence: float = Field(ge=0.0, le=1.0)
    action_request: ActionRequest | None = None


class TripContextSummary(BaseModel):
    trip_id: UUID
    origin: str
    destination: str
    departure_date: str
    return_date: str
    travellers: int
    budget: float
    currency: str
    workflow_status: str
    approval_status: str
    itinerary_version: int
    visits_count: int = 0
    visit_names: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    budget_fit: str = "unknown"
    is_mock_data: bool = True


class ConversationMessageCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=4000)
    message_type: MessageType = "text"
    idempotency_key: str | None = Field(
        default=None, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def require_non_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot be empty or whitespace-only")
        return value


class ConversationMessageOut(BaseModel):
    id: UUID
    conversation_id: UUID
    role: MessageRole
    content: str
    message_type: MessageType
    status: MessageStatus
    sequence_number: int
    metadata: dict = Field(default_factory=dict)
    created_at: datetime


class ConversationMessageCreateResponse(BaseModel):
    message_id: UUID
    conversation_id: UUID
    trip_id: UUID
    status: MessageStatus
    sequence_number: int
    created_at: datetime
    assistant_message_id: UUID | None = None


class ConversationResponse(BaseModel):
    conversation_id: UUID | None = None
    trip_id: UUID
    status: str = "active"
    total_messages: int = 0
    limit: int = 50
    offset: int = 0
    messages: list[ConversationMessageOut] = Field(default_factory=list)
    last_message_at: datetime | None = None


PendingModificationStatus = Literal[
    "pending",
    "confirmed",
    "cancelled",
    "stale",
    "expired",
    "executed",
    "failed",
]


class PendingModificationOut(BaseModel):
    id: UUID
    conversation_id: UUID
    workflow_id: UUID
    trip_id: UUID
    operations: list[dict]
    proposal_summary: str
    itinerary_version: int
    content_hash: str
    status: PendingModificationStatus
    created_at: datetime
    expires_at: datetime
    confirmed_at: datetime | None = None
    executed_at: datetime | None = None
    result_itinerary_version: int | None = None
    result_content_hash: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class PendingModificationConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    itinerary_version: int | None = Field(default=None, strict=True, gt=0)
    content_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
