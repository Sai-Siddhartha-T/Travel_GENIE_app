"""Authoritative LangGraph workflow state."""

from typing import TypedDict


class TripWorkflowState(TypedDict, total=False):
    """State owned by the LangGraph orchestrator.

    AutoGen team state never enters this structure; only validated, structured
    research output is written here.
    """

    workflow_id: str
    trip_id: str
    access_token_hash: str | None
    request: dict
    research: dict | None
    routes: list[dict] | None
    optimization_result: dict | None
    proposal: dict | None
    itinerary_version: int
    content_hash: str | None
    approval_status: str
    workflow_status: str
    final_itinerary: dict | None
    feedback: list[str]
    error: dict | None
    last_decision: dict | None
    thinking_level: str | None
    task_complexity: float | None
    task_type: str | None
    trip_mode: str | None
    destinations: list[dict] | None
    replan_context: dict | None
    locked_visits: list[dict] | None
    destination_coverage: dict | None
