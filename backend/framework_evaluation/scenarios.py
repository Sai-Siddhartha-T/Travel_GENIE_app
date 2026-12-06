import json
from pathlib import Path

from .models import EvaluationScenario

DATASET = Path(__file__).with_name("scenarios.json")


def load_scenarios() -> list[EvaluationScenario]:
    raw = json.loads(DATASET.read_text(encoding="utf-8"))
    scenarios = [EvaluationScenario.model_validate(item) for item in raw]
    ids = [scenario.scenario_id for scenario in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique")
    return scenarios
