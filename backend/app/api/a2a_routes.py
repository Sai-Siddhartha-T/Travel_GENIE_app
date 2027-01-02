"""A2A (Agent-to-Agent Protocol) interoperability endpoints.

Exposes:
- GET  /.well-known/agent.json : Standards-compliant AgentCard for Travel-Genie (CHITRAGUPT).
- POST /api/a2a/tasks          : Policy-gated read-only/proposal task handler.

Consequential write/financial/HITL operations are strictly DENIED via A2A.
"""

from __future__ import annotations

import hmac
import json
import threading
import time
from collections import defaultdict, deque
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.errors import AppError
from app.core.config import settings
from app.core.logging import redact_pii_recursive
from app.core.observability import traced_span
from app.data.destinations import (
    FIFTY_DESTINATIONS,
    estimate_leg_transport,
    resolve_destination,
    serialize_destination,
)
from app.services.tool_policy import authorize_tool_call

a2a_router = APIRouter(tags=["a2a"])

_MAX_A2A_PAYLOAD_BYTES = 16 * 1024
_RATE_LIMIT_PER_MIN = 60
_REPLAY_TTL_SECONDS = 300.0
_RL_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_SEEN_TASK_IDS: dict[str, float] = {}


def reset_a2a_guards() -> None:
    """Reset in-memory rate-limit and replay caches (for deterministic tests)."""
    with _RL_LOCK:
        _RATE_BUCKETS.clear()
        _SEEN_TASK_IDS.clear()


def _enforce_rate_limit(agent_id: str) -> None:
    now = time.monotonic()
    cutoff = now - 60.0
    with _RL_LOCK:
        bucket = _RATE_BUCKETS[agent_id]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= _RATE_LIMIT_PER_MIN:
            raise AppError("a2a_rate_limited", "A2A rate limit exceeded.", 429)
        bucket.append(now)


def _check_replay(task_id: str) -> None:
    now = time.monotonic()
    with _RL_LOCK:
        expired = [k for k, ts in _SEEN_TASK_IDS.items() if now - ts > _REPLAY_TTL_SECONDS]
        for k in expired:
            _SEEN_TASK_IDS.pop(k, None)
        if task_id in _SEEN_TASK_IDS:
            raise AppError("a2a_replay_detected", f"Duplicate task_id '{task_id}' rejected.", 409)
        if len(_SEEN_TASK_IDS) >= 2000:
            oldest = min(_SEEN_TASK_IDS, key=_SEEN_TASK_IDS.__getitem__)
            _SEEN_TASK_IDS.pop(oldest, None)
        _SEEN_TASK_IDS[task_id] = now


class A2ATaskRequest(BaseModel):
    task_id: str | None = Field(default=None, max_length=120)
    skill: str = Field(min_length=1, max_length=100)
    input: dict[str, Any] = Field(default_factory=dict)


def _require_a2a_access(request: Request) -> str:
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
    return (request.headers.get("X-A2A-Agent-Id") or (request.client.host if request.client else "anonymous"))[:120]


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
    agent_id = _require_a2a_access(request)
    _enforce_rate_limit(agent_id)

    raw_size = len(json.dumps(payload.input, default=str).encode("utf-8"))
    if raw_size > _MAX_A2A_PAYLOAD_BYTES:
        raise AppError("a2a_payload_too_large", "A2A task payload exceeds 16 KB limit.", 413)

    if payload.task_id:
        _check_replay(payload.task_id)
    task_id = payload.task_id or f"a2a-{uuid4().hex[:12]}"
    correlation_id = (request.headers.get("X-Request-ID") or task_id)[:120]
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

    with traced_span(
        "a2a.task",
        {"a2a.task_id": task_id, "a2a.skill": skill, "a2a.agent_id": agent_id, "correlation_id": correlation_id},
    ):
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
        "correlation_id": correlation_id,
        "status": {"state": "completed"},
        "skill": skill,
        "artifacts": [{"mimeType": "application/json", "data": redact_pii_recursive(result_data)}],
    }
