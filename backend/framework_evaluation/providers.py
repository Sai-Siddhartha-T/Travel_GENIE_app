from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .config import ProviderSpec


_RATE_LIMIT_HEADERS = {
    "retry-after",
    "x-ratelimit-limit-requests",
    "x-ratelimit-limit-tokens",
    "x-ratelimit-remaining-requests",
    "x-ratelimit-remaining-tokens",
    "x-ratelimit-reset-requests",
    "x-ratelimit-reset-tokens",
}


def _exception_chain(exc: BaseException) -> list[BaseException]:
    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and current not in chain and len(chain) < 6:
        chain.append(current)
        current = current.__cause__ or current.__context__
    return chain


def _response_status(exc: BaseException) -> int | None:
    for candidate in _exception_chain(exc):
        status = getattr(candidate, "status_code", None)
        if status is None:
            status = getattr(candidate, "code", None)
        if isinstance(status, int):
            return status
        response = getattr(candidate, "response", None)
        status = getattr(response, "status_code", None)
        if isinstance(status, int):
            return status
    return None


def _response_headers(exc: BaseException) -> Mapping[str, str]:
    for candidate in _exception_chain(exc):
        response = getattr(candidate, "response", None)
        headers = getattr(response, "headers", None)
        if headers is None:
            headers = getattr(candidate, "headers", None)
        if isinstance(headers, Mapping):
            return headers
        if headers is not None and callable(getattr(headers, "items", None)):
            return dict(headers.items())
    return {}


def safe_rate_limit_headers(headers: Mapping[str, str]) -> dict[str, str]:
    safe: dict[str, str] = {}
    for name, value in headers.items():
        normalized = str(name).casefold()
        if normalized in _RATE_LIMIT_HEADERS or normalized.startswith("x-goog-quota-"):
            safe[normalized] = str(value)
    return safe


def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value)
        return max(0.0, seconds)
    except ValueError:
        try:
            when = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        current = now or datetime.now(timezone.utc)
        return max(0.0, (when - current).total_seconds())


def classify_provider_error(exc: BaseException) -> dict[str, Any]:
    status = _response_status(exc)
    headers = safe_rate_limit_headers(_response_headers(exc))
    retry_after = parse_retry_after(headers.get("retry-after"))
    names = {type(item).__name__.casefold() for item in _exception_chain(exc)}

    if status == 429 or any("ratelimit" in name or "rate_limit" in name for name in names):
        kind, code = "rate_limit", "provider_rate_limit"
    elif status in {401, 403}:
        kind, code = "invalid_credentials", "provider_authentication_failed"
    elif status == 404:
        kind, code = "model_unavailable", "provider_model_unavailable"
    elif status == 400:
        kind, code = "malformed_request", "provider_malformed_request"
    elif status == 408 or (status is not None and 500 <= status <= 599):
        kind, code = "transient_service_error", "provider_temporary_error"
    elif any(
        isinstance(item, TimeoutError) or "timeout" in type(item).__name__.casefold()
        for item in _exception_chain(exc)
    ):
        kind, code = "timeout", "provider_timeout"
    elif any(
        isinstance(item, (URLError, ConnectionError, OSError))
        or "connection" in type(item).__name__.casefold()
        for item in _exception_chain(exc)
    ):
        kind, code = "transient_service_error", "provider_temporary_error"
    else:
        kind, code = "provider_error", "provider_or_framework_error"

    return {
        "failure_kind": kind,
        "error_code": code,
        "http_status": status,
        "retry_after_seconds": retry_after,
        "rate_limit_headers": headers,
    }


def _local_base_url(spec: ProviderSpec, environ: Mapping[str, str]) -> str:
    base_url = environ.get("OLLAMA_BASE_URL", spec.base_url).rstrip("/")
    parsed = urlparse(base_url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.path not in {"", "/"}
    ):
        raise ValueError("OLLAMA_BASE_URL must point to a local HTTP endpoint")
    return base_url


def _json_request(
    method: str,
    url: str,
    *,
    headers: Mapping[str, str] | None = None,
    body: dict[str, Any] | None = None,
    timeout_seconds: float,
) -> tuple[dict[str, Any], Mapping[str, str]]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    merged_headers = {"User-Agent": "TravelGenie-Eval/1.0", "Accept": "application/json"}
    if headers:
        merged_headers.update(headers)
    request = Request(url, data=data, headers=merged_headers, method=method)
    with urlopen(request, timeout=timeout_seconds) as response:
        result = json.loads(response.read().decode("utf-8"))
        if not isinstance(result, dict):
            raise ValueError("Provider metadata response must be a JSON object")
        return result, dict(response.headers.items())


def _availability(
    models: tuple[str, ...], ids: set[str]
) -> dict[str, bool]:
    return {model: model in ids for model in models}


def run_provider_preflight(
    spec: ProviderSpec,
    environ: Mapping[str, str],
    *,
    remote: bool = False,
    timeout_seconds: float = 10.0,
) -> dict[str, Any]:
    credentials_configured = (
        True if spec.local else bool(environ.get(spec.api_key_env or "", "").strip())
    )
    attested = (
        True if spec.local
        else environ.get(spec.free_tier_confirmation_env or "", "").casefold() == "true"
    )
    configured_capabilities = {
        model: {
            name: value if isinstance(value, bool) else None
            for name, value in spec.model_capabilities.get(
                model, spec.capabilities
            ).items()
        }
        for model in spec.models
    }
    report: dict[str, Any] = {
        "provider": spec.name,
        "enabled": spec.enabled,
        "configured_models": list(spec.models),
        "credentials_configured": credentials_configured,
        "free_tier_status": (
            "local_no_provider_billing"
            if spec.local
            else (
                "account_holder_attested_provider_unverified"
                if attested else "account_status_unverified"
            )
        ),
        "free_tier_documentation": spec.free_tier_documentation,
        "free_tier_attested": attested,
        "metadata_requests": 0,
        "inference_requests": 0,
        "model_access": {model: "not_checked" for model in spec.models},
        "model_capabilities": configured_capabilities,
        "capabilities": configured_capabilities.get(spec.primary_model, {}),
        "capability_source": spec.capability_source,
        "rate_limit_headers": {},
        "preflight_error": None,
        "ready_for_evaluation": False,
    }

    if not spec.enabled:
        report["preflight_error"] = "provider_disabled"
        return report
    if not remote:
        report["preflight_error"] = "remote_access_not_checked"
        return report
    if not credentials_configured:
        report["preflight_error"] = (
            "local_ollama_does_not_require_api_key"
            if spec.local else f"missing_{spec.api_key_env}"
        )
        return report

    try:
        if spec.local:
            base_url = _local_base_url(spec, environ)
            data, headers = _json_request(
                "GET", f"{base_url}/api/tags", timeout_seconds=timeout_seconds
            )
            report["metadata_requests"] += 1
            entries = data.get("models", [])
            installed = {
                item.get("name", item.get("model"))
                for item in entries if isinstance(item, dict)
            } if isinstance(entries, list) else set()
            report["model_access"] = {
                model: "available" if model in installed else "missing"
                for model in spec.models
            }
            report["rate_limit_headers"] = safe_rate_limit_headers(headers)
            primary_installed = report["model_access"][spec.primary_model] == "available"
            if primary_installed:
                details, show_headers = _json_request(
                    "POST",
                    f"{base_url}/api/show",
                    headers={"Content-Type": "application/json"},
                    body={"model": spec.primary_model},
                    timeout_seconds=timeout_seconds,
                )
                report["metadata_requests"] += 1
                report["rate_limit_headers"].update(safe_rate_limit_headers(show_headers))
                model_capabilities = details.get("capabilities")
                if isinstance(model_capabilities, list):
                    report["model_capabilities"][spec.primary_model] = {
                        "function_calling": "tools" in model_capabilities,
                        # Ollama /api/show does not expose a JSON-schema capability flag.
                        "structured_output": None,
                    }
                else:
                    report["model_capabilities"][spec.primary_model] = {
                        "function_calling": None,
                        "structured_output": None,
                    }
                report["capabilities"] = report["model_capabilities"][spec.primary_model]
        elif spec.name == "groq":
            data, headers = _json_request(
                "GET",
                f"{spec.base_url.rstrip('/')}/models",
                headers={"Authorization": f"Bearer {environ[spec.api_key_env or '']}"},
                timeout_seconds=timeout_seconds,
            )
            report["metadata_requests"] += 1
            entries = data.get("data", [])
            ids = {
                item.get("id") for item in entries if isinstance(item, dict)
            } if isinstance(entries, list) else set()
            report["model_access"] = {
                model: "available" if model in ids else "missing"
                for model in spec.models
            }
            report["rate_limit_headers"] = safe_rate_limit_headers(headers)
        else:
            data, headers = _json_request(
                "GET",
                "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
                headers={"x-goog-api-key": environ[spec.api_key_env or ""]},
                timeout_seconds=timeout_seconds,
            )
            report["metadata_requests"] += 1
            entries = data.get("models", [])
            ids = {
                str(item.get("name", "")).removeprefix("models/")
                for item in entries if isinstance(item, dict)
            } if isinstance(entries, list) else set()
            report["model_access"] = {
                model: "available" if model in ids else "missing"
                for model in spec.models
            }
            report["rate_limit_headers"] = safe_rate_limit_headers(headers)
    except HTTPError as exc:
        report["metadata_requests"] += 1
        failure = classify_provider_error(exc)
        report["preflight_error"] = failure["error_code"]
        report["http_status"] = failure["http_status"]
        report["retry_after_seconds"] = failure["retry_after_seconds"]
        report["rate_limit_headers"] = failure["rate_limit_headers"]
        if failure["failure_kind"] == "rate_limit":
            report["provider_stopped_for_rate_limit"] = True
        return report
    except (URLError, TimeoutError, ConnectionError, OSError, ValueError, json.JSONDecodeError) as exc:
        report["metadata_requests"] += 1
        failure = classify_provider_error(exc)
        report["preflight_error"] = failure["error_code"]
        report["http_status"] = failure["http_status"]
        report["retry_after_seconds"] = failure["retry_after_seconds"]
        report["rate_limit_headers"] = failure["rate_limit_headers"]
        return report

    models_available = all(value == "available" for value in report["model_access"].values())
    capabilities_verified = all(
        report["model_capabilities"].get(model, {}).get(name) is True
        for model in spec.models
        for name in ("function_calling", "structured_output")
    )
    report["ready_for_evaluation"] = (
        spec.enabled
        and credentials_configured
        and models_available
        and capabilities_verified
        and (spec.local or attested)
    )
    if not models_available:
        report["preflight_error"] = "one_or_more_configured_models_unavailable"
    elif not capabilities_verified:
        report["preflight_error"] = "required_model_capabilities_unverified"
    elif not spec.local and not attested:
        report["preflight_error"] = "free_tier_account_confirmation_required"
    return report
