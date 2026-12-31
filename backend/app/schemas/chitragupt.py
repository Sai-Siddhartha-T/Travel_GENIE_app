"""Pydantic schemas for GENIE — CHITRAGUPT real-time voice OS."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChitraguptSessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_id: UUID | None = None
    language_code: str = Field(default="en", min_length=2, max_length=16)
    current_page: str = Field(default="/", max_length=255)
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    preferred_voice: str | None = Field(default=None, max_length=64)
    screen_state: dict[str, Any] | None = None


class ChitraguptSessionCreateResponse(BaseModel):
    session_id: UUID
    interaction_id: str | None = None
    client_token: str | None = None
    expires_at: datetime | None = None
    model: str
    voice: str
    language_code: str
    session_access_token: str
    tools_count: int
    live_supported: bool
    degraded_reason: str | None = None
    thinking_level: str = "low"
    task_type: str = "live_voice_session"
    trip_id: UUID | None = None
    conversation_id: UUID | None = None


class ChitraguptToolExecuteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: UUID
    tool_call_id: str = Field(min_length=1, max_length=128)
    tool_name: str = Field(min_length=1, max_length=80)
    arguments: dict[str, Any] = Field(default_factory=dict)
    trip_id: UUID | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)
    screen_state: dict[str, Any] | None = None


class ChitraguptUIAction(BaseModel):
    type: Literal[
        "none",
        "navigate",
        "invalidate_queries",
        "open_confirmation",
        "highlight_day",
        "highlight_place",
        "bind_trip",
        "update_plan_draft",
        "select_discover_cities",
        "trigger_auto_fill_places",
        "download_plan",
        "set_ola_ride",
        "open_ola_url",
        "set_planning_mode",
        "set_multi_city_stops",
        "set_language",
        "select_ui_option",
        "patch_screen_form",
        "trigger_ui_control",
    ] = "none"
    path: str | None = None
    query_keys: list[str] = Field(default_factory=list)
    trip_id: str | None = None
    trip_access_token: str | None = None
    day: int | None = None
    place_id: str | None = None
    origin: str | None = None
    destination: str | None = None
    auto_launch: bool = True
    plan_draft: dict[str, Any] | None = None
    ola_ride: dict[str, Any] | None = None
    payload: dict[str, Any] | None = None
    expected_screen_state: dict[str, Any] | None = None


class ChitraguptToolExecuteResponse(BaseModel):
    audit_id: UUID
    tool_call_id: str
    tool_name: str
    status: Literal["succeeded", "failed", "awaiting_confirmation", "blocked"]
    requires_confirmation: bool = False
    confirmation_prompt: str | None = None
    confirmation_summary: dict[str, Any] | None = None
    confirmation_token: str | None = None
    ui_action: ChitraguptUIAction = Field(default_factory=ChitraguptUIAction)
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class ChitraguptConfirmationActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: UUID
    audit_id: UUID
    confirmation_token: str = Field(min_length=8, max_length=256)
    action: Literal["confirm", "cancel"]
    trip_id: UUID | None = None


class ChitraguptTranscriptSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: UUID
    trip_id: UUID
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)
    source: Literal["voice", "text"] = "voice"
    language_code: str | None = Field(default="en", max_length=16)
    idempotency_key: str = Field(min_length=1, max_length=128)


class ChitraguptAuditItemOut(BaseModel):
    id: UUID
    tool_name: str
    tool_call_id: str
    requires_confirmation: bool
    confirmation_status: str
    execution_status: str
    result_summary: str | None = None
    error_code: str | None = None
    duration_ms: int | None = None
    created_at: datetime


class ChitraguptCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None
    trip_id: UUID | None = None
    current_page: str = Field(default="/", max_length=255)
    language_code: str = Field(default="en", min_length=2, max_length=16)
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    source: Literal["text", "voice"] = "text"
    screen_state: dict[str, Any] | None = None


class ChitraguptExecutedToolItem(BaseModel):
    audit_id: UUID
    tool_name: str
    status: str
    summary: str
    result: dict[str, Any] = Field(default_factory=dict)


class ChitraguptCommandResponse(BaseModel):
    session_id: UUID
    session_access_token: str
    reply: str
    engine: Literal["gemini_agentic", "fallback_planner"]
    brain_provider: str | None = None
    emotion: dict[str, Any]
    thinking: dict[str, Any] | None = None
    recalled_memories_count: int
    saved_memory_keys: list[str] = Field(default_factory=list)
    executed_tools: list[ChitraguptExecutedToolItem] = Field(default_factory=list)
    ui_actions: list[ChitraguptUIAction] = Field(default_factory=list)
    pending_confirmation: dict[str, Any] | None = None
    plan_draft: dict[str, Any] | None = None
    trip_id: UUID | None = None
    screen_state_summary: dict[str, Any] | None = None


class ChitraguptMemoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    memory_type: str = Field(default="preference", min_length=2, max_length=40)
    memory_key: str = Field(min_length=2, max_length=120)
    content: str = Field(min_length=2, max_length=800)
    trip_id: UUID | None = None

