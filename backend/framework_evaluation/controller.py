from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
from time import perf_counter
from typing import Any
from uuid import uuid4

from .config import (
    EvaluationSettings,
    ProviderConfig,
    ProviderSpec,
    estimate_cost_usd,
    load_evaluation_settings,
    provider_config_for,
)
from .hitl import ReviewLedger
from .mcp_gateway import discover_once
from .models import EvaluationScenario, HumanDecision, ModelProposal
from .providers import run_provider_preflight
from .reliability import ToolCallGuard
from .run_store import EvaluationStore
from .scenarios import load_scenarios
from .scoring import score_output

BACKEND = Path(__file__).resolve().parents[1]
RUNTIME_DIR = Path(__file__).with_name(".runtime")
FRAMEWORKS = ("microsoft_agent_framework", "crewai", "autogen")


def evaluation_python(framework: str) -> Path:
    directory = Path(__file__).with_name(".venvs") / framework
    executable = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    return directory / executable


def _failure(framework: str, scenario: EvaluationScenario, *, code: str,
             mcp_calls: int, provider: str, model: str | None = None,
             elapsed_ms: float = 0.0, model_call_made: bool = False,
             request_attempts: int = 0, failure_kind: str | None = None) -> dict[str, Any]:
    return {
        "framework": framework,
        "scenario_id": scenario.scenario_id,
        "execution_mode": "live",
        "provider": provider,
        "model": model,
        "status": "failed",
        "error_code": code,
        "failure_kind": failure_kind,
        "model_call_made": model_call_made,
        "request_attempts": request_attempts,
        "task_completed": False,
        "schema_valid": None,
        "factual_grounding": None,
        "unsupported_claims": [],
        "budget_compliant": None,
        "schedule_feasible": None,
        "opening_hours_feasible": None,
        "mcp_tool_calls": mcp_calls,
        "agent_turns": 0,
        "input_tokens": None,
        "output_tokens": None,
        "latency_ms": round(elapsed_ms, 3),
        "estimated_model_cost_usd": None,
        "hitl": None,
        "warnings_count": 0,
    }


async def _run_case(
    framework: str,
    scenario: EvaluationScenario,
    config: ProviderConfig,
    ledger: ReviewLedger,
    settings: EvaluationSettings | None = None,
) -> dict[str, Any]:
    total_started = perf_counter()
    attractions: list[dict[str, Any]] = []
    mcp_calls = 0
    mcp_latency_ms = 0.0
    if scenario.travel_request:
        mcp_calls = 1
        if scenario.mcp_mode != "normal":
            code = "mcp_timeout" if scenario.mcp_mode == "timeout" else "mcp_unavailable"
            return _failure(
                framework, scenario, code=code, mcp_calls=mcp_calls,
                provider=config.provider,
            )
        mcp_started = perf_counter()
        try:
            evidence = await discover_once(
                scenario.travel_request,
                f"{uuid4()}:{framework}:{scenario.scenario_id}",
                ToolCallGuard(),
            )
        except TimeoutError:
            return _failure(
                framework, scenario, code="mcp_timeout", mcp_calls=mcp_calls,
                provider=config.provider,
            )
        except Exception:
            return _failure(
                framework, scenario, code="mcp_unavailable", mcp_calls=mcp_calls,
                provider=config.provider,
            )
        attractions = [
            attraction.model_dump(mode="json")
            for attraction in evidence.attractions
        ]
        mcp_latency_ms = (perf_counter() - mcp_started) * 1000

    python = evaluation_python(framework)
    if not python.is_file():
        return _failure(
            framework, scenario, code="evaluation_environment_missing",
            mcp_calls=mcp_calls, provider=config.provider,
        )
    payload = {
        "framework": framework,
        "scenario": scenario.model_dump(mode="json"),
        "attractions": attractions,
    }
    environment = os.environ.copy()
    previous_pythonpath = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = str(BACKEND) + (
        os.pathsep + previous_pythonpath if previous_pythonpath else ""
    )
    for key in ("OPENAI_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "OLLAMA_API_KEY"):
        environment.pop(key, None)
    environment.update({
        "TRAVEL_GENIE_PROVIDER": config.provider,
        "TRAVEL_GENIE_MODEL": config.model,
        "TRAVEL_GENIE_API_KEY": config.api_key,
        "TRAVEL_GENIE_BASE_URL": config.base_url or "",
        "TRAVEL_GENIE_FUNCTION_CALLING": str(config.function_calling).lower(),
        "TRAVEL_GENIE_STRUCTURED_OUTPUT": str(config.structured_output).lower(),
        "TRAVEL_GENIE_MAX_ATTEMPTS": str(
            settings.max_transient_attempts_per_model if settings else 2
        ),
        "TRAVEL_GENIE_RETRY_DELAY_SECONDS": str(
            settings.base_retry_delay_seconds if settings else 1
        ),
        "TRAVEL_GENIE_MAX_RETRY_AFTER_SECONDS": str(
            settings.max_retry_after_seconds if settings else 30
        ),
    })
    try:
        process = subprocess.run(
            [str(python), "-m", "framework_evaluation.worker"],
            cwd=BACKEND,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=(
                config.timeout_seconds
                * (settings.max_transient_attempts_per_model if settings else 2)
                + (settings.max_retry_after_seconds if settings else 30)
                + 10
            ),
            env=environment,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return _failure(
            framework,
            scenario,
            code="framework_worker_timeout",
            mcp_calls=mcp_calls,
            provider=config.provider,
            model=config.model,
            model_call_made=True,
            request_attempts=1,
            failure_kind="unknown_outcome",
            elapsed_ms=(perf_counter() - total_started) * 1000,
        )

    warnings_count = sum(
        1 for line in process.stderr.splitlines() if "warning" in line.casefold()
    )
    worker_result: dict[str, Any] | None = None
    for line in reversed(process.stdout.splitlines()):
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict):
            worker_result = candidate
            break
    if process.returncode != 0 or worker_result is None:
        details = worker_result or {}
        attempts = details.get("request_attempts", 0)
        if not isinstance(attempts, int):
            attempts = 0
        failed = _failure(
            framework,
            scenario,
            code=details.get("error_code", "framework_worker_failed"),
            mcp_calls=mcp_calls,
            provider=config.provider,
            model=config.model if attempts else None,
            model_call_made=attempts > 0,
            request_attempts=attempts,
            failure_kind=details.get("failure_kind"),
            elapsed_ms=(perf_counter() - total_started) * 1000,
        )
        for key in ("http_status", "retry_after_seconds", "rate_limit_headers"):
            if key in details:
                failed[key] = details[key]
        failed["warnings_count"] = warnings_count
        return failed

    score = score_output(worker_result["raw_output"], scenario, attractions)
    workflow = None
    if score["schema_valid"]:
        workflow = ledger.persist_pending(ModelProposal.model_validate(score["proposal"]))
    input_tokens = worker_result.get("input_tokens")
    output_tokens = worker_result.get("output_tokens")
    schema_valid = score["schema_valid"]
    return {
        "framework": framework,
        "scenario_id": scenario.scenario_id,
        "execution_mode": "live",
        "provider": worker_result.get("provider"),
        "model": worker_result.get("model"),
        "status": "completed" if schema_valid else "invalid_model_output",
        "model_call_made": True,
        "request_attempts": worker_result.get("request_attempts", worker_result.get("agent_turns", 1)),
        **{key: value for key, value in score.items() if key != "proposal"},
        "mcp_tool_calls": mcp_calls,
        "mcp_latency_ms": round(mcp_latency_ms, 3),
        "agent_turns": worker_result.get("agent_turns"),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": round((perf_counter() - total_started) * 1000, 3),
        "provider_latency_ms": worker_result.get("latency_ms"),
        "estimated_model_cost_usd": estimate_cost_usd(config, input_tokens, output_tokens),
        "error_code": None if schema_valid else "invalid_model_output",
        "failure_kind": None if schema_valid else "invalid_model_output",
        "cost_estimate_basis": (
            "published_unit_rates_not_invoice_charge"
            if config.provider == "groq" and config.input_price_per_million is not None
            else "not_configured"
        ),
        "hitl": workflow,
        "warnings_count": warnings_count,
    }


def _case_key(spec: ProviderSpec, scenario: EvaluationScenario) -> str:
    payload = {
        "provider": spec.name,
        "models": spec.models,
        "base_url": spec.base_url,
        "capabilities": spec.capabilities,
        "model_capabilities": spec.model_capabilities,
        "model_prices": spec.model_prices,
        "scenario": scenario.model_dump(mode="json"),
        "evaluation_revision": 2,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _write_report(report: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def _request_total(results: list[dict[str, Any]]) -> int:
    total = 0
    for result in results:
        history = result.get("attempt_history")
        if isinstance(history, list):
            total += sum(
                attempt.get("request_attempts", 0)
                for attempt in history
                if isinstance(attempt, dict)
                and isinstance(attempt.get("request_attempts", 0), int)
            )
        else:
            count = result.get("request_attempts", 0)
            if isinstance(count, int):
                total += count
    return total


def _not_run_report(
    provider_names: list[str],
    preflight: dict[str, dict[str, Any]],
    scenario_ids: list[str],
    output_path: Path,
    reason: str,
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "execution_mode": "not_run",
        "live_calls_authorized": False,
        "reason": reason,
        "providers": {
            name: {
                "preflight": preflight.get(name),
                "requests_consumed": 0,
                "rate_limit_responses": 0,
                "results": [],
            }
            for name in provider_names
        },
        "scenario_ids": scenario_ids,
        "results": [],
    }
    _write_report(report, output_path)
    return report


async def run_live(
    scenario_ids: list[str] | None = None,
    output_path: Path | None = None,
    *,
    provider_names: list[str] | None = None,
    framework_names: list[str] | None = None,
    dry_run: bool = False,
    confirm_free_tier: bool = False,
    retry_failed: bool = False,
    retry_unknown_outcome: bool = False,
    environ: dict[str, str] | None = None,
    config_path: Path | None = None,
    store_path: Path | None = None,
) -> dict[str, Any]:
    settings = load_evaluation_settings(config_path)
    env = os.environ if environ is None else environ
    names = provider_names or [settings.default_provider]
    if len(set(names)) != len(names):
        raise ValueError("Provider selection contains duplicates")
    unknown_providers = set(names) - set(settings.providers)
    if unknown_providers:
        raise ValueError(f"Unknown provider(s): {', '.join(sorted(unknown_providers))}")
    disabled = [name for name in names if not settings.providers[name].enabled]
    if disabled:
        raise ValueError(f"Provider(s) disabled in config.yaml: {', '.join(disabled)}")

    frameworks = framework_names or list(FRAMEWORKS)
    if not frameworks or len(set(frameworks)) != len(frameworks):
        raise ValueError("Select one or more distinct frameworks")
    unknown_frameworks = set(frameworks) - set(FRAMEWORKS)
    if unknown_frameworks:
        raise ValueError(f"Unknown framework(s): {', '.join(sorted(unknown_frameworks))}")

    all_scenarios = load_scenarios()
    live_scenarios = [scenario for scenario in all_scenarios if scenario.live_eligible]
    selected = live_scenarios[:settings.max_scenarios_per_framework_provider] if scenario_ids is None else [
        scenario for scenario in all_scenarios if scenario.scenario_id in scenario_ids
    ]
    unknown = set(scenario_ids or []) - {scenario.scenario_id for scenario in all_scenarios}
    if unknown:
        raise ValueError(f"Unknown scenario ID(s): {', '.join(sorted(unknown))}")
    if not selected:
        raise ValueError("No scenarios selected")
    if len(selected) > settings.max_scenarios_per_framework_provider:
        raise ValueError(
            "A run is limited to "
            f"{settings.max_scenarios_per_framework_provider} scenarios per framework-provider configuration"
        )
    if scenario_ids and len({item.scenario_id for item in selected}) != len(scenario_ids):
        raise ValueError("Scenario selection contains duplicate IDs")

    path = output_path or Path(__file__).with_name("results") / "latest.json"
    expected_cases_per_provider = len(frameworks) * len(selected)
    expected_model_calls_per_provider = sum(
        1 for scenario in selected
        if scenario.live_eligible and scenario.mcp_mode == "normal"
    ) * len(frameworks)
    provider_plan = {
        name: {
            "models_in_order": list(settings.providers[name].models),
            "frameworks": frameworks,
            "scenario_ids": [scenario.scenario_id for scenario in selected],
            "framework_provider_configurations": expected_cases_per_provider,
            "expected_primary_model_requests": expected_model_calls_per_provider,
            "maximum_model_requests_with_fallback_and_retries": (
                expected_model_calls_per_provider
                * len(settings.providers[name].models)
                * settings.max_transient_attempts_per_model
            ),
        }
        for name in names
    }
    if dry_run:
        report = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "execution_mode": "dry_run",
            "live_calls_authorized": False,
            "max_parallel_live_requests": settings.max_parallel_live_requests,
            "max_scenarios_per_framework_provider": (
                settings.max_scenarios_per_framework_provider
            ),
            "max_preflight_requests_per_model": settings.max_preflight_requests_per_model,
            "provider_plan": provider_plan,
            "scenario_ids": [scenario.scenario_id for scenario in selected],
            "results": [],
        }
        if output_path is not None:
            _write_report(report, output_path)
        return report

    cloud_without_consent = [
        name for name in names
        if not settings.providers[name].local
        and (
            not confirm_free_tier
            or env.get(settings.providers[name].free_tier_confirmation_env or "", "")
            .casefold() != "true"
        )
    ]
    if cloud_without_consent:
        preflight = {
            name: {
                "provider": name,
                "ready_for_evaluation": False,
                "metadata_requests": 0,
                "inference_requests": 0,
                "preflight_error": "explicit_free_tier_confirmation_required",
                "free_tier_status": "account_status_unverified",
            }
            for name in cloud_without_consent
        }
        return _not_run_report(
            names, preflight, [scenario.scenario_id for scenario in selected], path,
            "Cloud calls require --confirm-free-tier and a provider-specific free-tier attestation.",
        )

    preflight = {
        name: run_provider_preflight(
            settings.providers[name], env, remote=True
        )
        for name in names
    }
    blocked = [name for name in names if not preflight[name]["ready_for_evaluation"]]
    if blocked:
        return _not_run_report(
            names, preflight, [scenario.scenario_id for scenario in selected], path,
            "Preflight blocked evaluation for: " + ", ".join(blocked),
        )

    ledger = ReviewLedger(RUNTIME_DIR / "reviews.sqlite3")
    store = EvaluationStore(store_path or RUNTIME_DIR / "evaluation.sqlite3")
    all_results: list[dict[str, Any]] = []
    provider_reports: dict[str, dict[str, Any]] = {}
    for name in names:
        spec = settings.providers[name]
        provider_results: list[dict[str, Any]] = []
        provider_stopped = False
        for framework in frameworks:
            for scenario in selected:
                if not scenario.live_eligible:
                    provider_results.append({
                        "framework": framework,
                        "scenario_id": scenario.scenario_id,
                        "provider": name,
                        "execution_mode": "mocked_only",
                        "status": "not_run",
                        "reason": "scenario is reserved for deterministic malformed-output injection",
                    })
                    continue
                case_key = _case_key(spec, scenario)
                cached = store.get_case(case_key, framework, scenario.scenario_id)
                if cached is not None and not (
                    retry_failed and cached.get("status") != "completed"
                ):
                    cached["resumed_from_persistent_store"] = True
                    if cached.get("failure_kind") == "rate_limit":
                        provider_stopped = True
                    provider_results.append(cached)
                    all_results.append(cached)
                    continue
                if cached is not None:
                    store.delete_case(case_key, framework, scenario.scenario_id)

                unresolved = store.unresolved_attempts(
                    case_key, framework, scenario.scenario_id
                )
                if unresolved and not (retry_unknown_outcome or retry_failed):
                    raise ValueError(
                        "A previous provider attempt has an unknown outcome; "
                        "refusing to repeat it. Use --retry-failed or "
                        "--retry-unknown-outcome only "
                        "after considering possible duplicate usage."
                    )
                if unresolved:
                    store.mark_unknown(unresolved)
                if provider_stopped:
                    not_run = {
                        "framework": framework,
                        "scenario_id": scenario.scenario_id,
                        "provider": name,
                        "execution_mode": "not_run",
                        "status": "not_run_provider_quota_exhausted",
                        "reason": "provider stopped after an HTTP 429; no fallback or further calls were made",
                        "model_call_made": False,
                    }
                    provider_results.append(not_run)
                    all_results.append(not_run)
                    continue

                attempt_history: list[dict[str, Any]] = []
                final_result: dict[str, Any] | None = None
                for attempt_index, model in enumerate(spec.models, start=1):
                    try:
                        config = provider_config_for(
                            spec,
                            model,
                            env,
                            capabilities=preflight[name].get(
                                "model_capabilities", {}
                            ).get(model, preflight[name]["capabilities"]),
                        )
                    except ValueError as exc:
                        final_result = _failure(
                            framework,
                            scenario,
                            code="provider_configuration_invalid",
                            mcp_calls=0,
                            provider=name,
                            failure_kind="permanent_configuration_error",
                        )
                        final_result["reason"] = str(exc)
                        break
                    attempt_id = store.begin_attempt(
                        case_key, name, framework, scenario.scenario_id, model, attempt_index
                    )
                    result = await _run_case(
                        framework, scenario, config, ledger, settings
                    )
                    request_count = result.get("request_attempts", 0)
                    if not isinstance(request_count, int):
                        request_count = 0
                    store.finish_attempt(
                        attempt_id,
                        request_count=request_count,
                        details={
                            "status": result.get("status"),
                            "error_code": result.get("error_code"),
                            "failure_kind": result.get("failure_kind"),
                            "retry_after_seconds": result.get("retry_after_seconds"),
                        },
                    )
                    history_entry = {
                        "model": model,
                        "status": result.get("status"),
                        "error_code": result.get("error_code"),
                        "failure_kind": result.get("failure_kind"),
                        "request_attempts": request_count,
                        "retry_after_seconds": result.get("retry_after_seconds"),
                        "rate_limit_headers": result.get("rate_limit_headers", {}),
                    }
                    attempt_history.append(history_entry)
                    final_result = result
                    kind = result.get("failure_kind")
                    if kind == "rate_limit":
                        provider_stopped = True
                        break
                    if (
                        result.get("status") == "failed"
                        and kind in {"timeout", "transient_service_error", "model_unavailable"}
                        and attempt_index < len(spec.models)
                    ):
                        continue
                    break

                if final_result is None:
                    raise RuntimeError("Provider attempt loop produced no result")
                final_result["attempt_history"] = attempt_history
                final_result["total_request_attempts"] = sum(
                    entry["request_attempts"] for entry in attempt_history
                )
                final_result["fallback_used"] = len(attempt_history) > 1
                if len(attempt_history) > 1:
                    final_result["fallback_reason"] = attempt_history[-2].get("failure_kind")
                final_result["provider_execution_mode"] = (
                    "live_local" if spec.local else "live_cloud"
                )
                store.save_case(case_key, framework, scenario.scenario_id, final_result)
                provider_results.append(final_result)
                all_results.append(final_result)

                partial_report = {
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "execution_mode": "live",
                    "live_calls_authorized": True,
                    "provider_plan": provider_plan,
                    "providers": {
                        **provider_reports,
                        name: {
                            "preflight": preflight[name],
                            "requests_consumed": _request_total(provider_results),
                            "rate_limit_responses": sum(
                                1 for item in provider_results
                                if item.get("failure_kind") == "rate_limit"
                            ),
                            "results": provider_results,
                        },
                    },
                    "scenario_ids": [scenario_item.scenario_id for scenario_item in selected],
                    "results": all_results,
                }
                _write_report(partial_report, path)

        provider_reports[name] = {
            "preflight": preflight[name],
            "requests_consumed": _request_total(provider_results),
            "rate_limit_responses": sum(
                1 for item in provider_results if item.get("failure_kind") == "rate_limit"
            ),
            "requests_consumed_by_model": {
                model: sum(
                    attempt.get("request_attempts", 0)
                    for item in provider_results
                    for attempt in item.get("attempt_history", [])
                    if attempt.get("model") == model
                )
                for model in spec.models
            },
            "results": provider_results,
        }

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "execution_mode": "live",
        "live_calls_authorized": True,
        "max_parallel_live_requests": settings.max_parallel_live_requests,
        "provider_plan": provider_plan,
        "providers": provider_reports,
        "scenario_ids": [scenario.scenario_id for scenario in selected],
        "results": all_results,
    }
    _write_report(report, path)
    return report


def apply_review(workflow_id: str, version: int, digest: str, decision: str,
                 feedback: str = "", revision: str | None = None) -> dict[str, object]:
    from .models import ModelProposal

    revised_proposal = ModelProposal.model_validate_json(revision) if revision else None
    parsed = HumanDecision.model_validate({
        "workflow_id": workflow_id,
        "itinerary_version": version,
        "content_hash": digest,
        "decision": decision,
        "feedback": feedback,
        "revision": revised_proposal,
    })
    return ReviewLedger(RUNTIME_DIR / "reviews.sqlite3").apply(parsed)
