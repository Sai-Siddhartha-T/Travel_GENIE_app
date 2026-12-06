"""Stage E API integration tests over the real FastAPI app and PostgreSQL."""

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from app.db.engine import async_session_factory
from app.db.models.human_decision import HumanDecision
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.workflow_run import WorkflowRun
from app.main import app

REQUEST = {
    "origin": "Pune",
    "destination": "Hyderabad",
    "departure_date": "2027-01-10",
    "return_date": "2027-01-12",
    "travellers": 2,
    "interests": [],
    "budget": 30000,
    "currency": "INR",
}


def api_case(case):
    async def wrapper():
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as client:
                return await case(client)

    return asyncio.run(wrapper())


async def _create_trip(client: httpx.AsyncClient, payload: dict | None = None) -> dict:
    response = await client.post("/api/trips", json=payload or REQUEST)
    assert response.status_code == 202, response.text
    return response.json()


def _auth(created: dict) -> dict[str, str]:
    return {"X-Trip-Access-Token": created["access_token"]}


def test_health_and_ready_endpoints():
    async def case(client):
        health = await client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        ready = await client.get("/ready")
        assert ready.status_code == 200
        assert ready.json() == {
            "status": "ready",
            "database": "ok",
            "checkpointer": "ok",
        }

    api_case(case)


def test_create_trip_returns_awaiting_review_proposal():
    async def case(client):
        response = await client.post(
            "/api/trips", json=REQUEST, headers={"X-Request-ID": "create-trip-1"}
        )
        assert response.status_code == 202, response.text
        assert response.headers["x-request-id"] == "create-trip-1"
        body = response.json()
        assert body["workflow_status"] == "awaiting_review"
        assert body["status"] == "proposal_pending"
        assert body["approval_status"] == "pending"
        assert body["itinerary_version"] == 1
        assert len(body["content_hash"]) == 64
        assert [v["day"] for v in body["proposal"]["visits"]] == [1, 2, 3]
        assert {v["place_id"] for v in body["proposal"]["visits"]} == {
            "hyd_001",
            "hyd_002",
            "hyd_003",
        }
        assert body["proposal"]["is_mock_data"] is True
        assert body["proposal"]["budget_fit"] == "unknown"
        assert body["access_token"]

        trip_id = body["trip_id"]
        workflow_id = body["workflow_id"]
        headers = _auth(body)

        trip = await client.get(f"/api/trips/{trip_id}", headers=headers)
        assert trip.status_code == 200, trip.text
        trip_body = trip.json()
        assert trip_body["destination"] == "Hyderabad"
        assert trip_body["currency"] == "INR"
        assert trip_body["status"] == "proposal_pending"
        assert trip_body["workflow"]["workflow_id"] == workflow_id
        assert trip_body["workflow"]["interrupted"] is True
        assert trip_body["workflow"]["next_nodes"] == ["review"]

        workflow = await client.get(
            f"/api/trips/{trip_id}/workflow", headers=headers
        )
        assert workflow.status_code == 200, workflow.text
        workflow_body = workflow.json()
        assert workflow_body["status"] == "awaiting_review"
        assert workflow_body["workflow_status"] == "awaiting_review"
        assert workflow_body["content_hash"] == body["content_hash"]
        assert workflow_body["interrupted"] is True
        assert workflow_body["proposal"]["visits"] == body["proposal"]["visits"]
        assert workflow_body["final_itinerary"] is None
        assert workflow_body["human_feedback"] == []

        itinerary = await client.get(
            f"/api/trips/{trip_id}/itinerary", headers=headers
        )
        assert itinerary.status_code == 200, itinerary.text
        itinerary_body = itinerary.json()
        assert itinerary_body["workflow_id"] == workflow_id
        assert itinerary_body["current_version"] == 1
        assert itinerary_body["content_hash"] == body["content_hash"]
        assert len(itinerary_body["versions"]) == 1
        assert itinerary_body["versions"][0]["version"] == 1
        assert itinerary_body["versions"][0]["content_hash"] == body["content_hash"]

    api_case(case)


def test_approve_then_duplicate_and_invalid_state_are_rejected():
    async def case(client):
        created = await _create_trip(client)
        trip_id = created["trip_id"]
        workflow_id = created["workflow_id"]
        headers = _auth(created)
        decision = {
            "itinerary_version": created["itinerary_version"],
            "content_hash": created["content_hash"],
            "decision": "approve",
        }

        approved = await client.post(
            f"/api/workflows/{workflow_id}/decisions", json=decision, headers=headers
        )
        assert approved.status_code == 200, approved.text
        approved_body = approved.json()
        assert approved_body["status"] == "completed"
        assert approved_body["workflow_status"] == "completed"
        assert approved_body["approval_status"] == "approved"
        assert approved_body["interrupted"] is False
        assert approved_body["resume_status"] == "resumed"

        trip = await client.get(f"/api/trips/{trip_id}", headers=headers)
        assert trip.json()["status"] == "approved"
        assert trip.json()["workflow"]["interrupted"] is False
        assert trip.json()["workflow"]["final_itinerary"] is not None

        duplicate = await client.post(
            f"/api/workflows/{workflow_id}/decisions",
            json=decision,
            headers=headers,
        )
        assert duplicate.status_code == 409, duplicate.text
        assert duplicate.json()["error"]["code"] == "duplicate_decision"

        invalid_state = await client.post(
            f"/api/workflows/{workflow_id}/decisions",
            json={
                "itinerary_version": 2,
                "content_hash": "0" * 64,
                "decision": "approve",
            },
            headers=headers,
        )
        assert invalid_state.status_code == 409, invalid_state.text
        assert invalid_state.json()["error"]["code"] == "invalid_workflow_state"

    api_case(case)


def test_modify_creates_immutable_new_version_then_approves():
    async def case(client):
        created = await _create_trip(client)
        trip_id = created["trip_id"]
        workflow_id = created["workflow_id"]
        headers = _auth(created)
        first_hash = created["content_hash"]

        modified = await client.post(
            f"/api/workflows/{workflow_id}/decisions",
            json={
                "itinerary_version": 1,
                "content_hash": first_hash,
                "decision": "modify",
                "feedback": "hyd_003, hyd_001",
            },
            headers=headers,
        )
        assert modified.status_code == 200, modified.text
        modified_body = modified.json()
        assert modified_body["status"] == "awaiting_review"
        assert modified_body["approval_status"] == "pending"
        assert modified_body["itinerary_version"] == 2
        assert modified_body["content_hash"] != first_hash
        assert modified_body["interrupted"] is True

        itinerary = await client.get(
            f"/api/trips/{trip_id}/itinerary", headers=headers
        )
        itinerary_body = itinerary.json()
        assert itinerary_body["current_version"] == 2
        assert len(itinerary_body["versions"]) == 2
        versions = {item["version"]: item for item in itinerary_body["versions"]}
        assert versions[1]["content_hash"] == first_hash
        assert [v["day"] for v in versions[1]["proposal"]["visits"]] == [1, 2, 3]
        assert {v["place_id"] for v in versions[1]["proposal"]["visits"]} == {
            "hyd_001",
            "hyd_002",
            "hyd_003",
        }
        assert versions[2]["content_hash"] == modified_body["content_hash"]
        assert [v["place_id"] for v in versions[2]["proposal"]["visits"]] == [
            "hyd_003",
            "hyd_001",
        ]

        approved = await client.post(
            f"/api/workflows/{workflow_id}/decisions",
            json={
                "itinerary_version": 2,
                "content_hash": modified_body["content_hash"],
                "decision": "approve",
            },
            headers=headers,
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "completed"
        assert approved.json()["itinerary_version"] == 2

    api_case(case)


def test_stale_hash_is_rejected_and_state_is_unchanged():
    async def case(client):
        created = await _create_trip(client)
        workflow_id = created["workflow_id"]
        headers = _auth(created)

        rejected = await client.post(
            f"/api/workflows/{workflow_id}/decisions",
            json={
                "itinerary_version": 1,
                "content_hash": "0" * 64,
                "decision": "approve",
            },
            headers=headers,
        )
        assert rejected.status_code == 409, rejected.text
        assert rejected.json()["error"]["code"] == "content_hash_mismatch"

        workflow = await client.get(
            f"/api/trips/{created['trip_id']}/workflow", headers=headers
        )
        assert workflow.json()["status"] == "awaiting_review"
        assert workflow.json()["interrupted"] is True

        async with async_session_factory() as session:
            decision = await session.get(HumanDecision, (workflow_id, 1))
            assert decision is None
            run = await session.get(WorkflowRun, workflow_id)
            assert run.status == "awaiting_review"
            assert run.approval_status == "pending"

    api_case(case)


def test_india_only_and_inr_validation():
    async def case(client):
        non_india = await client.post(
            "/api/trips", json={**REQUEST, "destination": "Paris"}
        )
        assert non_india.status_code == 422, non_india.text
        assert non_india.json()["error"]["code"] == "invalid_trip_request"
        assert "Indian city" in non_india.json()["error"]["message"]

        non_inr = await client.post(
            "/api/trips", json={**REQUEST, "currency": "USD"}
        )
        assert non_inr.status_code == 422, non_inr.text
        assert non_inr.json()["error"]["code"] == "invalid_trip_request"
        assert "INR" in non_inr.json()["error"]["message"]

        too_many = await client.post(
            "/api/trips", json={**REQUEST, "travellers": 51}
        )
        assert too_many.status_code == 422, too_many.text
        assert too_many.json()["error"]["code"] == "validation_error"

        too_long = await client.post(
            "/api/trips",
            json={**REQUEST, "return_date": "2027-03-01"},
        )
        assert too_long.status_code == 422, too_long.text
        assert too_long.json()["error"]["code"] == "invalid_trip_request"
        assert "duration" in too_long.json()["error"]["message"].lower()

        bad_dates = await client.post(
            "/api/trips", json={**REQUEST, "return_date": "2027-01-10"}
        )
        assert bad_dates.status_code == 422, bad_dates.text
        assert bad_dates.json()["error"]["code"] == "validation_error"

        for destination in (
            "Paris, France",
            "Delhi, India",
            "48.8566, 2.3522",
            {"city": "Paris", "country": "France"},
        ):
            response = await client.post(
                "/api/trips", json={**REQUEST, "destination": destination}
            )
            assert response.status_code == 422, response.text

    api_case(case)


def test_request_id_is_returned_in_error_envelope():
    async def case(client):
        response = await client.post(
            "/api/trips",
            json={**REQUEST, "destination": "Paris"},
            headers={"X-Request-ID": "validation-1"},
        )
        assert response.status_code == 422
        assert response.headers["x-request-id"] == "validation-1"
        body = response.json()
        assert body["error"]["request_id"] == "validation-1"
        assert body["error"]["code"] == "invalid_trip_request"

    api_case(case)


def test_decision_feedback_requirements():
    async def case(client):
        created = await _create_trip(client)
        workflow_id = created["workflow_id"]
        headers = _auth(created)
        base = {
            "itinerary_version": 1,
            "content_hash": created["content_hash"],
        }
        for decision in ("reject", "modify"):
            response = await client.post(
                f"/api/workflows/{workflow_id}/decisions",
                json={**base, "decision": decision, "feedback": "   "},
                headers=headers,
            )
            assert response.status_code == 422, response.text
            assert response.json()["error"]["code"] == "validation_error"

        async with async_session_factory() as session:
            rows = (
                await session.scalars(
                    select(HumanDecision).where(
                        HumanDecision.workflow_id == created["workflow_id"]
                    )
                )
            ).all()
            assert rows == []

    api_case(case)


def test_no_attractions_workflow_terminates_without_review():
    async def case(client):
        created = await _create_trip(
            client, {**REQUEST, "destination": "Pune"}
        )
        assert created["workflow_status"] == "no_attractions"
        assert created["status"] == "no_attractions"
        assert created["proposal"] is None
        headers = _auth(created)

        workflow = await client.get(
            f"/api/trips/{created['trip_id']}/workflow", headers=headers
        )
        assert workflow.status_code == 200
        assert workflow.json()["status"] == "no_attractions"
        assert workflow.json()["interrupted"] is False
        assert workflow.json()["next_nodes"] == []

        itinerary = await client.get(
            f"/api/trips/{created['trip_id']}/itinerary", headers=headers
        )
        assert itinerary.status_code == 200
        assert itinerary.json()["versions"] == []

    api_case(case)


def test_unknown_resources_return_404():
    async def case(client):
        missing = str(uuid4())
        assert (await client.get(f"/api/trips/{missing}")).status_code == 404
        assert (
            await client.get(f"/api/trips/{missing}/workflow")
        ).status_code == 404
        assert (
            await client.get(f"/api/trips/{missing}/itinerary")
        ).status_code == 404

        response = await client.post(
            f"/api/workflows/{missing}/decisions",
            json={
                "itinerary_version": 1,
                "content_hash": "0" * 64,
                "decision": "approve",
            },
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "workflow_not_found"

    api_case(case)


def test_trip_and_decision_endpoints_require_access_token():
    async def case(client):
        created = await _create_trip(client)
        trip_id = created["trip_id"]
        workflow_id = created["workflow_id"]

        missing = await client.get(f"/api/trips/{trip_id}")
        assert missing.status_code == 401, missing.text
        assert missing.json()["error"]["code"] == "missing_access_token"

        wrong = await client.get(
            f"/api/trips/{trip_id}",
            headers={"X-Trip-Access-Token": "not-the-token"},
        )
        assert wrong.status_code == 403, wrong.text
        assert wrong.json()["error"]["code"] == "invalid_access_token"

        for path in (
            f"/api/trips/{trip_id}/workflow",
            f"/api/trips/{trip_id}/itinerary",
        ):
            response = await client.get(path)
            assert response.status_code == 401, response.text

        decision = {
            "itinerary_version": 1,
            "content_hash": created["content_hash"],
            "decision": "approve",
        }
        unauthorized = await client.post(
            f"/api/workflows/{workflow_id}/decisions", json=decision
        )
        assert unauthorized.status_code == 401, unauthorized.text
        assert unauthorized.json()["error"]["code"] == "missing_access_token"

        # Unauthorized attempts must not consume the pending review.
        async with async_session_factory() as session:
            assert await session.get(HumanDecision, (workflow_id, 1)) is None
            run = await session.get(WorkflowRun, workflow_id)
            assert run.status == "awaiting_review"
            assert run.approval_status == "pending"

        allowed = await client.get(f"/api/trips/{trip_id}", headers=_auth(created))
        assert allowed.status_code == 200, allowed.text

    api_case(case)


def test_trip_access_token_cannot_cross_workflows():
    async def case(client):
        first = await _create_trip(client)
        second = await _create_trip(client)
        first_headers = _auth(first)
        second_headers = _auth(second)

        crossed_read = await client.get(
            f"/api/trips/{second['trip_id']}", headers=first_headers
        )
        assert crossed_read.status_code == 403

        crossed_decision = await client.post(
            f"/api/workflows/{second['workflow_id']}/decisions",
            json={
                "itinerary_version": second["itinerary_version"],
                "content_hash": second["content_hash"],
                "decision": "approve",
            },
            headers=first_headers,
        )
        assert crossed_decision.status_code == 403
        assert crossed_decision.json()["error"]["code"] == "invalid_access_token"

        own_read = await client.get(
            f"/api/trips/{second['trip_id']}", headers=second_headers
        )
        assert own_read.status_code == 200

    api_case(case)


def test_invalid_request_id_is_replaced():
    async def case(client):
        supplied = "bad/id with spaces"
        response = await client.get(
            "/health", headers={"X-Request-ID": supplied}
        )
        assert response.status_code == 200
        request_id = response.headers["x-request-id"]
        assert request_id != supplied
        assert len(request_id) == 36
        assert request_id.count("-") == 4

        too_long = "a" * 129
        response = await client.get(
            "/health", headers={"X-Request-ID": too_long}
        )
        assert response.headers["x-request-id"] != too_long

    api_case(case)


def test_ready_returns_503_when_dependency_check_fails(monkeypatch):
    async def broken_check() -> dict[str, object]:
        raise RuntimeError("simulated schema failure")

    monkeypatch.setattr("app.api.routes.check_database", broken_check)

    async def case(client):
        response = await client.get("/ready")
        assert response.status_code == 503, response.text
        assert response.json()["error"]["code"] == "dependencies_unavailable"

    api_case(case)


def test_ready_returns_503_when_checkpointer_fails(monkeypatch):
    async def broken_check(self):
        raise RuntimeError("simulated checkpoint backend failure")

    monkeypatch.setattr("app.workflows.runtime.WorkflowRuntime.check", broken_check)

    async def case(client):
        response = await client.get("/ready")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "dependencies_unavailable"

    api_case(case)


def test_lifespan_cleans_up_pools_when_startup_recovery_fails(monkeypatch):
    calls = {"runtime_stop": 0, "async_dispose": 0, "sync_dispose": 0}

    class FailingRecoveryRuntime:
        async def start(self):
            return None

        async def reconcile_workflows(self):
            raise RuntimeError("simulated recovery failure")

        async def stop(self):
            calls["runtime_stop"] += 1

    async def dispose_async():
        calls["async_dispose"] += 1

    def dispose_sync():
        calls["sync_dispose"] += 1

    monkeypatch.setattr("app.main.WorkflowRuntime", FailingRecoveryRuntime)
    monkeypatch.setattr(
        "app.main.async_engine", SimpleNamespace(dispose=dispose_async)
    )
    monkeypatch.setattr(
        "app.main.sync_engine", SimpleNamespace(dispose=dispose_sync)
    )

    async def case():
        with pytest.raises(RuntimeError, match="simulated recovery failure"):
            async with app.router.lifespan_context(app):
                pass

    asyncio.run(case())
    assert calls == {"runtime_stop": 1, "async_dispose": 1, "sync_dispose": 1}
    assert app.state.workflow_runtime is None


def test_decision_returns_202_and_recovers_when_resume_fails(monkeypatch):
    async def case(client):
        created = await _create_trip(client)
        workflow_id = created["workflow_id"]
        headers = _auth(created)
        decision = {
            "itinerary_version": created["itinerary_version"],
            "content_hash": created["content_hash"],
            "decision": "approve",
        }

        async def broken_resume(self, workflow_id, decision_payload):
            raise RuntimeError("simulated process interruption")

        monkeypatch.setattr(
            "app.workflows.runtime.WorkflowRuntime.resume", broken_resume
        )
        response = await client.post(
            f"/api/workflows/{workflow_id}/decisions",
            json=decision,
            headers=headers,
        )
        assert response.status_code == 202, response.text
        body = response.json()
        assert body["status"] == "decision_pending_resume"
        assert body["resume_status"] == "pending"

        async with async_session_factory() as session:
            row = await session.get(HumanDecision, (workflow_id, 1))
            assert row.resume_status == "pending"
            run = await session.get(WorkflowRun, workflow_id)
            assert run.status == "decision_pending_resume"
            assert run.final_itinerary is None

        # Restore the real implementation and run the startup recovery path.
        monkeypatch.undo()
        runtime = app.state.workflow_runtime
        assert await runtime.recover_pending_decisions() == 1

        async with async_session_factory() as session:
            row = await session.get(HumanDecision, (workflow_id, 1))
            assert row.resume_status == "resumed"
        final = await client.get(
            f"/api/trips/{created['trip_id']}", headers=headers
        )
        assert final.status_code == 200, final.text
        assert final.json()["workflow"]["status"] == "completed"

    api_case(case)


def test_api_create_trip_with_hotel_origin_and_cost_inputs():
    payload = {
        **REQUEST,
        "hotel": {
            "name": "Banjara Hills Hotel",
            "latitude": 17.4126,
            "longitude": 78.4480,
            "check_in_date": "2027-01-10",
            "check_out_date": "2027-01-12",
            "provenance": "user_provided",
            "estimated_nightly_cost_paise": 250000,
            "cost_provenance": "quoted",
        },
        "cost_inputs": {
            "transport_paise": 150000,
            "transport_provenance": "quoted",
            "meals_paise": 200000,
            "meals_provenance": "estimated",
            "other_paise": 50000,
            "other_provenance": "confirmed",
        },
    }

    async def case(client):
        created = await _create_trip(client, payload)
        proposal = created["proposal"]
        assert proposal["hotel_origin"]["name"] == "Banjara Hills Hotel"
        assert proposal["hotel_origin"]["latitude"] == 17.4126
        assert proposal["budget_confidence"] == "conditional"
        assert proposal["budget_fit"] == "unknown"
        assert proposal["budget_breakdown"] is not None
        assert proposal["budget_breakdown"]["known_subtotal_paise"] == 700000
        assert proposal["budget_breakdown"]["estimated_subtotal_paise"] == 200000
        assert proposal["budget_breakdown"]["unknown_categories"] == ["admission"]
        assert proposal["solver_optimality"] == "optimal"
        assert proposal["schedule_status"] == "conditional"
        assert proposal["objective_values"]["travel_seconds"] > 0
        assert proposal["objective_values"]["distance_meters"] > 0

        trip = await client.get(
            f"/api/trips/{created['trip_id']}", headers=_auth(created)
        )
        assert trip.status_code == 200, trip.text
        assert trip.json()["workflow"]["proposal"]["hotel_origin"]["name"] == "Banjara Hills Hotel"

    api_case(case)


def test_api_hotel_without_coordinates_preserves_metadata_without_inventing():
    payload = {
        **REQUEST,
        "hotel": {
            "name": "Taj Falaknuma",
            "address": "Engine Bowli, Hyderabad",
            "check_in_date": "2027-01-10",
            "check_out_date": "2027-01-12",
            "provenance": "user_provided",
        },
    }

    async def case(client):
        created = await _create_trip(client, payload)
        proposal = created["proposal"]
        assert proposal["hotel_origin"]["name"] == "Taj Falaknuma"
        assert proposal["hotel_origin"]["latitude"] is None
        assert proposal["hotel_origin"]["longitude"] is None
        assert any(
            "Hotel coordinates unavailable" in note
            for note in proposal["optimization_warnings"]
        )

    api_case(case)
