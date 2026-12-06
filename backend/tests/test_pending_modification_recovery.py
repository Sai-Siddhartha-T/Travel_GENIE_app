"""Milestone 7.5.1: Durable PendingModification state machine, idempotency, and crash recovery tests."""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

import httpx
import pytest
from httpx import ASGITransport
from pydantic import SecretStr
from sqlalchemy import func, select

from app.db.engine import async_session_factory
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.pending_modification import PendingModification
from app.main import app
from app.services.decisions import DecisionError, record_decision
from app.services.pending_modifications import (
    PendingModificationError,
    confirm_and_execute_pending_modification,
    recover_confirmed_pending_modifications,
    transition_pending_modification,
)
from app.schemas.workflow import DecisionRequest
from app.tools.openrouteservice import OpenRouteService
from app.tools.serpapi_places import SerpApiPlacesProvider
from app.workflows.runtime import WorkflowRuntime

TRIP_PAYLOAD = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-03-10",
    "return_date": "2027-03-12",
    "travellers": 2,
    "interests": ["Historical"],
    "budget": 30000.0,
    "currency": "INR",
}


async def _create_ready_trip(client: httpx.AsyncClient) -> tuple[str, str, dict]:
    created = await client.post("/api/trips", json=TRIP_PAYLOAD)
    assert created.status_code == 202
    body = created.json()
    trip_id = body["trip_id"]
    token = body["access_token"]
    headers = {"X-Trip-Access-Token": token}
    for _ in range(80):
        res = await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)
        wf = res.json()
        if wf["status"] == "awaiting_review":
            return trip_id, token, wf
        await asyncio.sleep(0.05)
    raise AssertionError("Workflow did not reach awaiting_review")


@pytest.mark.anyio
async def test_durable_pending_proposals_survive_unrelated_turns_and_disambiguate() -> None:
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}
            stops = wf["proposal"]["visits"]

            # Create two distinct pending proposals
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {stops[0]['name']} to 60 minutes"},
            )
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {stops[1]['name']} to 75 minutes"},
            )

            # Unrelated conversation messages must NOT invalidate pending proposals
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "What is my budget?"},
            )
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "What is the workflow status?"},
            )

            mods_res = await client.get(
                f"/api/trips/{trip_id}/conversation/modifications", headers=headers
            )
            assert mods_res.status_code == 200
            mods = mods_res.json()
            assert len(mods) == 2
            assert all(m["status"] == "pending" for m in mods)

            # Bare 'confirm' with multiple pending proposals asks for disambiguation without mutating
            amb = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "confirm"},
            )
            assert amb.status_code == 202
            assert (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()["itinerary_version"] == 1

            # Explicit proposal-ID confirmation executes only the targeted proposal
            target_id = mods[1]["id"]
            ok_confirm = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"confirm {target_id}"},
            )
            assert ok_confirm.status_code == 202

            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 2:
                    break
                await asyncio.sleep(0.05)

            mods_after = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()
            by_id = {m["id"]: m for m in mods_after}
            assert by_id[target_id]["status"] == "executed"
            assert by_id[target_id]["result_itinerary_version"] == 2

            # The other proposal is now stale if someone tries to confirm it
            other_id = mods[0]["id"]
            stale_res = await client.post(
                f"/api/trips/{trip_id}/conversation/modifications/{other_id}/confirm",
                headers=headers,
            )
            assert stale_res.status_code == 409
            assert stale_res.json()["error"]["code"] == "proposal_stale"
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_state_machine_expiry_cancellation_invalid_transitions_and_concurrency() -> None:
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}
            stops = wf["proposal"]["visits"]

            # 1. Expired proposal cannot be executed
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {stops[0]['name']} to 50 minutes"},
            )
            p_exp_id = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()[0]["id"]

            async with async_session_factory() as session, session.begin():
                row = await session.get(PendingModification, UUID(p_exp_id))
                assert row is not None
                row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)

            exp_res = await client.post(
                f"/api/trips/{trip_id}/conversation/modifications/{p_exp_id}/confirm",
                headers=headers,
            )
            assert exp_res.status_code == 409
            assert exp_res.json()["error"]["code"] == "proposal_expired"

            # Invalid transition from expired -> confirmed rejected
            async with async_session_factory() as session, session.begin():
                with pytest.raises(PendingModificationError) as exc_inv:
                    await transition_pending_modification(session, UUID(p_exp_id), "confirmed")
                assert exc_inv.value.code == "invalid_proposal_transition"

            # 2. Cancelled proposal cannot be executed
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {stops[0]['name']} to 55 minutes"},
            )
            mods = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()
            p_cancel_id = [m["id"] for m in mods if m["status"] == "pending"][0]
            can_res = await client.post(
                f"/api/trips/{trip_id}/conversation/modifications/{p_cancel_id}/cancel",
                headers=headers,
            )
            assert can_res.status_code == 200
            assert can_res.json()["status"] == "cancelled"

            re_confirm = await client.post(
                f"/api/trips/{trip_id}/conversation/modifications/{p_cancel_id}/confirm",
                headers=headers,
            )
            assert re_confirm.status_code == 409
            assert re_confirm.json()["error"]["code"] == "proposal_cancelled"

            # 3. Concurrent confirmations on the same pending proposal execute at most once
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {stops[0]['name']} to 65 minutes"},
            )
            mods = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()
            p_conc_id = [m["id"] for m in mods if m["status"] == "pending"][0]

            r1, r2 = await asyncio.gather(
                client.post(
                    f"/api/trips/{trip_id}/conversation/modifications/{p_conc_id}/confirm",
                    headers=headers,
                ),
                client.post(
                    f"/api/trips/{trip_id}/conversation/modifications/{p_conc_id}/confirm",
                    headers=headers,
                ),
            )
            assert r1.status_code == 200
            assert r2.status_code == 200
            assert r1.json()["result_itinerary_version"] == 2
            assert r2.json()["result_itinerary_version"] == 2

            async with async_session_factory() as session:
                count_iv = await session.scalar(
                    select(func.count(ItineraryVersion.version)).where(
                        ItineraryVersion.workflow_id == UUID(wf["workflow_id"])
                    )
                )
            assert count_iv == 2
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_decision_idempotency_returns_original_result_after_later_changes() -> None:
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}
            wf_id = wf["workflow_id"]
            stops = wf["proposal"]["visits"]

            # Modify v1 -> v2 with idempotency_key="k-v1"
            p1 = {
                "itinerary_version": 1,
                "content_hash": wf["content_hash"],
                "decision": "modify",
                "feedback": "v1 to v2",
                "modifications": [
                    {"operation": "set_duration", "place_id": stops[0]["place_id"], "visit_minutes": 60}
                ],
                "idempotency_key": "k-v1",
            }
            r1 = await client.post(f"/api/workflows/{wf_id}/decisions", headers=headers, json=p1)
            assert r1.status_code == 200
            v2_hash = r1.json()["content_hash"]

            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 2:
                    break
                await asyncio.sleep(0.05)

            # Advance v2 -> v3
            p2 = {
                "itinerary_version": 2,
                "content_hash": v2_hash,
                "decision": "modify",
                "feedback": "v2 to v3",
                "modifications": [
                    {"operation": "set_duration", "place_id": stops[0]["place_id"], "visit_minutes": 45}
                ],
                "idempotency_key": "k-v2",
            }
            r2 = await client.post(f"/api/workflows/{wf_id}/decisions", headers=headers, json=p2)
            assert r2.status_code == 200
            assert r2.json()["itinerary_version"] == 3

            # Retry original v1 request AFTER workflow is at v3 -> MUST return original v2 result, not v3!
            r1_retry = await client.post(f"/api/workflows/{wf_id}/decisions", headers=headers, json=p1)
            assert r1_retry.status_code == 200
            assert r1_retry.json()["itinerary_version"] == 2
            assert r1_retry.json()["content_hash"] == v2_hash
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_crash_recovery_confirmed_before_exec_and_after_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token, wf = await _create_ready_trip(client)
            headers = {"X-Trip-Access-Token": token}
            stops = wf["proposal"]["visits"]

            # 1. Simulate crash right after 'confirmed' before execution started
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {stops[0]['name']} to 55 minutes"},
            )
            pm_id = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()[0]["id"]

            async with async_session_factory() as session, session.begin():
                await transition_pending_modification(session, UUID(pm_id), "confirmed")

            # Restart / recover executes it cleanly to v2
            async with async_session_factory() as session, session.begin():
                recovered = await recover_confirmed_pending_modifications(session)
            assert recovered == 1

            mods = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()
            assert mods[0]["status"] == "executed"
            assert mods[0]["result_itinerary_version"] == 2

            # Resume pending decision to settle at v2 awaiting_review
            await runtime.recover_pending_decisions(UUID(wf["workflow_id"]))

            # 2. Simulate crash after HumanDecision & ItineraryVersion committed, before PendingModification marked executed
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {stops[0]['name']} to 70 minutes"},
            )
            mods2 = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()
            pm2_id = [m["id"] for m in mods2 if m["status"] == "pending"][0]

            async with async_session_factory() as session, session.begin():
                pm2 = await transition_pending_modification(session, UUID(pm2_id), "confirmed")
                await record_decision(
                    session,
                    pm2.workflow_id,
                    DecisionRequest(
                        itinerary_version=pm2.itinerary_version,
                        content_hash=pm2.content_hash,
                        decision="modify",
                        feedback=pm2.proposal_summary,
                        modifications=pm2.operations,
                        idempotency_key=f"pm-{pm2.id}",
                    ),
                    manage_transaction=False,
                )
                # Crash before pm2.status is updated to 'executed'!

            async with async_session_factory() as session, session.begin():
                recovered2 = await recover_confirmed_pending_modifications(session)
            assert recovered2 == 1

            mods_final = (
                await client.get(f"/api/trips/{trip_id}/conversation/modifications", headers=headers)
            ).json()
            pm2_final = next(m for m in mods_final if m["id"] == pm2_id)
            assert pm2_final["status"] == "executed"
            assert pm2_final["result_itinerary_version"] == 3

            # Verify no duplicate itinerary versions were created
            async with async_session_factory() as session:
                count_iv = await session.scalar(
                    select(func.count(ItineraryVersion.version)).where(
                        ItineraryVersion.workflow_id == UUID(wf["workflow_id"])
                    )
                )
            assert count_iv == 3
    finally:
        await runtime.stop()
