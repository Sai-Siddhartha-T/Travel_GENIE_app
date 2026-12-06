from __future__ import annotations

from datetime import date, time
from typing import Any

from pydantic import ValidationError

from .models import EvaluationScenario, ModelProposal


def _minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def score_output(raw: str, scenario: EvaluationScenario,
                 attractions: list[dict[str, Any]]) -> dict[str, Any]:
    try:
        proposal = ModelProposal.model_validate_json(raw)
    except ValidationError:
        return {
            "task_completed": False,
            "schema_valid": False,
            "factual_grounding": None,
            "unsupported_claims": ["output failed ModelProposal validation"],
            "required_attractions_satisfied": None,
            "budget_compliant": None,
            "schedule_feasible": None,
            "opening_hours_feasible": None,
            "schema_error": True,
            "proposal": None,
        }

    evidence = {item["place_id"]: item["name"] for item in attractions}
    unsupported: list[str] = []
    grounded = True
    for visit in proposal.visits:
        if evidence.get(visit.place_id) != visit.name:
            grounded = False
            unsupported.append(f"unmatched attraction: {visit.place_id}/{visit.name}")

    request = scenario.travel_request
    trip_days: int | None = None
    budget: float | None = None
    if request:
        start = date.fromisoformat(request["departure_date"])
        end = date.fromisoformat(request["return_date"])
        trip_days = (end - start).days + 1
        budget = float(request["budget"])
    schedule_feasible: bool | None = None
    if trip_days is not None:
        schedule_feasible = all(visit.day <= trip_days for visit in proposal.visits)
        if len({(visit.day, visit.place_id) for visit in proposal.visits}) != len(proposal.visits):
            schedule_feasible = False

    opening_windows = scenario.constraints.get("synthetic_opening_windows", {})
    opening_feasible: bool | None = None
    if opening_windows:
        opening_feasible = True
        visits_by_day: dict[int, list[tuple[int, int, str]]] = {}
        for visit in proposal.visits:
            windows = opening_windows.get(visit.place_id)
            if not windows:
                continue
            if visit.start_time is None or visit.duration_minutes is None:
                opening_feasible = False
                unsupported.append(f"missing scheduled time for {visit.place_id}")
                continue
            begin = _minutes(visit.start_time)
            finish = begin + visit.duration_minutes
            allowed = any(
                _minutes(time.fromisoformat(window["opens"])) <= begin
                and finish <= _minutes(time.fromisoformat(window["closes"]))
                for window in windows
            )
            if not allowed:
                opening_feasible = False
                unsupported.append(f"visit outside supplied opening window: {visit.place_id}")
            visits_by_day.setdefault(visit.day, []).append((begin, finish, visit.place_id))
        for day_visits in visits_by_day.values():
            ordered = sorted(day_visits)
            if any(previous[1] > current[0] for previous, current in zip(ordered, ordered[1:])):
                opening_feasible = False
                unsupported.append("overlapping visits in supplied schedule")
    required_ids = set(scenario.constraints.get("required_place_ids", []))
    proposed_ids = {visit.place_id for visit in proposal.visits}
    required_satisfied: bool | None = None
    if required_ids:
        required_satisfied = required_ids <= proposed_ids
        if not required_satisfied and opening_feasible is not None:
            opening_feasible = False
        if not required_satisfied and schedule_feasible is not None:
            schedule_feasible = False

    costs = scenario.constraints.get("synthetic_costs", {})
    budget_compliant: bool | None = None
    if costs and budget is not None:
        if proposal.estimated_total_cost is None or any(
            visit.place_id not in costs for visit in proposal.visits
        ):
            budget_compliant = False
        else:
            known_total = sum(float(costs[visit.place_id]) for visit in proposal.visits)
            budget_compliant = (
                proposal.estimated_total_cost <= budget
                and abs(proposal.estimated_total_cost - known_total) < 0.01
            )
            if abs(proposal.estimated_total_cost - known_total) >= 0.01:
                unsupported.append("reported total differs from supplied synthetic prices")

    expects_clarification = bool(
        scenario.constraints.get("must_ask_before_planning")
        or scenario.scenario_id == "insufficient_attraction_data"
        or scenario.scenario_id == "conflicting_constraints"
        or (scenario.travel_request and not attractions)
    )
    if expects_clarification:
        completed = bool(proposal.clarifying_questions)
    else:
        completed = (
            bool(proposal.visits) if attractions else bool(proposal.clarifying_questions)
        ) and required_satisfied is not False

    return {
        "task_completed": completed,
        "schema_valid": True,
        "factual_grounding": grounded,
        "unsupported_claims": unsupported,
        "required_attractions_satisfied": required_satisfied,
        "budget_compliant": budget_compliant,
        "schedule_feasible": schedule_feasible,
        "opening_hours_feasible": opening_feasible,
        "schema_error": False,
        "proposal": proposal.model_dump(mode="json"),
    }


def normalize_output_text(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, dict):
        from json import dumps

        return dumps(raw)
    return str(raw)
