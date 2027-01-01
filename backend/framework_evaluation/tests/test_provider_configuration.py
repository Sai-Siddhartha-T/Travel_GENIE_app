from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from framework_evaluation import controller, providers
from framework_evaluation.config import (
    ProviderConfig,
    load_evaluation_settings,
    provider_config_for,
)
from framework_evaluation.providers import classify_provider_error, run_provider_preflight
from framework_evaluation.reliability import call_with_bounded_retries
from framework_evaluation.scenarios import load_scenarios


class FakeResponse:
    def __init__(self, value: dict[str, Any], headers: dict[str, str] | None = None) -> None:
        self.payload = json.dumps(value).encode("utf-8")
        self.headers = headers or {}

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.payload


def test_provider_configuration_preserves_exact_model_order() -> None:
    settings = load_evaluation_settings()
    assert settings.providers["groq"].models == (
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
    )
    assert settings.providers["gemini"].models == (
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
    )
    assert settings.providers["ollama"].models == ("llama3:latest",)
    assert settings.default_provider == "ollama"
    assert settings.max_scenarios_per_framework_provider == 5
    assert settings.max_preflight_requests_per_model == 3
    assert settings.max_parallel_live_requests == 1


def test_provider_configs_select_exact_primary_and_redact_credentials() -> None:
    settings = load_evaluation_settings()
    groq = provider_config_for(
        settings.providers["groq"],
        settings.providers["groq"].primary_model,
        {"GROQ_API_KEY": "groq-test-secret"},
    )
    gemini = provider_config_for(
        settings.providers["gemini"],
        settings.providers["gemini"].primary_model,
        {"GEMINI_API_KEY": "gemini-test-secret"},
    )
    ollama = provider_config_for(
        settings.providers["ollama"],
        settings.providers["ollama"].primary_model,
        {"OLLAMA_BASE_URL": "http://localhost:11434"},
        capabilities={"function_calling": True, "structured_output": True},
    )
    assert (groq.provider, groq.model) == ("groq", "openai/gpt-oss-120b")
    assert (gemini.provider, gemini.model) == ("gemini", "gemini-3.8-flash")
    assert (ollama.provider, ollama.model, ollama.base_url) == (
        "ollama", "llama3:latest", "http://localhost:11434/v1"
    )
    assert "groq-test-secret" not in repr(groq)
    assert "gemini-test-secret" not in repr(gemini)
    assert ollama.api_key == "ollama"


def test_provider_config_requires_cloud_credentials_and_local_ollama_url() -> None:
    settings = load_evaluation_settings()
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        provider_config_for(
            settings.providers["groq"],
            settings.providers["groq"].primary_model,
            {},
        )
    with pytest.raises(ValueError, match="local HTTP endpoint"):
        provider_config_for(
            settings.providers["ollama"],
            settings.providers["ollama"].primary_model,
            {"OLLAMA_BASE_URL": "http://localhost.attacker.example"},
        )
    with pytest.raises(ValueError, match="not in the provider"):
        provider_config_for(
            settings.providers["groq"], "different-model", {"GROQ_API_KEY": "test"}
        )


def test_remote_preflight_checks_gemini_model_list_without_exposing_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = load_evaluation_settings()

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        assert request.get_method() == "GET"
        assert request.get_header("X-goog-api-key") == "gemini-secret"
        return FakeResponse({
            "models": [
                {"name": f"models/{model}"}
                for model in settings.providers["gemini"].models
            ]
        }, {"x-ratelimit-remaining-requests": "8"})

    monkeypatch.setattr(providers, "urlopen", fake_urlopen)
    report = run_provider_preflight(
        settings.providers["gemini"],
        {
            "GEMINI_API_KEY": "gemini-secret",
            "GEMINI_FREE_TIER_CONFIRMED": "true",
        },
        remote=True,
    )
    assert report["ready_for_evaluation"] is True
    assert report["inference_requests"] == 0
    assert report["metadata_requests"] == 1
    assert report["rate_limit_headers"]["x-ratelimit-remaining-requests"] == "8"
    assert set(report["model_capabilities"]) == set(settings.providers["gemini"].models)
    assert "gemini-secret" not in json.dumps(report)


def test_missing_credentials_and_missing_ollama_model_do_not_call_inference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = load_evaluation_settings()
    requests: list[str] = []

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        requests.append(request.full_url)
        assert request.get_method() == "GET"
        return FakeResponse({"models": []})

    monkeypatch.setattr(providers, "urlopen", fake_urlopen)
    missing_key = run_provider_preflight(
        settings.providers["groq"], {}, remote=True
    )
    ollama = run_provider_preflight(
        settings.providers["ollama"],
        {"OLLAMA_BASE_URL": "http://localhost:11434"},
        remote=True,
    )
    assert missing_key["metadata_requests"] == 0
    assert missing_key["preflight_error"] == "missing_GROQ_API_KEY"
    assert ollama["model_access"]["llama3:latest"] == "missing"
    assert ollama["inference_requests"] == 0
    assert len(requests) == 1
    assert all("/api/tags" in url for url in requests)


def test_ollama_preflight_blocks_unverified_tool_calling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = load_evaluation_settings()

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        if request.full_url.endswith("/api/tags"):
            return FakeResponse({"models": [{"name": "llama3:latest"}]})
        assert request.get_method() == "POST"
        return FakeResponse({"capabilities": ["completion"]})

    monkeypatch.setattr(providers, "urlopen", fake_urlopen)
    report = run_provider_preflight(
        settings.providers["ollama"],
        {"OLLAMA_BASE_URL": "http://localhost:11434"},
        remote=True,
    )
    assert report["capabilities"] == {
        "function_calling": False,
        "structured_output": None,
    }
    assert report["ready_for_evaluation"] is False
    assert report["preflight_error"] == "required_model_capabilities_unverified"


def test_groq_preflight_sends_explicit_user_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = load_evaluation_settings()
    seen_headers: dict[str, str] = {}

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        seen_headers.update({k.lower(): v for k, v in request.header_items()})
        return FakeResponse(
            {"data": [{"id": model} for model in settings.providers["groq"].models]}
        )

    monkeypatch.setattr(providers, "urlopen", fake_urlopen)
    report = run_provider_preflight(
        settings.providers["groq"],
        {"GROQ_API_KEY": "test-key", "GROQ_FREE_TIER_CONFIRMED": "true"},
        remote=True,
    )
    assert seen_headers.get("user-agent", "").startswith("TravelGenie-Eval/")
    assert report["ready_for_evaluation"] is True


def test_provider_error_classification_and_retry_after_are_safe() -> None:
    class ProviderError(Exception):
        def __init__(self, response: Any) -> None:
            super().__init__("provider failure")
            self.response = response

    rate_limit = SimpleNamespace(
        status_code=429,
        headers={
            "retry-after": "13",
            "x-ratelimit-remaining-requests": "0",
            "authorization": "do-not-report",
        },
    )
    permanent = SimpleNamespace(status_code=401, headers={})
    transient = SimpleNamespace(status_code=503, headers={"retry-after": "2"})
    rate_error = ProviderError(rate_limit)
    permanent_error = ProviderError(permanent)
    transient_error = ProviderError(transient)

    assert classify_provider_error(rate_error) == {
        "failure_kind": "rate_limit",
        "error_code": "provider_rate_limit",
        "http_status": 429,
        "retry_after_seconds": 13.0,
        "rate_limit_headers": {
            "retry-after": "13",
            "x-ratelimit-remaining-requests": "0",
        },
    }
    assert classify_provider_error(permanent_error)["failure_kind"] == (
        "invalid_credentials"
    )
    assert classify_provider_error(transient_error)["failure_kind"] == (
        "transient_service_error"
    )


def test_cloud_run_requires_free_tier_confirmation_before_preflight(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fail_if_called(*args: object, **kwargs: object) -> dict[str, Any]:
        raise AssertionError("cloud preflight must not run without free-tier confirmation")

    monkeypatch.setattr(controller, "run_provider_preflight", fail_if_called)
    report = asyncio.run(controller.run_live(
        ["ordinary_city_trip"],
        provider_names=["gemini"],
        framework_names=["autogen"],
        environ={"GEMINI_API_KEY": "unit-test-key"},
        output_path=tmp_path / "latest.json",
        store_path=tmp_path / "evaluation.sqlite3",
    ))
    assert report["execution_mode"] == "not_run"
    assert report["live_calls_authorized"] is False
    assert report["providers"]["gemini"]["preflight"]["metadata_requests"] == 0


def test_bounded_provider_retry_honors_retry_after_and_never_retries_429() -> None:
    class HttpError(Exception):
        def __init__(self, status_code: int, headers: dict[str, str]) -> None:
            super().__init__("provider error")
            self.status_code = status_code
            self.headers = headers

    calls = 0

    async def transient_once() -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise HttpError(503, {"RETRY-AFTER": "0"})
        return "ok"

    assert asyncio.run(call_with_bounded_retries(
        transient_once,
        timeout_seconds=1,
        base_delay_seconds=0,
    )) == "ok"
    assert calls == 2

    calls = 0

    async def rate_limited() -> str:
        nonlocal calls
        calls += 1
        raise HttpError(429, {"Retry-After": "0"})

    with pytest.raises(HttpError):
        asyncio.run(call_with_bounded_retries(
            rate_limited,
            timeout_seconds=1,
            base_delay_seconds=0,
        ))
    assert calls == 1


def test_fallback_uses_gemini_order_and_persists_results(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = load_evaluation_settings()
    scenario = load_scenarios()[0]
    calls: list[str] = []

    def fake_preflight(spec: Any, environ: Any, *, remote: bool = False) -> dict[str, Any]:
        return {
            "provider": spec.name,
            "ready_for_evaluation": True,
            "capabilities": {"function_calling": True, "structured_output": True},
            "metadata_requests": 1,
            "inference_requests": 0,
        }

    async def fake_case(
        framework: str,
        selected_scenario: Any,
        config: ProviderConfig,
        ledger: Any,
        selected_settings: Any,
    ) -> dict[str, Any]:
        del framework, selected_scenario, ledger, selected_settings
        calls.append(config.model)
        if len(calls) < 3:
            return {
                "status": "failed",
                "provider": config.provider,
                "model": config.model,
                "error_code": "provider_temporary_error",
                "failure_kind": "transient_service_error",
                "request_attempts": 2,
                "model_call_made": True,
            }
        return {
            "status": "completed",
            "provider": config.provider,
            "model": config.model,
            "request_attempts": 1,
            "model_call_made": True,
            "schema_valid": True,
            "estimated_model_cost_usd": None,
        }

    monkeypatch.setattr(controller, "run_provider_preflight", fake_preflight)
    monkeypatch.setattr(controller, "_run_case", fake_case)
    monkeypatch.setattr(controller, "RUNTIME_DIR", tmp_path / "runtime")
    env = {
        "GEMINI_API_KEY": "unit-test-key",
        "GEMINI_FREE_TIER_CONFIRMED": "true",
    }
    kwargs = {
        "provider_names": ["gemini"],
        "framework_names": ["autogen"],
        "confirm_free_tier": True,
        "environ": env,
        "output_path": tmp_path / "latest.json",
        "store_path": tmp_path / "evaluation.sqlite3",
    }
    first = asyncio.run(controller.run_live(
        [scenario.scenario_id], **kwargs
    ))
    assert calls == list(settings.providers["gemini"].models)
    result = first["results"][0]
    assert result["model"] == "gemini-3.5-flash-lite"
    assert result["fallback_used"] is True
    assert result["fallback_reason"] == "transient_service_error"
    assert [attempt["model"] for attempt in result["attempt_history"]] == list(
        settings.providers["gemini"].models
    )

    resumed = asyncio.run(controller.run_live(
        [scenario.scenario_id], **kwargs
    ))
    assert len(calls) == 3
    assert resumed["results"][0]["resumed_from_persistent_store"] is True


def test_groq_model_unavailable_selects_configured_backup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = load_evaluation_settings()
    scenario = load_scenarios()[0]
    calls: list[str] = []

    def fake_preflight(spec: Any, environ: Any, *, remote: bool = False) -> dict[str, Any]:
        return {
            "provider": spec.name,
            "ready_for_evaluation": True,
            "capabilities": {"function_calling": True, "structured_output": True},
            "metadata_requests": 1,
            "inference_requests": 0,
        }

    async def fake_case(
        framework: str,
        selected_scenario: Any,
        config: ProviderConfig,
        ledger: Any,
        selected_settings: Any,
    ) -> dict[str, Any]:
        del framework, selected_scenario, ledger, selected_settings
        calls.append(config.model)
        if len(calls) == 1:
            return {
                "status": "failed",
                "provider": config.provider,
                "model": config.model,
                "error_code": "provider_model_unavailable",
                "failure_kind": "model_unavailable",
                "request_attempts": 1,
                "model_call_made": True,
            }
        return {
            "status": "completed",
            "provider": config.provider,
            "model": config.model,
            "request_attempts": 1,
            "model_call_made": True,
            "schema_valid": True,
        }

    monkeypatch.setattr(controller, "run_provider_preflight", fake_preflight)
    monkeypatch.setattr(controller, "_run_case", fake_case)
    monkeypatch.setattr(controller, "RUNTIME_DIR", tmp_path / "runtime")
    report = asyncio.run(controller.run_live(
        [scenario.scenario_id],
        provider_names=["groq"],
        framework_names=["autogen"],
        confirm_free_tier=True,
        environ={
            "GROQ_API_KEY": "unit-test-key",
            "GROQ_FREE_TIER_CONFIRMED": "true",
        },
        output_path=tmp_path / "latest.json",
        store_path=tmp_path / "evaluation.sqlite3",
    ))
    result = report["results"][0]
    assert calls == list(settings.providers["groq"].models)
    assert result["model"] == "openai/gpt-oss-20b"
    assert result["fallback_used"] is True
    assert result["fallback_reason"] == "model_unavailable"


def test_rate_limit_stops_fallback_and_remaining_provider_cases(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[str] = []

    def fake_preflight(spec: Any, environ: Any, *, remote: bool = False) -> dict[str, Any]:
        return {
            "provider": spec.name,
            "ready_for_evaluation": True,
            "capabilities": {"function_calling": True, "structured_output": True},
            "metadata_requests": 1,
            "inference_requests": 0,
        }

    async def fake_case(
        framework: str,
        scenario: Any,
        config: ProviderConfig,
        ledger: Any,
        settings: Any,
    ) -> dict[str, Any]:
        del framework, scenario, ledger, settings
        calls.append(config.model)
        return {
            "status": "failed",
            "provider": config.provider,
            "model": config.model,
            "error_code": "provider_rate_limit",
            "failure_kind": "rate_limit",
            "request_attempts": 1,
            "model_call_made": True,
            "retry_after_seconds": 30,
            "rate_limit_headers": {"x-ratelimit-remaining-requests": "0"},
        }

    monkeypatch.setattr(controller, "run_provider_preflight", fake_preflight)
    monkeypatch.setattr(controller, "_run_case", fake_case)
    monkeypatch.setattr(controller, "RUNTIME_DIR", tmp_path / "runtime")
    report = asyncio.run(controller.run_live(
        ["ordinary_city_trip", "strict_budget"],
        provider_names=["groq"],
        framework_names=["autogen"],
        confirm_free_tier=True,
        environ={
            "GROQ_API_KEY": "unit-test-key",
            "GROQ_FREE_TIER_CONFIRMED": "true",
        },
        output_path=tmp_path / "latest.json",
        store_path=tmp_path / "evaluation.sqlite3",
    ))
    assert calls == ["openai/gpt-oss-120b"]
    assert report["providers"]["groq"]["rate_limit_responses"] == 1
    assert report["results"][1]["status"] == "not_run_provider_quota_exhausted"


def test_dry_run_shows_request_budget_without_preflight(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fail_if_called(*args: object, **kwargs: object) -> None:
        raise AssertionError("dry-run must not contact a provider")

    monkeypatch.setattr(controller, "run_provider_preflight", fail_if_called)
    report = asyncio.run(controller.run_live(
        provider_names=["gemini"],
        dry_run=True,
        output_path=tmp_path / "latest.json",
    ))
    plan = report["provider_plan"]["gemini"]
    assert report["execution_mode"] == "dry_run"
    assert plan["framework_provider_configurations"] == 15
    assert plan["expected_primary_model_requests"] == 15
    assert plan["maximum_model_requests_with_fallback_and_retries"] == 90
    assert report["live_calls_authorized"] is False
