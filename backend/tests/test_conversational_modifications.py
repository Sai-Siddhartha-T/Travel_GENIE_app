"""Milestone 7.5: Offline tests for conversational modification intelligence, HITL, and idempotency."""

import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport
from pydantic import BaseModel, SecretStr

from app.core.config import settings
from app.llm.contracts import LLMRequest, LLMResponse
from app.llm.exceptions import ProviderAuthenticationError, ProviderResponseError, ProviderTimeoutError
from app.main import app
from app.services.nl_modification import (
    ModificationExtractionError,
    ModificationExtractionResult,
    extract_modification_operations,
)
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

KNOWN_VISITS = [
    {"place_id": "hyd_001", "name": "Charminar", "day": 1},
    {"place_id": "hyd_002", "name": "Salar Jung Museum", "day": 2},
    {"place_id": "hyd_003", "name": "Telangana State Museum", "day": 2},
    {"place_id": "hyd_004", "name": "Golconda Fort", "day": 3},
]


@pytest.mark.anyio
async def test_deterministic_extraction_all_seven_operations_and_validation() -> None:
    # 1. add
    r_add = await extract_modification_operations(
        "Add Birla Mandir to day 2 for 60 minutes",
        trip_days=3,
        known_visits=KNOWN_VISITS,
    )
    assert r_add.status == "ready"
    assert r_add.operations[0].operation == "add"
    assert r_add.operations[0].query == "Birla Mandir"
    assert r_add.operations[0].day == 2
    assert r_add.operations[0].visit_minutes == 60

    # 2. remove
    r_rem = await extract_modification_operations(
        "Remove Golconda Fort", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_rem.status == "ready"
    assert r_rem.operations[0].operation == "remove"
    assert r_rem.operations[0].place_id == "hyd_004"

    # 3. replace
    r_rep = await extract_modification_operations(
        "Replace Charminar with Birla Mandir", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_rep.status == "ready"
    assert r_rep.operations[0].operation == "replace"
    assert r_rep.operations[0].place_id == "hyd_001"
    assert r_rep.operations[0].replacement_query == "Birla Mandir"

    # 4. set_duration
    r_dur = await extract_modification_operations(
        "Set duration of Charminar to 120 minutes", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_dur.status == "ready"
    assert r_dur.operations[0].operation == "set_duration"
    assert r_dur.operations[0].visit_minutes == 120

    # 5. move_day
    r_mov = await extract_modification_operations(
        "Move Charminar to day 3", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_mov.status == "ready"
    assert r_mov.operations[0].operation == "move_day"
    assert r_mov.operations[0].place_id == "hyd_001"
    assert r_mov.operations[0].day == 3

    # 6. update_preferences
    r_pref = await extract_modification_operations(
        "Pin Charminar", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_pref.status == "ready"
    assert r_pref.operations[0].operation == "update_preferences"
    assert r_pref.operations[0].pin is True

    # 7. update_constraints
    r_con = await extract_modification_operations(
        "Set break buffer to 30 minutes", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_con.status == "ready"
    assert r_con.operations[0].operation == "update_constraints"
    assert r_con.operations[0].transition_buffer_minutes == 30

    # Ambiguous reference -> clarification_needed
    r_amb = await extract_modification_operations(
        "Remove the museum", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_amb.status == "clarification_needed"
    assert r_amb.clarification_question is not None
    assert "Salar Jung Museum" in r_amb.clarification_question

    # Missing parameter -> clarification_needed
    r_miss = await extract_modification_operations(
        "Add a stop", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_miss.status == "clarification_needed"

    # Invalid day -> rejected
    r_bad_day = await extract_modification_operations(
        "Move Charminar to day 9", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_bad_day.status == "rejected"

    # Invalid duration -> rejected
    r_bad_dur = await extract_modification_operations(
        "Set duration of Charminar to 0 minutes", trip_days=3, known_visits=KNOWN_VISITS
    )
    assert r_bad_dur.status == "rejected"


@pytest.mark.anyio
async def test_llm_structured_extraction_and_error_propagation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _GoodProvider:
        async def generate(self, request: LLMRequest) -> LLMResponse:
            raise AssertionError("Should use generate_structured")

        async def generate_structured(
            self, request: LLMRequest, schema: type[BaseModel]
        ) -> tuple[LLMResponse, BaseModel]:
            res = ModificationExtractionResult(
                status="ready",
                operations=[],
                summary="Move Charminar to Day 2",
            )
            payload = {
                "status": "ready",
                "operations": [{"operation": "move_day", "place_id": "hyd_001", "day": 2}],
                "summary": "Move Charminar to Day 2",
            }
            parsed = schema.model_validate(payload)
            return (
                LLMResponse(
                    content=json.dumps(payload),
                    provider="gemini",
                    model="gemini-2.5-flash",
                    latency_ms=1.0,
                    request_id=request.request_id,
                ),
                parsed,
            )

        async def health_check(self) -> bool:
            return True

    ok = await extract_modification_operations(
        "Move Charminar to day 2",
        trip_days=3,
        known_visits=KNOWN_VISITS,
        llm_provider=_GoodProvider(),
    )
    assert ok.status == "ready"
    assert ok.operations[0].place_id == "hyd_001"

    # Malformed / timeout / auth errors propagate without silent mock fallback
    for exc in (
        ProviderResponseError("bad json"),
        ProviderTimeoutError("timed out"),
        ProviderAuthenticationError("invalid key"),
    ):
        class _FailProvider:
            def __init__(self, err):
                self._err = err

            async def generate(self, request: LLMRequest) -> LLMResponse:
                raise self._err

            async def generate_structured(
                self, request: LLMRequest, schema: type[BaseModel]
            ) -> tuple[LLMResponse, BaseModel]:
                raise self._err

            async def health_check(self) -> bool:
                return False

        monkeypatch.setattr(settings, "llm_provider", "gemini")
        with pytest.raises(ModificationExtractionError):
            await extract_modification_operations(
                "Move Charminar to day 2",
                trip_days=3,
                known_visits=KNOWN_VISITS,
                llm_provider=_FailProvider(exc),
            )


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
async def test_conversational_modification_confirmation_rejection_stale_and_idempotency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def serp_handler(req: httpx.Request) -> httpx.Response:
        q = str(req.url.params.get("q", ""))
        if "Birla" in q:
            return httpx.Response(
                200,
                json={
                    "local_results": [
                        {
                            "place_id": "serp_birla_1",
                            "title": "Birla Mandir",
                            "address": "Hill Fort Rd, Hyderabad",
                            "gps_coordinates": {"latitude": 17.4062, "longitude": 78.4691},
                            "type": "Hindu temple",
                            "hours": "Open 7:00 AM - 8:30 PM",
                            "rating": 4.7,
                            "reviews": 15200,
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"local_results": []})

    def ors_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.read().decode("utf-8"))
        s_len = len(body["sources"])
        d_len = len(body["destinations"])
        return httpx.Response(
            200,
            json={
                "distances": [[4200 for _ in range(d_len)] for _ in range(s_len)],
                "durations": [[600.0 for _ in range(d_len)] for _ in range(s_len)],
            },
        )

    serp = SerpApiPlacesProvider(SecretStr("k"), transport=httpx.MockTransport(serp_handler))
    ors = OpenRouteService(SecretStr("k"), transport=httpx.MockTransport(ors_handler))
    from app.services import enrichment as enrichment_mod
    from app.services import route_coverage as route_cov_mod

    monkeypatch.setattr(enrichment_mod, "get_attraction_provider", lambda: serp)
    monkeypatch.setattr(route_cov_mod, "get_routes_provider", lambda: ors)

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
            v1_hash = wf["content_hash"]
            v1_visits = wf["proposal"]["visits"]

            # 1. Propose modification -> does NOT mutate itinerary
            m_prop = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Add Birla Mandir for 60 minutes", "idempotency_key": "chat-1"},
            )
            assert m_prop.status_code == 202
            assert m_prop.json()["status"] == "completed"

            # Duplicate message delivery with same key -> same message_id
            m_prop_dup = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Add Birla Mandir for 60 minutes", "idempotency_key": "chat-1"},
            )
            assert m_prop_dup.status_code == 202
            assert m_prop_dup.json()["message_id"] == m_prop.json()["message_id"]

            # Reuse idempotency_key with different payload -> 409 conflict
            m_prop_conflict = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Remove Charminar", "idempotency_key": "chat-1"},
            )
            assert m_prop_conflict.status_code == 409
            assert m_prop_conflict.json()["error"]["code"] == "idempotency_key_conflict"

            wf_still_v1 = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
            assert wf_still_v1["itinerary_version"] == 1

            # 2. Ambiguous generic "okay" must NOT confirm/mutate
            m_ok = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "okay"},
            )
            assert m_ok.status_code == 202
            assert (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()["itinerary_version"] == 1

            # 3. Cancel clears pending proposal without mutation
            m_cancel = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "cancel"},
            )
            assert m_cancel.status_code == 202
            assert (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()["itinerary_version"] == 1

            # 4. Propose again and explicitly confirm -> enriches, routes, CP-SAT -> v2 awaiting_review
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "Add Birla Mandir for 60 minutes"},
            )
            m_confirm = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "confirm"},
            )
            assert m_confirm.status_code == 202

            v2_wf = None
            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 2:
                    v2_wf = cur
                    break
                await asyncio.sleep(0.05)
            assert v2_wf is not None
            assert "serp_birla_1" in {v["place_id"] for v in v2_wf["proposal"]["visits"]}

            # 5. Stale proposal check: propose on v2, mutate via REST to v3, then confirm in chat -> rejected!
            await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": f"Set duration of {v1_visits[0]['name']} to 75 minutes"},
            )
            # Mutate v2 -> v3 via REST with decision idempotency_key
            dec_payload = {
                "itinerary_version": 2,
                "content_hash": v2_wf["content_hash"],
                "decision": "modify",
                "feedback": "REST update",
                "modifications": [
                    {"operation": "set_duration", "place_id": v1_visits[0]["place_id"], "visit_minutes": 45}
                ],
                "idempotency_key": "dec-v2-1",
            }
            r_rest = await client.post(f"/api/workflows/{wf_id}/decisions", headers=headers, json=dec_payload)
            assert r_rest.status_code == 200

            # Idempotent decision replay returns 200
            r_rest_dup = await client.post(f"/api/workflows/{wf_id}/decisions", headers=headers, json=dec_payload)
            assert r_rest_dup.status_code == 200

            # Reusing decision idempotency_key with different payload returns 409
            r_rest_conflict = await client.post(
                f"/api/workflows/{wf_id}/decisions",
                headers=headers,
                json={**dec_payload, "feedback": "Different payload"},
            )
            assert r_rest_conflict.status_code == 409
            assert r_rest_conflict.json()["error"]["code"] == "idempotency_key_conflict"

            # Wait for v3 awaiting_review
            for _ in range(80):
                cur = (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()
                if cur["status"] == "awaiting_review" and cur["itinerary_version"] == 3:
                    break
                await asyncio.sleep(0.05)

            # Confirm stale v2 chat proposal -> rejected, itinerary stays at v3!
            m_stale_confirm = await client.post(
                f"/api/trips/{trip_id}/conversation/messages",
                headers=headers,
                json={"content": "confirm"},
            )
            assert m_stale_confirm.status_code == 202
            hist = (await client.get(f"/api/trips/{trip_id}/conversation", headers=headers)).json()
            assert "changed since this modification was proposed" in hist["messages"][-1]["content"]
            assert (await client.get(f"/api/trips/{trip_id}/workflow", headers=headers)).json()["itinerary_version"] == 3
    finally:
        await runtime.stop()
