"""Adversarial hardening tests: ToolPolicy reconciliation, A2A security, value-based PII redaction, concurrent durable events, and sandbox/browser bounds."""

from __future__ import annotations

import asyncio
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.api.a2a_routes import reset_a2a_guards
from app.core.config import settings
from app.core.logging import redact_pii_recursive
from app.db.engine import async_session_factory
from app.db.models.trip import Trip
from app.db.models.user import User
from app.db.models.workflow_run import WorkflowRun
from app.main import app
from app.services.browser_adapter import BrowserAdapterError, BrowserbaseAdapter
from app.services.chitragupt_tools import TOOL_REGISTRY
from app.services.sandbox_adapter import E2BSandboxAdapter, LocalRestrictedSandbox, SandboxError
from app.services.tool_policy import authorize_tool_call, build_policy_matrix
from app.services.trip_events import append_domain_event, list_trip_domain_events


def test_policy_and_registry_hitl_exact_match_zero_drift() -> None:
    matrix = build_policy_matrix(TOOL_REGISTRY)
    assert len(matrix) == 61
    mismatches = [
        (p["name"], getattr(TOOL_REGISTRY[p["name"]], "requires_confirmation", False), p["requires_confirmation"])
        for p in matrix
        if bool(getattr(TOOL_REGISTRY[p["name"]], "requires_confirmation", False)) != bool(p["requires_confirmation"])
    ]
    assert mismatches == []
    hitl = sorted(p["name"] for p in matrix if p["requires_confirmation"])
    assert hitl == ["approve_itinerary", "authorize_booking", "initiate_payment", "prepare_ola_ride"]
    # Proposal drafting is write (not financial/HITL) and denied over A2A.
    ok_a2a, reason, _ = authorize_tool_call("prepare_booking_proposal", from_a2a=True)
    assert ok_a2a is False and reason == "a2a_policy_denied"


def test_value_based_pii_redaction_in_innocent_fields() -> None:
    fake_google = "AIza" + "SyAbCdEfGhIjKlMnOpQrStUvWxYz0123"
    fake_groq = "gsk_" + "AbCdEfGhIjKlMnOpQrStUvWxYz"
    fake_rzp = "rzp_test_" + "1234567890abcd"
    fake_lf = "sk-lf-" + "12345678-1234-1234-1234-1234567890ab"
    data = {
        "message": "Bearer eyJhbGciOiJIUzI1NiJ9.abcdef123456 called https://api.example.com?key=RAW_SECRET_1",
        "description": "PAN ABCDE1234F Aadhaar 1234 5678 9012 phone 9876543210 email test.user@domain.in",
        "error": f"Failed with key {fake_google} and {fake_groq}",
        "nested": [{"note": f"{fake_rzp} and {fake_lf}"}],
    }
    clean = str(redact_pii_recursive(data))
    for secret in (
        "eyJhbGciOiJIUzI1NiJ9",
        "RAW_SECRET_1",
        "ABCDE1234F",
        "1234 5678 9012",
        "9876543210",
        "test.user@domain.in",
        fake_google,
        fake_groq,
        fake_rzp,
        fake_lf,
    ):
        assert secret not in clean


@pytest.mark.anyio
async def test_a2a_auth_replay_size_and_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_a2a_guards()
    monkeypatch.setattr(settings, "a2a_enabled", True)
    monkeypatch.setattr(settings, "a2a_api_key", SecretStr("top-secret-a2a"))
    monkeypatch.setattr(settings, "environment", "test")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthenticated rejected
        r_unauth = await client.post("/api/a2a/tasks", json={"skill": "search_destinations", "input": {}})
        assert r_unauth.status_code == 401

        headers = {"X-A2A-API-Key": "top-secret-a2a", "X-A2A-Agent-Id": "agent-qa", "X-Request-ID": "corr-123"}
        # Invalid skill / financial / write denied
        for blocked in ("initiate_payment", "authorize_booking", "approve_itinerary", "delete_everything"):
            r_blk = await client.post("/api/a2a/tasks", headers=headers, json={"skill": blocked, "input": {}})
            assert r_blk.status_code == 403

        # Oversized payload rejected (413)
        r_big = await client.post(
            "/api/a2a/tasks",
            headers=headers,
            json={"skill": "search_destinations", "input": {"blob": "x" * 20000}},
        )
        assert r_big.status_code == 413

        # Valid call + replay rejection (409)
        r_ok = await client.post(
            "/api/a2a/tasks",
            headers=headers,
            json={"task_id": "replay-test-1", "skill": "lookup_destination", "input": {"city": "Pune"}},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["correlation_id"] == "corr-123"

        r_rep = await client.post(
            "/api/a2a/tasks",
            headers=headers,
            json={"task_id": "replay-test-1", "skill": "lookup_destination", "input": {"city": "Pune"}},
        )
        assert r_rep.status_code == 409

        # Rate limit hit (60/min; already made 7 requests above)
        rl_headers = {"X-A2A-API-Key": "top-secret-a2a", "X-A2A-Agent-Id": "agent-flood"}
        statuses = [
            (await client.post("/api/a2a/tasks", headers=rl_headers, json={"skill": "search_destinations", "input": {}})).status_code
            for _ in range(61)
        ]
        assert statuses[-1] == 429
    reset_a2a_guards()


def test_sandbox_output_limit_and_feature_flags(monkeypatch: pytest.MonkeyPatch) -> None:
    local = LocalRestrictedSandbox()
    with pytest.raises(SandboxError, match="maximum allowed size"):
        local.execute_safe_expression("text * 1000", {"text": "abcdefghij"})

    monkeypatch.setattr(settings, "e2b_enabled", False)
    e2b = E2BSandboxAdapter()
    assert e2b.status()["state"] == "disabled"
    with pytest.raises(SandboxError, match="disabled"):
        e2b.execute_safe_expression("1+1")

    monkeypatch.setattr(settings, "browserbase_enabled", False)
    bb = BrowserbaseAdapter()
    assert bb.status()["state"] == "disabled"
    with pytest.raises(BrowserAdapterError, match="disabled"):
        bb.prepare_handoff("https://example.com")


@pytest.mark.anyio
async def test_concurrent_duplicate_domain_event_appends() -> None:
    uid = uuid4()
    async with async_session_factory() as session, session.begin():
        user = User(email=f"conc-{uid}@travel-genie.local")
        session.add(user)
        await session.flush()
        trip = Trip(
            user_id=user.id,
            workflow_id=uid,
            status="proposal_pending",
            origin="Pune",
            destination="Jaipur",
            departure_date=date(2027, 3, 1),
            return_date=date(2027, 3, 4),
            travellers=2,
            interests=["Heritage"],
            budget=Decimal("30000.00"),
            currency="INR",
        )
        session.add(trip)
        await session.flush()
        session.add(WorkflowRun(workflow_id=uid, trip_id=trip.id, status="created"))
        await session.flush()
        trip_id = trip.id

    async def worker(idx: int) -> dict:
        async with async_session_factory() as s, s.begin():
            return await append_domain_event(
                s,
                trip_id=trip_id,
                event_type="ReplanRequested",
                actor=f"worker-{idx}",
                payload={"attempt": idx},
                idempotency_key=f"conc-key-{uid}",
                notify=False,
            )

    results = await asyncio.gather(*(worker(i) for i in range(5)))
    ids = {r["id"] for r in results}
    assert len(ids) == 1
    assert sum(1 for r in results if not r["idempotent_replay"]) == 1

    async with async_session_factory() as s:
        events = await list_trip_domain_events(s, trip_id)
    assert len(events) == 1
