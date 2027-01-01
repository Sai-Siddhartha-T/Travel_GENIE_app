"""Observability, Governance, Tool Policy & Durable Event History API."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request

from app.api.errors import AppError
from app.core.config import settings
from app.core.observability import get_recent_traces, observability_status
from app.db.engine import async_session_factory
from app.db.models.trip import Trip
from app.services.browser_adapter import get_browser_provider
from app.services.sandbox_adapter import get_sandbox_provider
from app.services.tool_policy import build_policy_matrix
from app.services.trip_events import list_trip_domain_events

observability_router = APIRouter(tags=["observability"])


@observability_router.get("/api/v1/observability/status")
async def get_observability_status() -> dict[str, Any]:
    """Secret-free status of OTel, LangSmith, Langfuse, A2A, MCP, Sandbox, Browser & PG."""
    obs = observability_status()
    sandbox = get_sandbox_provider().status()
    browser = get_browser_provider().status()
    return {
        **obs,
        "a2a": {
            "enabled": settings.a2a_enabled,
            "agent_card_url": "/.well-known/agent.json",
            "tasks_url": "/api/a2a/tasks",
            "api_key_configured": bool(settings.a2a_api_key and settings.a2a_api_key.get_secret_value().strip()),
        },
        "mcp": {
            "discovery_server": "backend/app/tools/attraction_server.py",
            "companion_app": "mcp_app/server.py",
        },
        "sandbox": sandbox,
        "browser": browser,
        "durable_events": {
            "backend": "postgresql_trip_domain_events_pg_notify",
            "migration": "0017",
        },
    }


@observability_router.get("/api/v1/observability/traces")
async def get_observability_traces(limit: int = 50) -> dict[str, Any]:
    """Return recent PII-redacted OpenTelemetry spans from the in-memory ring buffer."""
    spans = get_recent_traces(limit=limit)
    return {"count": len(spans), "traces": spans}


@observability_router.get("/api/v1/observability/policies")
async def get_tool_policies() -> dict[str, Any]:
    """Return declarative RBAC, risk-tier, idempotency, and HITL matrix for all tools."""
    policies = build_policy_matrix()
    summary = {
        "total": len(policies),
        "read": sum(1 for p in policies if p["risk_tier"] == "read"),
        "write": sum(1 for p in policies if p["risk_tier"] == "write"),
        "financial": sum(1 for p in policies if p["risk_tier"] == "financial"),
        "requires_confirmation": sum(1 for p in policies if p["requires_confirmation"]),
        "a2a_allowed": sum(1 for p in policies if p["a2a_allowed"]),
    }
    return {"summary": summary, "policies": policies}


@observability_router.get("/api/v1/trips/{trip_id}/events/history")
async def get_trip_event_history(
    trip_id: UUID,
    request: Request,
    limit: int = 100,
) -> dict[str, Any]:
    """Return replayable durable domain events for an authorized trip."""
    from app.api.routes import _require_trip_access

    async with async_session_factory() as session:
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", f"Trip {trip_id} not found.", 404)
        _require_trip_access(request, trip)
        events = await list_trip_domain_events(session, trip_id, limit=limit)
    return {"trip_id": str(trip_id), "count": len(events), "events": events}
