import asyncio
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest
from autogen_core.tools import ToolResult, TextResultContent
from pydantic import ValidationError

from app.schemas.travel import TravelRequest
from framework_pocs.autogen.discovery import BACKEND, discover, parse_result
from framework_pocs.autogen.models import Decision
from framework_pocs.autogen.service import advance

REQUEST = dict(origin="Pune", destination="Hyderabad", departure_date="2027-01-01",
               return_date="2027-01-03", travellers=2, budget=5000, currency="INR")


def cli(store: Path, action: str, payload: dict) -> dict:
    run = subprocess.run([sys.executable, "-m", "framework_pocs.autogen",
                          action, "--store", str(store)], cwd=BACKEND, input=json.dumps(payload),
                         capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def review(state: dict, decision: str, feedback: str = "") -> dict:
    return {key: state[key] for key in ("workflow_id", "itinerary_version", "content_hash")} | {
        "decision": decision, "feedback": feedback}


def test_restart_revision_approval_and_duplicate(tmp_path: Path) -> None:
    initial = cli(tmp_path, "start", REQUEST)
    assert initial["workflow_status"] == "awaiting_review"
    assert initial["approval_status"] == "pending" and initial["final_itinerary"] is None
    assert initial["extracted_requirements"] == REQUEST | {
        "interests": [],
        "hotel": None,
        "travel_mode": "DRIVE",
        "cost_inputs": None,
        "transport_timeline": None,
    }
    assert initial["discovered_attractions"]["is_mock"]
    assert all(a["source"] == "mock_fixture" for a in initial["discovered_attractions"]["attractions"])
    assert [v["date"] for v in initial["proposed_itinerary"]] == ["2027-01-01","2027-01-02","2027-01-03"]
    assert (tmp_path / initial["workflow_id"] / "review.db").is_file()
    stale = Decision.model_validate(review(initial, "approve"))
    with pytest.raises(ValueError):
        asyncio.run(advance(tmp_path, decision=stale.model_copy(update={"content_hash": "0"*64})))
    revised = cli(tmp_path, "review", review(initial, "modify", "hyd_003,hyd_001"))
    assert revised["itinerary_version"] == 2 and revised["content_hash"] != initial["content_hash"]
    assert revised["workflow_status"] == "awaiting_review" and revised["final_itinerary"] is None
    assert [v["place_id"] for v in revised["proposed_itinerary"]] == ["hyd_003", "hyd_001"]
    with pytest.raises(ValueError):
        asyncio.run(advance(tmp_path, decision=stale))
    approved = review(revised, "approve")
    final = cli(tmp_path, "review", approved)
    assert final["final_itinerary"] == revised["proposed_itinerary"]
    assert final["approval_status"] == "approved" and final["workflow_status"] == "completed"
    with pytest.raises(ValueError):
        asyncio.run(advance(tmp_path, decision=Decision.model_validate(approved)))
    with sqlite3.connect(tmp_path / final["workflow_id"] / "review.db") as db:
        assert json.loads(db.execute("SELECT state FROM review").fetchone()[0])["final_itinerary"] == final["final_itinerary"]


def test_filtered_discovery_and_rejection(tmp_path: Path) -> None:
    initial = cli(tmp_path, "start", REQUEST | {"interests": ["museum"]})
    assert [v["place_id"] for v in initial["proposed_itinerary"]] == ["hyd_003"]
    with pytest.raises(ValidationError):
        Decision.model_validate(review(initial, "reject"))
    rejected = cli(tmp_path, "review", review(initial, "reject", "Dates changed"))
    assert rejected["workflow_status"] == rejected["approval_status"] == "rejected"
    assert rejected["human_feedback"] == ["Dates changed"] and rejected["final_itinerary"] is None


def test_unknown_destination(tmp_path: Path) -> None:
    state = asyncio.run(advance(tmp_path, request=REQUEST | {"destination": "Paris"}))
    assert state.workflow_status == "no_attractions" and state.final_itinerary is None


def test_unavailable_server(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="Attraction discovery failed"):
        asyncio.run(discover(TravelRequest.model_validate(REQUEST), tmp_path / "missing-python"))


def test_missing_requirements(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="travellers"):
        asyncio.run(advance(tmp_path, request={"origin": "Pune"}))
    assert not list(tmp_path.iterdir())


def test_invalid_structured_result() -> None:
    with pytest.raises(ValueError):
        parse_result(ToolResult(name="search_attractions", result=[TextResultContent(content=json.dumps({"destination": "Hyderabad", "is_mock": True}))]), "Hyderabad")



def test_explicit_provenance_required() -> None:
    with pytest.raises(ValueError, match="provenance"):
        parse_result(ToolResult(name="search_attractions", result=[TextResultContent(content=json.dumps({
            "destination": "Hyderabad", "attractions": []
        }))]), "Hyderabad")


def test_wrong_workflow_and_invalid_revision(tmp_path: Path) -> None:
    import uuid

    initial = cli(tmp_path, "start", REQUEST)
    wrong = review(initial, "approve") | {"workflow_id": str(uuid.uuid4())}
    with pytest.raises(ValueError, match="Unknown workflow"):
        asyncio.run(advance(tmp_path, decision=Decision.model_validate(wrong)))
    invalid = review(initial, "modify", "fabricated_id")
    with pytest.raises(ValueError, match="discovered place IDs"):
        asyncio.run(advance(tmp_path, decision=Decision.model_validate(invalid)))
    final = cli(tmp_path, "review", review(initial, "approve"))
    assert final["final_itinerary"] == initial["proposed_itinerary"]



def test_native_team_snapshot(tmp_path: Path) -> None:
    from framework_pocs.autogen.team import build_team

    initial = cli(tmp_path, "start", REQUEST)
    with sqlite3.connect(tmp_path / initial["workflow_id"] / "review.db") as db:
        snapshot = json.loads(db.execute("SELECT team FROM review").fetchone()[0])

    async def restore() -> None:
        team = build_team()
        await team.load_state(snapshot)
        restored = await team.save_state()
        assert restored == snapshot
        agents = restored["agent_states"]
        assert {"analyst", "researcher", "planner", "SelectorGroupChatManager"} == set(agents)
        assert agents["planner"]["agent_state"]["review"]["workflow_id"] == initial["workflow_id"]

    asyncio.run(restore())


def test_workbench_tool_error() -> None:
    reply = ToolResult(name="search_attractions", is_error=True, result=[TextResultContent(content="offline")])
    with pytest.raises(ValueError, match="offline"):
        parse_result(reply, "Hyderabad")
