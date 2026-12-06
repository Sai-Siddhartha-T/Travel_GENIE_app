import asyncio
import json
import sqlite3
from pathlib import Path
import subprocess
import sys
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from framework_evaluation import __file__ as harness_init
from framework_evaluation.config import ProviderConfig, estimate_cost_usd
from framework_evaluation import controller
from framework_evaluation.controller import _run_case
from framework_evaluation.hitl import ReviewLedger, content_hash
from framework_evaluation.mcp_gateway import discover
from framework_evaluation.models import HumanDecision, ModelProposal
from framework_evaluation.reliability import (
    ProviderRateLimitError,
    ToolCallGuard,
    call_with_bounded_retries,
)
from framework_evaluation.scenarios import load_scenarios
from framework_evaluation.scoring import score_output
from framework_evaluation.worker import run_worker


ATTRACTIONS = [
    {"place_id": "hyd_001", "name": "Charminar"},
    {"place_id": "hyd_002", "name": "Golconda Fort"},
    {"place_id": "hyd_003", "name": "Salar Jung Museum"},
]
BACKEND = Path(harness_init).resolve().parents[1]


def _apply_in_new_process(path: Path, decision: HumanDecision) -> dict[str, object]:
    script = (
        "import json,sys; from pathlib import Path; "
        "from framework_evaluation.hitl import ReviewLedger; "
        "from framework_evaluation.models import HumanDecision; "
        "result=ReviewLedger(Path(sys.argv[1])).apply("
        "HumanDecision.model_validate_json(sys.argv[2])); "
        "print(json.dumps(result))"
    )
    process = subprocess.run(
        [sys.executable, "-c", script, str(path), decision.model_dump_json()],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return json.loads(process.stdout)


def _proposal(**values: object) -> ModelProposal:
    return ModelProposal.model_validate(values)


def test_dataset_covers_all_required_categories() -> None:
    scenarios = load_scenarios()
    assert len(scenarios) == 10
    assert len({scenario.scenario_id for scenario in scenarios}) == 10
    assert {
        "ordinary city trip",
        "strict budget",
        "multiple travellers with different interests",
        "limited travel duration",
        "attractions with opening-hour conflicts",
        "insufficient attraction data",
        "ambiguous user requirements",
        "conflicting constraints",
        "MCP server failure",
        "model output violates required schema",
    } == {scenario.category for scenario in scenarios}


def test_objective_grounding_budget_and_schedule_scoring() -> None:
    scenario = next(item for item in load_scenarios() if item.scenario_id == "strict_budget")
    proposal = _proposal(
        visits=[
            {"place_id": "hyd_001", "name": "Charminar", "day": 1},
            {"place_id": "hyd_002", "name": "Golconda Fort", "day": 2},
        ],
        estimated_total_cost=250,
    )
    score = score_output(proposal.model_dump_json(), scenario, ATTRACTIONS)
    assert score["schema_valid"] is True
    assert score["task_completed"] is True
    assert score["factual_grounding"] is True
    assert score["required_attractions_satisfied"] is None
    assert score["budget_compliant"] is True
    assert score["schedule_feasible"] is True


def test_opening_conflicts_and_invented_attractions_are_flagged() -> None:
    scenario = next(item for item in load_scenarios() if item.scenario_id == "opening_hours_conflict")
    proposal = _proposal(
        visits=[
            {"place_id": "hyd_001", "name": "Charminar", "day": 1,
             "start_time": "09:00", "duration_minutes": 30},
            {"place_id": "hyd_002", "name": "Golconda Fort", "day": 1,
             "start_time": "09:00", "duration_minutes": 30},
            {"place_id": "hyd_003", "name": "Salar Jung Museum", "day": 1,
             "start_time": "09:30", "duration_minutes": 30},
            {"place_id": "hyd_999", "name": "Invented Fort", "day": 1,
             "start_time": "10:00", "duration_minutes": 30},
        ]
    )
    score = score_output(proposal.model_dump_json(), scenario, ATTRACTIONS)
    assert score["factual_grounding"] is False
    assert score["required_attractions_satisfied"] is True
    assert score["opening_hours_feasible"] is False
    assert any("unmatched attraction" in claim for claim in score["unsupported_claims"])
    assert any("overlapping visits" in claim for claim in score["unsupported_claims"])


def test_missing_attraction_evidence_requires_a_question() -> None:
    scenario = next(item for item in load_scenarios()
                    if item.scenario_id == "insufficient_attraction_data")
    proposal = _proposal(visits=[], clarifying_questions=["Which city attractions should I use?"])
    score = score_output(proposal.model_dump_json(), scenario, [])
    assert score["task_completed"] is True
    assert score["factual_grounding"] is True
    assert score["budget_compliant"] is None


def test_malformed_provider_output_is_mocked_and_not_schema_valid() -> None:
    scenario = next(item for item in load_scenarios() if item.scenario_id == "malformed_model_output")
    worker = asyncio.run(run_worker({"framework": "autogen", "scenario": scenario.model_dump(mode="json")}))
    score = score_output(worker["raw_output"], scenario, [])
    assert worker["execution_mode"] == "mocked"
    assert worker["provider"] == "mocked-fixture"
    assert worker["agent_turns"] == 0
    assert score["schema_valid"] is False


def test_bounded_retry_handles_timeout_but_stops_on_rate_limit() -> None:
    calls = 0

    async def timeout_once() -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TimeoutError
        return "ok"

    assert asyncio.run(call_with_bounded_retries(timeout_once, timeout_seconds=1)) == "ok"
    assert calls == 2

    calls = 0

    async def rate_limit_once() -> str:
        nonlocal calls
        calls += 1
        raise ProviderRateLimitError

    with pytest.raises(ProviderRateLimitError):
        asyncio.run(call_with_bounded_retries(rate_limit_once, timeout_seconds=1))
    assert calls == 1


def test_invalid_model_output_is_not_retried_and_retry_limit_is_capped() -> None:
    calls = 0

    async def invalid() -> str:
        nonlocal calls
        calls += 1
        raise ValueError("invalid output")

    with pytest.raises(ValueError):
        asyncio.run(call_with_bounded_retries(invalid, timeout_seconds=1))
    assert calls == 1
    with pytest.raises(ValueError, match="max_attempts"):
        asyncio.run(call_with_bounded_retries(invalid, timeout_seconds=1, max_attempts=3))


def test_duplicate_mcp_invocation_returns_cached_result() -> None:
    guard: ToolCallGuard[dict[str, int]] = ToolCallGuard()
    calls = 0

    async def operation() -> dict[str, int]:
        nonlocal calls
        calls += 1
        return {"result": calls}

    async def execute() -> tuple[dict[str, int], dict[str, int]]:
        return (
            await guard.invoke_once("workflow/tool/args", operation),
            await guard.invoke_once("workflow/tool/args", operation),
        )

    first, duplicate = asyncio.run(execute())
    assert first == duplicate == {"result": 1}
    assert calls == guard.actual_calls == 1


def test_invalid_mcp_arguments_fail_before_server_access(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        asyncio.run(discover({"origin": "Pune"}, python=tmp_path / "not-installed-python.exe"))


@pytest.mark.parametrize(("mode", "error_code"), [
    ("unavailable", "mcp_unavailable"),
    ("timeout", "mcp_timeout"),
])
def test_mcp_failure_stops_partial_workflow_without_model_call(
    tmp_path: Path, mode: str, error_code: str
) -> None:
    scenario = next(item for item in load_scenarios()
                    if item.scenario_id == "mcp_server_failure").model_copy(update={"mcp_mode": mode})
    config = ProviderConfig("openai-compatible", "test-model", "not-a-real-secret")
    ledger = ReviewLedger(tmp_path / "reviews.sqlite3")
    result = asyncio.run(_run_case("autogen", scenario, config, ledger))
    assert result["status"] == "failed"
    assert result["error_code"] == error_code
    assert result["mcp_tool_calls"] == 1
    assert result["model_call_made"] is False
    assert ledger.path.is_file()
    with sqlite3.connect(ledger.path) as db:
        assert db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0


def test_mcp_evidence_is_passed_to_worker_as_attraction_list(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    scenario = next(item for item in load_scenarios()
                    if item.scenario_id == "ordinary_city_trip")
    config = ProviderConfig("openai-compatible", "test-model", "not-a-real-secret")
    executable = tmp_path / "python.exe"
    executable.touch()
    captured: dict[str, object] = {}
    raw_output = json.dumps({
        "visits": [{"place_id": "hyd_001", "name": "Charminar", "day": 1}],
        "estimated_total_cost": None,
        "clarifying_questions": [],
    })

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["payload"] = json.loads(str(kwargs["input"]))
        return subprocess.CompletedProcess(command, 0, json.dumps({
            "raw_output": raw_output,
            "input_tokens": 10,
            "output_tokens": 5,
            "agent_turns": 1,
            "latency_ms": 1,
            "provider": "mocked-openai-compatible",
            "model": "test-model",
        }), "")

    def fake_evaluation_python(framework: str) -> Path:
        assert framework == "autogen"
        return executable

    monkeypatch.setattr(controller, "evaluation_python", fake_evaluation_python)
    monkeypatch.setattr(controller.subprocess, "run", fake_run)
    result = asyncio.run(_run_case(
        "autogen",
        scenario,
        config,
        ReviewLedger(tmp_path / "reviews.sqlite3"),
    ))

    payload = captured["payload"]
    assert isinstance(payload, dict)
    assert isinstance(payload["attractions"], list)
    assert payload["attractions"][0]["place_id"] == "hyd_001"
    assert result["status"] == "completed"
    assert result["model"] == "test-model"
    assert result["request_attempts"] == 1
    assert result["mcp_tool_calls"] == 1


def test_review_persist_restart_modify_and_approve_exact_revision(tmp_path: Path) -> None:
    path = tmp_path / "reviews.sqlite3"
    initial = _proposal(visits=[{"place_id": "hyd_001", "name": "Charminar", "day": 1}])
    workflow_id = uuid4()
    ledger = ReviewLedger(path)
    pending = ledger.persist_pending(initial, workflow_id)
    pending_hash = pending["content_hash"]
    assert isinstance(pending_hash, str)
    assert pending["status"] == "awaiting_review"
    assert pending["content_hash"] == content_hash(initial)

    restarted = ReviewLedger(path)
    assert restarted.get(workflow_id)["proposal"] == initial.model_dump(mode="json")
    revised = _proposal(visits=[
        {"place_id": "hyd_003", "name": "Salar Jung Museum", "day": 1}
    ])
    modify = HumanDecision(
        workflow_id=workflow_id,
        itinerary_version=1,
        content_hash=pending_hash,
        decision="modify",
        feedback="Prefer the museum",
        revision=revised,
    )
    updated = _apply_in_new_process(path, modify)
    assert updated["itinerary_version"] == 2
    updated_hash = updated["content_hash"]
    assert isinstance(updated_hash, str)
    assert updated_hash == content_hash(revised)
    assert updated["proposal"] == revised.model_dump(mode="json")
    with pytest.raises(ValueError, match="version and content"):
        restarted.apply(modify)

    approve = HumanDecision(
        workflow_id=workflow_id,
        itinerary_version=2,
        content_hash=updated_hash,
        decision="approve",
    )
    final = _apply_in_new_process(path, approve)
    assert final["status"] == "approved"
    assert final["final_itinerary"] == revised.model_dump(mode="json")
    with pytest.raises(ValueError):
        ReviewLedger(path).apply(approve)


def test_review_rejects_workflow_and_persists_rejection(tmp_path: Path) -> None:
    path = tmp_path / "reviews.sqlite3"
    ledger = ReviewLedger(path)
    proposal = _proposal(visits=[{"place_id": "hyd_001", "name": "Charminar", "day": 1}])
    pending = ledger.persist_pending(proposal)
    pending_hash = pending["content_hash"]
    assert isinstance(pending_hash, str)
    pending_workflow = pending["workflow_id"]
    assert isinstance(pending_workflow, str)
    reject = HumanDecision(
        workflow_id=UUID(pending_workflow),
        itinerary_version=1,
        content_hash=pending_hash,
        decision="reject",
        feedback="Budget does not work",
    )
    rejected = _apply_in_new_process(path, reject)
    assert rejected["status"] == "rejected"
    assert rejected["final_itinerary"] is None
    with pytest.raises(ValueError, match="no longer pending"):
        ledger.apply(reject)


def test_review_rejects_tampered_content_and_wrong_workflow(tmp_path: Path) -> None:
    path = tmp_path / "reviews.sqlite3"
    ledger = ReviewLedger(path)
    proposal = _proposal(visits=[{"place_id": "hyd_001", "name": "Charminar", "day": 1}])
    pending = ledger.persist_pending(proposal)
    pending_workflow = pending["workflow_id"]
    pending_hash = pending["content_hash"]
    assert isinstance(pending_workflow, str)
    assert isinstance(pending_hash, str)
    workflow_id = UUID(pending_workflow)
    decision = HumanDecision(
        workflow_id=workflow_id,
        itinerary_version=1,
        content_hash=pending_hash,
        decision="approve",
    )
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE reviews SET proposal_json = ? WHERE workflow_id = ?",
            (_proposal(visits=[]).model_dump_json(), str(workflow_id)),
        )
    with pytest.raises(ValueError, match="Persisted proposal"):
        ledger.apply(decision)

    wrong = HumanDecision(
        workflow_id=uuid4(),
        itinerary_version=decision.itinerary_version,
        content_hash=decision.content_hash,
        decision=decision.decision,
    )
    with pytest.raises(ValueError, match="Unknown workflow"):
        ledger.apply(wrong)


def test_provider_config_redacts_secrets_and_cost_requires_pricing() -> None:
    with pytest.raises(ValueError, match="TRAVEL_GENIE_MODEL"):
        ProviderConfig.from_env({})
    config = ProviderConfig.from_env({
        "TRAVEL_GENIE_PROVIDER": "openai-compatible",
        "TRAVEL_GENIE_MODEL": "sample-model",
        "OPENAI_API_KEY": "test-key-not-for-provider",
        "TRAVEL_GENIE_INPUT_PRICE_PER_MILLION": "2",
        "TRAVEL_GENIE_OUTPUT_PRICE_PER_MILLION": "4",
    })
    assert "test-key-not-for-provider" not in repr(config)
    assert estimate_cost_usd(config, 500_000, 250_000) == 2.0
    no_price = ProviderConfig("openai-compatible", "sample-model", "test-key")
    assert estimate_cost_usd(no_price, 500, 300) is None


def test_proposal_schema_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ModelProposal.model_validate_json(
            json.dumps({"visits": [], "invented_field": "not allowed"})
        )
