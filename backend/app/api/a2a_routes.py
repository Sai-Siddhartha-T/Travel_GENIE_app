"""A2A (Agent-to-Agent Protocol) interoperability endpoints.

Exposes:
- GET  /.well-known/agent.json : Standards-compliant AgentCard for Travel-Genie (CHITRAGUPT).
- POST /api/a2a/tasks          : Policy-gated read-only/proposal task handler.

Consequential write/financial/HITL operations are strictly DENIED via A2A.
"""

from __future__ import annotations

import hmac
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.errors import AppError
from app.core.config import settings
from app.core.observability import traced_span
from app.data.destinations import (
    FIFTY_DESTINATIONS,
    estimate_leg_transport,
    resolve_destination,
    serialize_destination,
)
from app.services.tool_policy import authorize_tool_call

a2a_router = APIRouter(tags=["a2a"])


class A2ATaskRequest(BaseModel):
    task_id: str | None = None
    skill: str = Field(min_length=1, max_length=100)
    input: dict[str, Any] = Field(default_factory=dict)


def _require_a2a_access(request: Request) -> None:
    if not settings.a2a_enabled:
        raise AppError("a2a_disabled", "A2A endpoint is disabled.", 503)
    expected = (
        settings.a2a_api_key.get_secret_value().strip()
        if settings.a2a_api_key
        else ""
    )
    is_prod = settings.environment.strip().lower() in ("production", "prod")
    if is_prod and not expected:
        raise AppError("a2a_unconfigured", "A2A_API_KEY must be configured in production.", 503)
    if expected:
        provided = (request.headers.get("X-A2A-API-Key") or "").strip()
        if not provided or not hmac.compare_digest(provided, expected):
            raise AppError("a2a_unauthorized", "Valid X-A2A-API-Key required.", 401)


@a2a_router.get("/.well-known/agent.json")
async def get_agent_card() -> dict[str, Any]:
    """Return the A2A AgentCard describing Travel-Genie's interoperable read-only skills."""
    return {
        "name": "Travel-Genie (CHITRAGUPT)",
        "description": "India-focused agentic travel OS exposing read-only discovery, route estimates, and destination intelligence via A2A. All booking/payment/mutation actions remain HITL-gated.",
        "version": "1.0.0",
        "protocolVersion": "1.4.0",
        "url": "/api/a2a/tasks",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        },
        "authentication": {
            "schemes": ["apiKey"],
            "header": "X-A2A-API-Key",
            "required_in_production": True,
        },
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {
                "id": "search_destinations",
                "name": "Discover Indian Destinations",
                "description": "List or filter all 50 canonical Indian destinations.",
                "tags": ["travel", "india", "discovery"],
                "risk_tier": "read",
            },
            {
                "id": "estimate_multi_city_route",
                "name": "Estimate Sequential Multi-City Route",
                "description": "Compute distance, duration, and reference transport legs for N-1 -> N stops.",
                "tags": ["routing", "multi-city", "estimates"],
                "risk_tier": "read",
            },
            {
                "id": "lookup_destination",
                "name": "Lookup Single Destination",
                "description": "Resolve canonical city metadata, airport code, categories, and famous landmarks.",
                "tags": ["destination", "landmarks"],
                "risk_tier": "read",
            },
        ],
    }


@a2a_router.post("/api/a2a/tasks")
async def execute_a2a_task(payload: A2ATaskRequest, request: Request) -> dict[str, Any]:
    """Execute an authorized read-only A2A skill; strictly blocks write/financial tools."""
    _require_a2a_access(request)
    task_id = payload.task_id or f"a2a-{uuid4().hex[:12]}"
    skill = payload.skill.strip()

    # Map A2A skill names onto canonical ToolPolicy evaluation (fail closed!).
    _ALLOWED_A2A_SKILLS = {"search_destinations", "estimate_multi_city_route", "lookup_destination"}
    if skill not in _ALLOWED_A2A_SKILLS:
        _, reason, policy = authorize_tool_call(skill, from_a2a=True)
        raise AppError(
            "a2a_skill_forbidden",
            f"A2A skill '{skill}' is not permitted ({reason or 'policy_denied'}).",
            403,
            details={"risk_tier": policy.risk_tier, "requires_confirmation": policy.requires_confirmation},
        )

    with traced_span("a2a.task", {"a2a.task_id": task_id, "a2a.skill": skill}):
        if skill == "search_destinations":
            region = str(payload.input.get("region") or "").strip().casefold()
            items = [serialize_destination(d) for d in FIFTY_DESTINATIONS]
            if region:
                items = [d for d in items if str(d.get("region", "")).casefold() == region]
            result_data: dict[str, Any] = {"count": len(items), "destinations": items}
        elif skill == "lookup_destination":
            query = str(payload.input.get("city") or payload.input.get("query") or "").strip()
            spec = resolve_destination(query)
            if spec is None:
                raise AppError("destination_not_found", f"Destination '{query}' not found.", 404)
            result_data = serialize_destination(spec)
        else:
            raw_stops = payload.input.get("stops") or []
            if not isinstance(raw_stops, list) or len(raw_stops) < 2:
                raise AppError("invalid_stops", "Provide at least 2 sequential destination stops.", 400)
            resolved = []
            for s in raw_stops:
                spec = resolve_destination(str(s))
                if spec is None:
                    raise AppError("destination_not_found", f"Destination '{s}' not found.", 404)
                resolved.append(spec)
            legs = [
                estimate_leg_transport(resolved[i], resolved[i + 1])
                for i in range(len(resolved) - 1)
            ]
            result_data = {
                "route": " → ".join(d.name for d in resolved),
                "leg_count": len(legs),
                "legs": legs,
            }

    return {
        "task_id": task_id,
        "status": {"state": "completed"},
        "skill": skill,
        "artifacts": [{"mimeType": "application/json", "data": result_data}],
    }
