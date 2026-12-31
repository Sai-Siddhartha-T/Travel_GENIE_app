"""LangChain-Core StructuredTool Wrappers for Travel-Genie Planning & Replanning.

Provides Pydantic-typed ``langchain_core.tools.StructuredTool`` definitions that
reuse the centralized 50-destination registry, MCP discovery, AutoGen specialists,
and deterministic backend services so LangGraph workflows and AI agents share a
single authoritative tool layer.
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.data.destinations import (
    FIFTY_DESTINATIONS,
    estimate_leg_transport,
    resolve_destination,
    serialize_destination,
    validate_destination_registry,
)


class LookupDestinationArgs(BaseModel):
    query: str = Field(description="Indian destination name, alias, or airport code (50 supported destinations).")


class EstimateLegArgs(BaseModel):
    origin: str = Field(description="Starting destination name or alias.")
    destination: str = Field(description="Next destination name or alias.")


class ValidateJourneyArgs(BaseModel):
    destinations: list[str] = Field(min_length=2, description="Ordered destination names or aliases.")


def _validate_journey_fn(destinations: list[str]) -> dict[str, Any]:
    resolved = []
    missing = []
    for raw in destinations:
        sp = resolve_destination(raw)
        if sp is None:
            missing.append(raw)
        else:
            resolved.append(sp)
    legs = []
    for i in range(1, len(resolved)):
        legs.append(estimate_leg_transport(resolved[i - 1], resolved[i]))
    return {
        "valid": len(missing) == 0 and len(resolved) >= 2,
        "missing_destinations": missing,
        "route_label": " → ".join(r.name for r in resolved),
        "legs": legs,
    }


def _lookup_destination_fn(query: str) -> dict[str, Any]:
    spec = resolve_destination(query)
    if spec is None:
        return {"found": False, "query": query, "supported_count": len(FIFTY_DESTINATIONS)}
    return {"found": True, **serialize_destination(spec)}


def _estimate_leg_fn(origin: str, destination: str) -> dict[str, Any]:
    s1 = resolve_destination(origin)
    s2 = resolve_destination(destination)
    if s1 is None or s2 is None:
        return {"found": False, "origin": origin, "destination": destination}
    return {"found": True, **estimate_leg_transport(s1, s2)}


def _registry_status_fn() -> dict[str, Any]:
    return validate_destination_registry()


def get_langchain_planning_tools() -> list[StructuredTool]:
    """Return authoritative LangChain-Core StructuredTools for LangGraph & agents."""
    return [
        StructuredTool.from_function(
            func=_lookup_destination_fn,
            name="lookup_indian_destination",
            description="Look up metadata, GPS coordinates, landmarks, and planning radius for any of the 50 supported Indian destinations.",
            args_schema=LookupDestinationArgs,
        ),
        StructuredTool.from_function(
            func=_estimate_leg_fn,
            name="estimate_intercity_leg",
            description="Estimate distance, travel duration, and suggested transport mode between two consecutive Indian destinations.",
            args_schema=EstimateLegArgs,
        ),
        StructuredTool.from_function(
            func=_registry_status_fn,
            name="check_destination_registry_parity",
            description="Validate all 50 registered Indian destinations for coordinates, aliases, and landmark completeness.",
        ),
        StructuredTool.from_function(
            func=_validate_journey_fn,
            name="validate_sequential_journey",
            description="Validate an ordered multi-city journey and compute consecutive N-1 -> N intercity legs.",
            args_schema=ValidateJourneyArgs,
        ),
    ]
