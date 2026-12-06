from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess
from threading import Thread
from typing import Any

import pytest

from framework_evaluation.controller import BACKEND, FRAMEWORKS, evaluation_python
from framework_evaluation.scenarios import load_scenarios
from framework_evaluation.scoring import score_output

MOCK_RESPONSE = {
    "visits": [{"place_id": "hyd_001", "name": "Charminar", "day": 1}],
    "estimated_total_cost": None,
    "clarifying_questions": [],
}


class MockOpenAIHandler(BaseHTTPRequestHandler):
    requests: list[dict[str, Any]] = []

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length))
        type(self).requests.append(request)
        body = json.dumps({
            "id": "chatcmpl-mock",
            "object": "chat.completion",
            "created": 1,
            "model": request.get("model", "mock-model"),
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": json.dumps(MOCK_RESPONSE)},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 123, "completion_tokens": 45, "total_tokens": 168},
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        del format, args


@pytest.mark.parametrize("framework", FRAMEWORKS)
def test_native_framework_adapter_with_local_mock_provider(framework: str) -> None:
    python = evaluation_python(framework)
    if not python.is_file():
        pytest.skip(f"Install the isolated {framework} environment to run adapter smoke tests")

    MockOpenAIHandler.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockOpenAIHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        scenario = next(item for item in load_scenarios()
                        if item.scenario_id == "ordinary_city_trip")
        payload = {
            "framework": framework,
            "provider_mode": "mocked",
            "scenario": scenario.model_dump(mode="json"),
            "attractions": [
                {"place_id": "hyd_001", "name": "Charminar"},
                {"place_id": "hyd_002", "name": "Golconda Fort"},
                {"place_id": "hyd_003", "name": "Salar Jung Museum"},
            ],
        }
        environment = os.environ.copy()
        environment.update({
            "TRAVEL_GENIE_PROVIDER": "openai-compatible",
            "TRAVEL_GENIE_MODEL": "mock-model",
            "OPENAI_API_KEY": "evaluation-test-key",
            "OPENAI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
        })
        environment["PYTHONPATH"] = str(BACKEND) + (
            os.pathsep + environment["PYTHONPATH"] if environment.get("PYTHONPATH") else ""
        )
        result = subprocess.run(
            [str(python), "-m", "framework_evaluation.worker"],
            cwd=BACKEND,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=70,
            env=environment,
            check=False,
        )
        assert result.returncode == 0, result.stdout
        worker_result = json.loads(result.stdout.splitlines()[-1])
        assert worker_result["execution_mode"] == "mocked"
        assert worker_result["provider"] == "mocked-openai-compatible"
        assert worker_result["model"] == "mock-model"
        assert worker_result["agent_turns"] == 1
        assert worker_result["input_tokens"] == 123
        assert worker_result["output_tokens"] == 45
        assert "evaluation-test-key" not in result.stdout + result.stderr
        assert len(MockOpenAIHandler.requests) == 1
        score = score_output(
            worker_result["raw_output"],
            scenario,
            payload["attractions"],
        )
        assert score["schema_valid"] is True
        assert score["factual_grounding"] is True
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
