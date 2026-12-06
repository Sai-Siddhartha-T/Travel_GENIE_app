"""LangGraph workflow assembly."""

from langgraph.graph import END, START, StateGraph

from app.workflows.nodes import (
    create_trip,
    finalize,
    plan_itinerary_node,
    research_attractions,
    retrieve_routes,
    review_itinerary,
    validate_itinerary_node,
    validate_requirements,
)
from app.workflows.state import TripWorkflowState


def _after_validation(state: TripWorkflowState) -> str:
    return "finalize" if state.get("workflow_status") == "failed" else "create_trip"


def _after_research(state: TripWorkflowState) -> str:
    return "finalize" if state.get("workflow_status") == "failed" else "retrieve_routes"


def _after_routes(state: TripWorkflowState) -> str:
    return "finalize" if state.get("workflow_status") in ("failed", "no_attractions") else "plan"


def _after_plan(state: TripWorkflowState) -> str:
    return "finalize" if state.get("workflow_status") in ("no_attractions", "failed") else "validate_itinerary"


def _after_itinerary_validation(state: TripWorkflowState) -> str:
    return "review" if state.get("workflow_status") == "awaiting_review" else "finalize"


def _after_review(state: TripWorkflowState) -> str:
    # A modification creates a new version and pauses for review again.
    return "review" if state.get("workflow_status") == "awaiting_review" else "finalize"


def build_graph(checkpointer):
    """Compile the authoritative trip workflow with durable checkpointing."""
    builder = StateGraph(TripWorkflowState)

    builder.add_node("validate_requirements", validate_requirements)
    builder.add_node("create_trip", create_trip)
    builder.add_node("research", research_attractions)
    builder.add_node("retrieve_routes", retrieve_routes)
    builder.add_node("plan", plan_itinerary_node)
    builder.add_node("validate_itinerary", validate_itinerary_node)
    builder.add_node("review", review_itinerary)
    builder.add_node("finalize", finalize)

    builder.add_edge(START, "validate_requirements")
    builder.add_conditional_edges(
        "validate_requirements",
        _after_validation,
        {"create_trip": "create_trip", "finalize": "finalize"},
    )
    builder.add_edge("create_trip", "research")
    builder.add_conditional_edges(
        "research", _after_research, {"retrieve_routes": "retrieve_routes", "finalize": "finalize"}
    )
    builder.add_conditional_edges(
        "retrieve_routes", _after_routes, {"plan": "plan", "finalize": "finalize"}
    )
    builder.add_conditional_edges(
        "plan", _after_plan, {"validate_itinerary": "validate_itinerary", "finalize": "finalize"}
    )
    builder.add_conditional_edges(
        "validate_itinerary",
        _after_itinerary_validation,
        {"review": "review", "finalize": "finalize"},
    )
    builder.add_conditional_edges(
        "review", _after_review, {"review": "review", "finalize": "finalize"}
    )
    builder.add_edge("finalize", END)

    return builder.compile(checkpointer=checkpointer)
