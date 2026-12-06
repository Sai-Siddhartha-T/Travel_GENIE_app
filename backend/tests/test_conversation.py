"""PostgreSQL-backed tests for Milestone 5.1 Conversation API."""

import asyncio
from datetime import date

import httpx
import pytest
from httpx import ASGITransport

from app.main import app
from app.workflows.runtime import WorkflowRuntime


async def _create_trip(client: httpx.AsyncClient, origin: str = "Pune") -> tuple[str, str]:
    res = await client.post(
        "/api/trips",
        json={
            "origin": origin,
            "destination": "Hyderabad",
            "departure_date": "2027-03-10",
            "return_date": "2027-03-12",
            "travellers": 2,
            "interests": ["Historical"],
            "budget": 30000.0,
            "currency": "INR",
        },
    )
    assert res.status_code == 202
    body = res.json()
    return body["trip_id"], body["access_token"]


@pytest.mark.anyio
async def test_conversation_lifecycle_idempotency_and_pagination(clean_tables):
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token = await _create_trip(client)
            headers = {"X-Trip-Access-Token": token}

            empty = await client.get(f"/api/trips/{trip_id}/conversation", headers=headers)
            assert empty.status_code == 200
            assert empty.json()["total_messages"] == 0
            assert empty.json()["messages"] == []

            m1 = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "What time does Charminar open?", "idempotency_key": "k-1"},
            )
            assert m1.status_code == 202
            b1 = m1.json()
            assert b1["status"] == "completed"
            assert b1["sequence_number"] == 1
            assert b1["assistant_message_id"] is not None

            # Duplicate idempotency key returns same message_id
            m1_dup = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "What time does Charminar open?", "idempotency_key": "k-1"},
            )
            assert m1_dup.status_code == 202
            assert m1_dup.json()["message_id"] == b1["message_id"]

            m2 = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "What is my budget?"},
            )
            assert m2.status_code == 202
            assert m2.json()["sequence_number"] == 3
            assert m2.json()["conversation_id"] == b1["conversation_id"]

            hist = await client.get(
                f"/api/trips/{trip_id}/conversation?limit=2&offset=2", headers=headers
            )
            assert hist.status_code == 200
            hbody = hist.json()
            assert hbody["total_messages"] == 4
            assert len(hbody["messages"]) == 2
            assert hbody["messages"][0]["role"] == "user"
            assert hbody["messages"][1]["role"] == "assistant"
            assert "30,000" in hbody["messages"][1]["content"]
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_conversation_auth_and_validation(clean_tables):
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_a, token_a = await _create_trip(client, "Pune")
            trip_b, _ = await _create_trip(client, "Mumbai")

            # Missing token
            assert (await client.get(f"/api/trips/{trip_a}/conversation")).status_code == 401
            # Cross-trip token
            assert (
                await client.get(
                    f"/api/trips/{trip_b}/conversation",
                    headers={"X-Trip-Access-Token": token_a},
                )
            ).status_code == 403

            headers = {"X-Trip-Access-Token": token_a}
            # Whitespace-only
            assert (
                await client.post(
                    f"/api/trips/{trip_a}/conversation/messages",
                    headers=headers,
                    json={"content": "   \n\t  "},
                )
            ).status_code == 422
            # Oversized
            assert (
                await client.post(
                    f"/api/trips/{trip_a}/conversation/messages",
                    headers=headers,
                    json={"content": "x" * 4001},
                )
            ).status_code == 422
            # Invalid idempotency key
            assert (
                await client.post(
                    f"/api/trips/{trip_a}/conversation/messages",
                    headers=headers,
                    json={"content": "hello", "idempotency_key": "bad key with spaces"},
                )
            ).status_code == 422
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_conversation_concurrent_submissions(clean_tables):
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token = await _create_trip(client)
            headers = {"X-Trip-Access-Token": token}

            responses = await asyncio.gather(
                *[
                    client.post(
                        f"/api/trips/{trip_id}/conversation/messages",
                        headers=headers,
                        json={"content": f"Message {i}", "idempotency_key": f"conc-{i}"},
                    )
                    for i in range(5)
                ]
            )
            assert all(r.status_code == 202 for r in responses)
            seqs = sorted(r.json()["sequence_number"] for r in responses)
            assert seqs == [1, 3, 5, 7, 9]
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_conversation_intents_and_failure_handling(clean_tables, monkeypatch):
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            trip_id, token = await _create_trip(client)
            headers = {"X-Trip-Access-Token": token}

            # Unsupported booking request
            r_book = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Book my flight now"},
            )
            assert r_book.status_code == 202
            assert r_book.json()["status"] == "completed"

            # Modification request triggers clarification
            r_mod = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Adjust my budget"},
            )
            assert r_mod.status_code == 202
            assert r_mod.json()["status"] == "completed"

            # Failed graph execution marks user message failed
            class BrokenClassifier:
                async def classify(self, *_args):
                    raise RuntimeError("classifier_boom")

            monkeypatch.setattr(
                "app.workflows.conversation_graph.DeterministicIntentClassifier",
                BrokenClassifier,
            )
            r_fail = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "What is my workflow status?"},
            )
            assert r_fail.status_code == 202
            assert r_fail.json()["status"] == "failed"
            assert r_fail.json()["assistant_message_id"] is None
    finally:
        await runtime.stop()


@pytest.mark.anyio
async def test_specialist_failure_fallback_retry_and_next_turn(monkeypatch):
    from app.agents import specialists
    from app.workflows import conversation_graph

    failure = ""
    calls = []

    def failure_response(request, code: str):
        return specialists.SpecialistResponse(
            task_id=request.task_id,
            specialist=request.specialist,
            findings="Specialist analysis is unavailable for this request.",
            unknowns=["Analysis did not complete."],
            confidence="insufficient",
            error=code,
        )

    async def bounded(request):
        calls.append(failure)
        if failure == "timeout":
            return failure_response(request, "specialist_timeout")
        if failure == "exception":
            raise RuntimeError("test failure")
        if failure == "malformed":
            data = failure_response(request, "specialist_validation_error").model_dump()
            data["findings"] = 12345
            return data
        return await specialists.run_bounded_specialist(request)

    monkeypatch.setattr(conversation_graph, "run_bounded_specialist", bounded)
    runtime = WorkflowRuntime()
    await runtime.start()
    app.state.workflow_runtime = runtime
    try:
        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            trip, token = await _create_trip(client)
            headers = {"X-Trip-Access-Token": token}
            url = f"/api/trips/{trip}/conversation"
            for index, failure in enumerate(["timeout", "exception", "malformed", "healthy"], start=1):
                payload = {"content": "Group budget?", "idempotency_key": failure}
                first = await client.post(url + "/messages", headers=headers, json=payload)
                retry = await client.post(url + "/messages", headers=headers, json=payload)
                assert first.status_code == retry.status_code == 202
                assert first.json()["status"] == "completed"
                assert first.json()["message_id"] == retry.json()["message_id"]
                history = (await client.get(url, headers=headers)).json()
                assert history["total_messages"] == 2 * index
                answer = history["messages"][-1]
                assert answer["role"] == "assistant" and answer["status"] == "completed"
                assert "30,000" in answer["content"] and "12345" not in answer["content"]
                assert ("budget fit:" in answer["content"]) == (failure != "healthy")
            assert calls == ["timeout", "exception", "malformed", "healthy"]
    finally:
        await runtime.stop()
