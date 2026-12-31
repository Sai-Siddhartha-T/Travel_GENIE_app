"""End-to-end tests for Chitragupt Connected 5-Page OS, HITL Ola Booking, Multi-LLM Brain & Habit Learning."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.llm.contracts import LLMResponse
from app.main import app
from app.services.chitragupt_brain import ask_unified_brain


def _create_session(client: TestClient, trip_id: str | None = None) -> tuple[str, dict[str, str]]:
    r = client.post(
        "/api/chitragupt/sessions",
        json={"language_code": "en", "current_page": "/plan", "trip_id": trip_id},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    return data["session_id"], {"X-Chitragupt-Session-Token": data["session_access_token"]}


def test_brain_status_endpoint_lists_all_llms_without_secrets() -> None:
    with TestClient(app) as client:
        r = client.get("/api/chitragupt/brain/status")
        assert r.status_code == 200, r.text
        data = r.json()
        providers = data["providers"]
        assert "gemini" in providers
        assert "groq" in providers
        assert "ollama" in providers
        assert data["tools_count"] >= 36
        assert "learned_habits" in data
        assert "realtime_world_search" in data
        serialized = str(data).lower()
        assert "aiza" not in serialized
        assert "gsk_" not in serialized
        assert "sk-" not in serialized


def test_unified_brain_failover_gemini_to_groq_to_ollama() -> None:
    call_log: list[str] = []

    class _FakeProvider:
        def __init__(self, name: str, fail: bool = False) -> None:
            self.name = name
            self.fail = fail

        async def generate(self, req):  # noqa: ANN001, ANN201
            call_log.append(self.name)
            if self.fail:
                raise RuntimeError(f"{self.name} unavailable")
            return LLMResponse(
                content=f"Answered by {self.name}!",
                provider=self.name,
                model=f"{self.name}-model",
                latency_ms=42.0,
                request_id=req.request_id,
            )

    def _resolve(name: str):  # noqa: ANN202
        if name in ("gemini", "groq"):
            return _FakeProvider(name, fail=True)
        return _FakeProvider(name, fail=False)

    with patch("app.services.chitragupt_brain.default_registry") as mock_reg:
        mock_reg.resolve.side_effect = _resolve
        ans, used, _web = asyncio.run(
            ask_unified_brain(
                question="What is the capital of Telangana?",
                system_instruction="Be concise.",
                provider_order=["gemini", "groq", "ollama"],
                use_web_search=False,
            )
        )
    assert call_log == ["gemini", "groq", "ollama"]
    assert used == "ollama"
    assert "Answered by ollama!" in ans


def test_book_ola_without_destination_asks_and_opens_ola_card() -> None:
    with TestClient(app) as client:
        r = client.post(
            "/api/chitragupt/command",
            json={"text": "Book Ola right now", "current_page": "/plan", "language_code": "en"},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert any(t["tool_name"] == "ask_ola_destination" for t in data["executed_tools"])
        ola_actions = [a for a in data["ui_actions"] if a["type"] == "set_ola_ride"]
        assert len(ola_actions) == 1
        assert ola_actions[0]["ola_ride"]["drop_name"] == ""
        assert ola_actions[0]["ola_ride"]["confirmed"] is False
        assert data["pending_confirmation"] is None
        assert "destination" in data["reply"].lower()


def test_book_ola_with_destination_enforces_strict_hitl_and_replay_protection() -> None:
    with TestClient(app) as client:
        r = client.post(
            "/api/chitragupt/command",
            json={
                "text": "Book Ola to Charminar right now",
                "current_page": "/plan",
                "language_code": "en",
            },
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert any(t["tool_name"] == "prepare_ola_ride" for t in data["executed_tools"])
        pending = data["pending_confirmation"]
        assert pending is not None
        assert pending["toolName"] == "prepare_ola_ride"
        assert pending["confirmationToken"].startswith("cgconf_")

        ola_actions = [a for a in data["ui_actions"] if a["type"] == "set_ola_ride"]
        assert ola_actions
        ola_url = ola_actions[0]["ola_ride"]["booking_url"]
        assert ola_url.startswith("https://book.olacabs.com/?")
        assert "Charminar" in ola_url
        assert ola_actions[0]["ola_ride"]["confirmed"] is False

        sid = data["session_id"]
        hdr = {"X-Chitragupt-Session-Token": data["session_access_token"]}

        # Forged confirmation token MUST fail with 403
        forged = client.post(
            "/api/chitragupt/confirm",
            headers=hdr,
            json={
                "session_id": sid,
                "audit_id": pending["auditId"],
                "confirmation_token": "cgconf_forged_badtoken",
                "action": "confirm",
            },
        )
        assert forged.status_code == 403, forged.text

        # Valid confirmation MUST succeed and emit open_ola_url
        ok = client.post(
            "/api/chitragupt/confirm",
            headers=hdr,
            json={
                "session_id": sid,
                "audit_id": pending["auditId"],
                "confirmation_token": pending["confirmationToken"],
                "action": "confirm",
            },
        )
        assert ok.status_code == 200, ok.text
        ok_data = ok.json()
        assert ok_data["status"] == "succeeded"
        assert ok_data["ui_action"]["type"] == "open_ola_url"
        assert ok_data["ui_action"]["ola_ride"]["confirmed"] is True
        assert "book.olacabs.com" in ok_data["ui_action"]["ola_ride"]["booking_url"]

        # Replay of the consumed token MUST fail with 409
        replay = client.post(
            "/api/chitragupt/confirm",
            headers=hdr,
            json={
                "session_id": sid,
                "audit_id": pending["auditId"],
                "confirmation_token": pending["confirmationToken"],
                "action": "confirm",
            },
        )
        assert replay.status_code == 409, replay.text


def test_route_insights_focus_day_and_world_knowledge_tools() -> None:
    with TestClient(app) as client:
        sid, hdr = _create_session(client)

        # 1. Focus Day 2 on Day-by-Day Itinerary
        r_day = client.post(
            "/api/chitragupt/tools/execute",
            headers=hdr,
            json={
                "session_id": sid,
                "tool_call_id": "t-focus-day",
                "tool_name": "focus_itinerary_view",
                "arguments": {"day": 2},
                "idempotency_key": "t-focus-day",
            },
        )
        assert r_day.status_code == 200, r_day.text
        assert r_day.json()["ui_action"]["type"] == "highlight_day"
        assert r_day.json()["ui_action"]["day"] == 2

        # 2. Get Route Insights
        r_ri = client.post(
            "/api/chitragupt/tools/execute",
            headers=hdr,
            json={
                "session_id": sid,
                "tool_call_id": "t-route-insights",
                "tool_name": "get_route_insights",
                "arguments": {},
                "idempotency_key": "t-route-insights",
            },
        )
        assert r_ri.status_code == 200, r_ri.text
        assert r_ri.json()["status"] == "succeeded"

        # 3. Outside-world knowledge tool via mocked brain
        async def _fake_brain(**kwargs):  # noqa: ANN003, ANN202
            return ("Best time to visit Hyderabad is October to February.", "gemini", {"source": "offline_test", "snippets": []})

        with patch("app.services.chitragupt_tools.ask_unified_brain", side_effect=_fake_brain):
            r_wk = client.post(
                "/api/chitragupt/tools/execute",
                headers=hdr,
                json={
                    "session_id": sid,
                    "tool_call_id": "t-world-know",
                    "tool_name": "search_world_knowledge",
                    "arguments": {"query": "best time to visit Hyderabad"},
                    "idempotency_key": "t-world-know",
                },
            )
        assert r_wk.status_code == 200, r_wk.text
        wk_data = r_wk.json()
        assert wk_data["status"] == "succeeded"
        assert wk_data["result"]["brain_provider"] == "gemini"
        assert "October to February" in wk_data["result"]["answer"]


def test_user_habit_learning_tracks_intents_and_preferences() -> None:
    with TestClient(app) as client:
        r = client.post(
            "/api/chitragupt/command",
            json={
                "text": "I prefer train travel and vegetarian food, plan Pune to Hyderabad",
                "current_page": "/",
                "language_code": "en",
            },
        )
        assert r.status_code == 200, r.text
        sess_headers = {"X-Chitragupt-Session-Token": r.json()["session_access_token"]}

        status = client.get("/api/chitragupt/brain/status", headers=sess_headers)
        assert status.status_code == 200, status.text
        habits = status.json()["learned_habits"]
        assert isinstance(habits, dict)
        assert "preferred_mode" in habits
        assert "top_intents" in habits
        assert "frequent_destinations" in habits
        assert "dominant_emotion" in habits
