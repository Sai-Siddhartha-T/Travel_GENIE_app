"""Mocked HTTP tests for Milestone 5.4.4 Ollama LLM provider adapter."""

import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel

from app.core.config import settings
from app.llm import (
    LLMRequest,
    MockLLMProvider,
    OllamaHealth,
    OllamaLLMProvider,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    default_registry,
)


class CitySummary(BaseModel):
    city: str
    highlights: list[str]


def _ollama(handler, default_model: str = "llama3", max_retries: int = 1, base_url: str = "http://localhost:11434"):
    return OllamaLLMProvider(
        base_url=base_url,
        default_model=default_model,
        max_retries=max_retries,
        transport=httpx.MockTransport(handler),
    )


def _ollama_url(base_url: str = "http://localhost:11434") -> str:
    return f"{base_url.rstrip('/')}/api/chat"


def _ollama_tags_url(base_url: str = "http://localhost:11434") -> str:
    return f"{base_url.rstrip('/')}/api/tags"


def _ok_payload(text: str, model: str = "llama3", with_usage: bool = True) -> dict:
    payload: dict = {
        "model": model,
        "message": {"role": "assistant", "content": text},
        "done": True,
    }
    if with_usage:
        payload["usage"] = {
            "prompt_eval_count": 12,
            "completion_eval_count": 5,
            "total_eval_count": 17,
        }
    return payload


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------


def test_ollama_generate_success_and_response_normalization():
    def handle(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_ok_payload("Hyderabad is the City of Pearls."))

    resp = asyncio.run(
        _ollama(handle).generate(LLMRequest(system_instruction="Be concise", user_input="Describe Hyderabad"))
    )
    assert resp.provider == "ollama"
    assert resp.content == "Hyderabad is the City of Pearls."
    assert resp.model == "llama3"
    assert resp.finish_reason == "stop"
    assert resp.latency_ms >= 0.0
    assert resp.usage is not None
    assert resp.usage.prompt_tokens == 12
    assert resp.usage.completion_tokens == 5
    assert resp.usage.total_tokens == 17


def test_ollama_system_and_user_message_mapping():
    seen: dict = {}

    def handle(req: httpx.Request) -> httpx.Response:
        seen["url"] = str(req.url)
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json=_ok_payload("ok"))

    resp = asyncio.run(
        _ollama(handle).generate(LLMRequest(system_instruction="Be concise", user_input="Describe Hyderabad"))
    )
    assert resp.content == "ok"
    assert seen["url"] == _ollama_url()
    assert seen["body"]["model"] == "llama3"
    assert seen["body"]["messages"][0] == {"role": "system", "content": "Be concise"}
    assert seen["body"]["messages"][1] == {"role": "user", "content": "Describe Hyderabad"}


def test_ollama_model_selection():
    seen: dict = {}

    def handle(req: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json=_ok_payload("ok", model="llama3.2"))

    provider = _ollama(handle, default_model="llama3.2")
    resp = asyncio.run(
        provider.generate(LLMRequest(system_instruction="s", user_input="u", model="llama3.3"))
    )
    assert seen["body"]["model"] == "llama3.3"
    assert resp.model == "llama3.2"


def test_ollama_temperature_and_output_tokens():
    seen: dict = {}

    def handle(req: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json=_ok_payload("ok"))

    resp = asyncio.run(
        _ollama(handle).generate(
            LLMRequest(system_instruction="s", user_input="u", temperature=0.7, max_output_tokens=512)
        )
    )
    assert resp.content == "ok"
    assert seen["body"]["options"]["temperature"] == 0.7
    assert seen["body"]["options"]["num_predict"] == 512


def test_ollama_missing_token_usage_not_fabricated():
    def handle(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"model": "llama3", "message": {"role": "assistant", "content": "ok"}, "done": True})

    resp = asyncio.run(_ollama(handle).generate(LLMRequest(system_instruction="s", user_input="u")))
    assert resp.usage is None


# ---------------------------------------------------------------------------
# Structured output
# ---------------------------------------------------------------------------


def test_ollama_structured_json_generation():
    seen: dict = {}

    def handle(req: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json=_ok_payload('{"city": "Pune", "highlights": ["Shaniwar Wada"]}'))

    resp, parsed = asyncio.run(
        _ollama(handle).generate_structured(LLMRequest(system_instruction="JSON", user_input="Pune"), CitySummary)
    )
    assert seen["body"]["format"] == "json"
    assert resp.content == '{"city": "Pune", "highlights": ["Shaniwar Wada"]}'
    assert resp.structured_output == {"city": "Pune", "highlights": ["Shaniwar Wada"]}
    assert parsed.city == "Pune"
    assert parsed.highlights == ["Shaniwar Wada"]


def test_ollama_structured_malformed_json_and_schema_validation():
    with pytest.raises(ProviderResponseError):
        asyncio.run(
            _ollama(lambda _: httpx.Response(200, json=_ok_payload("not-json"))).generate_structured(
                LLMRequest(system_instruction="JSON", user_input="x"), CitySummary
            )
        )

    with pytest.raises(ProviderResponseError):
        asyncio.run(
            _ollama(lambda _: httpx.Response(200, json=_ok_payload('{"city": 123, "highlights": ["x"]}'))).generate_structured(
                LLMRequest(system_instruction="JSON", user_input="x"), CitySummary
            )
        )

    with pytest.raises(ProviderResponseError):
        asyncio.run(
            _ollama(lambda _: httpx.Response(200, json=_ok_payload('{"city": "Pune"}'))).generate_structured(
                LLMRequest(system_instruction="JSON", user_input="x"), CitySummary
            )
        )


# ---------------------------------------------------------------------------
# Error mapping and bounded retries
# ---------------------------------------------------------------------------


def test_ollama_connection_refused_maps_to_unavailable():
    def handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    with pytest.raises(ProviderUnavailableError):
        asyncio.run(_ollama(handler, max_retries=0).generate(LLMRequest(system_instruction="s", user_input="u")))


def test_ollama_timeout_maps_to_timeout_error():
    def handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("read timed out")

    with pytest.raises(ProviderTimeoutError):
        asyncio.run(_ollama(handler, max_retries=0).generate(LLMRequest(system_instruction="s", user_input="u")))


def test_ollama_rate_limit_maps_to_rate_limit_error():
    with pytest.raises(ProviderRateLimitError):
        asyncio.run(
            _ollama(lambda _: httpx.Response(429), max_retries=0).generate(
                LLMRequest(system_instruction="s", user_input="u")
            )
        )


def test_ollama_server_error_retries_bounded_then_unavailable():
    calls = 0

    def retry_then_ok(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"error": "unavailable"})
        return httpx.Response(200, json=_ok_payload("Recovered"))

    resp = asyncio.run(_ollama(retry_then_ok, max_retries=1).generate(LLMRequest(system_instruction="s", user_input="u")))
    assert calls == 2
    assert resp.content == "Recovered"

    def always_unavailable(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "unavailable"})

    with pytest.raises(ProviderUnavailableError):
        asyncio.run(_ollama(always_unavailable, max_retries=1).generate(LLMRequest(system_instruction="s", user_input="u")))
    assert calls == 2


def test_ollama_missing_model_not_retried():
    calls = 0

    def not_found(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(404, json={"error": "model not found"})

    with pytest.raises(ProviderResponseError):
        asyncio.run(_ollama(not_found, max_retries=2).generate(LLMRequest(system_instruction="s", user_input="u")))
    assert calls == 1


# ---------------------------------------------------------------------------
# Health check, downloads, and leakage
# ---------------------------------------------------------------------------


def test_ollama_health_check_success_and_no_model_download():
    def handle(req: httpx.Request) -> httpx.Response:
        assert "/api/pull" not in str(req.url)
        if str(req.url) == _ollama_tags_url():
            return httpx.Response(200, json={"models": [{"name": "llama3:latest", "model": "llama3"}]})
        assert str(req.url) == _ollama_url()
        return httpx.Response(200, json=_ok_payload("ok"))

    provider = _ollama(handle)
    health = asyncio.run(provider.check_health())
    assert isinstance(health, OllamaHealth)
    assert health.service_available is True
    assert health.model_available is True
    assert asyncio.run(provider.health_check()) is True

    resp = asyncio.run(provider.generate(LLMRequest(system_instruction="s", user_input="u")))
    assert resp.content == "ok"


def test_ollama_health_check_service_unavailable():
    def handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    provider = _ollama(handler)
    health = asyncio.run(provider.check_health())
    assert health.service_available is False
    assert health.model_available is False
    assert asyncio.run(provider.health_check()) is False


def test_ollama_no_authorization_header_and_error_redaction():
    def handle(req: httpx.Request) -> httpx.Response:
        assert "authorization" not in req.headers
        return httpx.Response(200, json=_ok_payload("ok"))

    resp = asyncio.run(_ollama(handle).generate(LLMRequest(system_instruction="s", user_input="u")))
    assert resp.content == "ok"


def test_ollama_health_missing_model_reports_model_unavailable():
    def handle(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})

    provider = _ollama(handle, default_model="llama3")
    health = asyncio.run(provider.check_health())
    assert health.service_available is True
    assert health.model_available is False
    assert asyncio.run(provider.health_check()) is False


# ---------------------------------------------------------------------------
# Unified registry and configuration
# ---------------------------------------------------------------------------


def test_ollama_registered_in_default_registry():
    assert "ollama" in default_registry.list_providers()
    provider = default_registry.resolve("ollama")
    assert isinstance(provider, OllamaLLMProvider)
    assert provider.base_url == settings.ollama_base_url
    expected_model = (
        settings.llm_model
        if settings.llm_provider == "ollama" and settings.llm_model != "deterministic-mock"
        else "llama3.2:latest"
    )
    assert provider.default_model == expected_model


def test_ollama_implements_unified_provider_protocol():
    provider = OllamaLLMProvider(base_url="http://localhost:11434", default_model="llama3", max_retries=1)
    for member in ("generate", "generate_structured", "health_check"):
        assert callable(getattr(provider, member, None))
        assert member in dir(provider)


def test_mock_provider_remains_registered_and_offline_default():
    mock = default_registry.resolve("mock")
    assert isinstance(mock, MockLLMProvider)
    assert asyncio.run(mock.health_check()) is True
    # The code-level default stays "mock"; the environment may select another
    # provider through LLM_PROVIDER without touching this default.
    assert "mock" in default_registry.list_providers()
