"""Comprehensive tests for A2A, ToolPolicy, OTel PII redaction, Sandbox/Browser adapters, and durable domain events."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.logging import redact_pii_recursive
from app.core.observability import clear_trace_ring, get_recent_traces, traced_span
from app.db.engine import async_session_factory
from app.db.models.trip import Trip
from app.db.models.user import User
from app.main import app
from app.services.browser_adapter import BrowserAdapterError, BrowserbaseAdapter, DeepLinkBrowserAdapter
from app.services.chitragupt_tools import TOOL_REGISTRY
from app.services.sandbox_adapter import (
    DisabledSandboxAdapter,
    E2BSandboxAdapter,
    LocalRestrictedSandbox,
    SandboxError,
)
from app.services.tool_policy import authorize_tool_call, build_policy_matrix, get_tool_policy
from app.services.trip_events import append_domain_event, list_trip_domain_events


def test_recursive_pii_redaction() -> None:
    payload = {
        "user": {
            "email": "alice@example.com",
            "phone": "+91 9876543210",
            "aadhaar": "123456789012",
            "notes": "Contact bob@test.org or call 9123456789",
        },
        "passengers": [{"passport": "P1234567", "api_key": "SENTINEL_XYZ", "name": "Alice"}],
        "url": "https://serpapi.com/search.json?q=pune&api_key=SECRET_999",
    }
    clean = redact_pii_recursive(payload)
    serialized = str(clean)
    for leaked in ("alice@example.com", "bob@test.org", "9876543210", "9123456789", "123456789012", "P1234567", "SENTINEL_XYZ", "SECRET_999"):
        assert leaked not in serialized
    assert clean["passengers"][0]["name"] == "Alice"


def test_otel_traced_span_captures_and_redacts_pii() -> None:
    clear_trace_ring()
    with traced_span(
        "test.enterprise.span",
        {
            "email": "leak@example.com",
            "api_key": "KEY_MUST_REDACT",
            "note": "https://example.com?token=TOK_123",
            "tool.name": "search_destinations",
        },
    ):
        pass
    traces = get_recent_traces(limit=10)
    match = next((t for t in traces if t["name"] == "test.enterprise.span"), None)
    assert match is not None
    assert match["status"] == "OK"
    attrs = str(match["attributes"])
    assert "leak@example.com" not in attrs
    assert "KEY_MUST_REDACT" not in attrs
    assert "TOK_123" not in attrs
    assert match["attributes"]["tool.name"] == "search_destinations"


def test_tool_policy_covers_all_61_tools_and_fails_closed() -> None:
    matrix = build_policy_matrix(TOOL_REGISTRY)
    assert len(matrix) == len(TOOL_REGISTRY) == 61

    for tool_name in ("approve_itinerary", "authorize_booking", "initiate_payment", "prepare_ola_ride"):
        policy = get_tool_policy(tool_name)
        assert policy.requires_confirmation is True
        assert policy.a2a_allowed is False
        ok, reason, _ = authorize_tool_call(tool_name, has_confirmation=False)
        assert ok is False and reason == "confirmation_required"
        ok_a2a, reason_a2a, _ = authorize_tool_call(tool_name, has_confirmation=True, from_a2a=True)
        assert ok_a2a is False and reason_a2a == "a2a_policy_denied"

    # Unknown tools fail closed.
    ok_unk, reason_unk, pol_unk = authorize_tool_call("nonexistent_dangerous_tool")
    assert ok_unk is False
    assert reason_unk == "unknown_tool_blocked"
    assert pol_unk.requires_confirmation is True


def test_sandbox_and_browser_adapters() -> None:
    local = LocalRestrictedSandbox()
    assert local.status()["configured"] is True
    assert local.execute_safe_expression("round(sum(costs) / people, 2)", {"costs": [1200, 800, 500], "people": 2}) == 1250.0
    for evil in ("__import__('os').system('whoami')", "open('/etc/passwd')", "x.__class__"):
        with pytest.raises(SandboxError):
            local.execute_safe_expression(evil, {"x": 1})

    e2b = E2BSandboxAdapter()
    assert e2b.status()["configured"] is False
    with pytest.raises(SandboxError):
        e2b.execute_safe_expression("1+1")

    assert DisabledSandboxAdapter().status()["configured"] is False

    deep = DeepLinkBrowserAdapter()
    handoff = deep.prepare_handoff("https://book.olacabs.com/?drop=Airport", {"city": "Pune"})
    assert handoff["requires_user_action"] is True
    assert handoff["automated_click"] is False
    with pytest.raises(BrowserAdapterError):
        deep.prepare_handoff("javascript:alert(1)")

    bb = BrowserbaseAdapter()
    assert bb.status()["configured"] is False
    with pytest.raises(BrowserAdapterError):
        bb.prepare_handoff("https://example.com")


@pytest.mark.anyio
async def test_a2a_agent_card_and_policy_gated_tasks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "a2a_enabled", True)
    monkeypatch.setattr(settings, "a2a_api_key", None)
    monkeypatch.setattr(settings, "environment", "test")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        card = await client.get("/.well-known/agent.json")
        assert card.status_code == 200
        body = card.json()
        assert body["protocolVersion"] == "1.4.0"
        assert {s["id"] for s in body["skills"]} == {
            "search_destinations",
            "estimate_multi_city_route",
            "lookup_destination",
        }

        ok_res = await client.post(
            "/api/a2a/tasks",
            json={"skill": "estimate_multi_city_route", "input": {"stops": ["Pune", "Goa", "Kochi"]}},
        )
        assert ok_res.status_code == 200
        art = ok_res.json()["artifacts"][0]["data"]
        assert art["leg_count"] == 2

        deny_res = await client.post(
            "/api/a2a/tasks",
            json={"skill": "initiate_payment", "input": {}},
        )
        assert deny_res.status_code == 403

        obs_res = await client.get("/api/v1/observability/status")
        assert obs_res.status_code == 200
        assert "otel" in obs_res.json() and "a2a" in obs_res.json()
        assert "SERPAPI" not in obs_res.text

        pol_res = await client.get("/api/v1/observability/policies")
        assert pol_res.status_code == 200
        assert pol_res.json()["summary"]["total"] == 61


@pytest.mark.anyio
async def test_durable_domain_events_idempotent_append_and_replay() -> None:
    from datetime import date
    from decimal import Decimal
    from uuid import uuid4

    from app.db.models.workflow_run import WorkflowRun

    uid = uuid4()
    async with async_session_factory() as session, session.begin():
        user = User(email=f"ev-{uid}@travel-genie.local")
        session.add(user)
        await session.flush()
        trip = Trip(
            user_id=user.id,
            workflow_id=uid,
            status="proposal_pending",
            origin="Pune",
            destination="Goa",
            departure_date=date(2027, 2, 1),
            return_date=date(2027, 2, 4),
            travellers=2,
            interests=["Beaches"],
            budget=Decimal("25000.00"),
            currency="INR",
        )
        session.add(trip)
        await session.flush()
        session.add(WorkflowRun(workflow_id=uid, trip_id=trip.id, status="created"))
        await session.flush()
        trip_id = trip.id

        ev1 = await append_domain_event(
            session,
            trip_id=trip_id,
            event_type="TripCreated",
            actor="chitragupt",
            payload={"email": "hidden@example.com", "city": "Goa"},
            idempotency_key=f"evt-{uid}",
            notify=False,
        )
        ev2 = await append_domain_event(
            session,
            trip_id=trip_id,
            event_type="TripCreated",
            actor="chitragupt",
            payload={"city": "Goa"},
            idempotency_key=f"evt-{uid}",
            notify=False,
        )
        assert ev1["idempotent_replay"] is False
        assert ev2["idempotent_replay"] is True
        assert ev1["id"] == ev2["id"]
        assert "hidden@example.com" not in str(ev1["payload"])

        history = await list_trip_domain_events(session, trip_id)
        assert len(history) == 1
        assert history[0]["event_type"] == "TripCreated"
