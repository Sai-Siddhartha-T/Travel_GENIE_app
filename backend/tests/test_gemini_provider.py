"""Mocked HTTP tests for Milestone 5.4.2 Google Gemini provider adapter."""

import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.llm import (
    GeminiLLMProvider,
    LLMRequest,
    ProviderAuthenticationError,
    ProviderConfigurationError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    default_registry,
)


class CitySummary(BaseModel):
    city: str
    highlights: list[str]


class BudgetAdvice(BaseModel):
    feasible: bool
    note: str


def _gemini(handler, key="synthetic-gemini-key", max_retries=1):
    return GeminiLLMProvider(
        api_key=SecretStr(key) if key is not None else None,
        default_model="gemini-2.5-flash",
        max_retries=max_retries,
        transport=httpx.MockTransport(handler),
    )


def _ok_payload(text: str) -> dict:
    return {
        "candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 8, "totalTokenCount": 20},
    }


def test_gemini_generate_and_system_instruction():
    def handle(req: httpx.Request) -> httpx.Response:
        assert req.headers["x-goog-api-key"] == "synthetic-gemini-key"
        assert "key=" not in str(req.url)
        body = json.loads(req.content)
        assert body["system_instruction"]["parts"][0]["text"] == "Be concise"
        assert body["contents"][0]["parts"][0]["text"] == "Describe Hyderabad"
        return httpx.Response(200, json=_ok_payload("Hyderabad is the City of Pearls."))

    resp = asyncio.run(
        _gemini(handle).generate(LLMRequest(system_instruction="Be concise", user_input="Describe Hyderabad"))
    )
    assert resp.provider == "gemini"
    assert resp.content == "Hyderabad is the City of Pearls."
    assert resp.usage is not None and resp.usage.total_tokens == 20


def test_gemini_structured_output_multiple_schemas():
    def handle_city(_req):
        return httpx.Response(200, json=_ok_payload('{"city": "Pune", "highlights": ["Shaniwar Wada"]}'))

    _, city = asyncio.run(
        _gemini(handle_city).generate_structured(
            LLMRequest(system_instruction="JSON", user_input="Pune"), CitySummary
        )
    )
    assert city.city == "Pune"

    def handle_budget(_req):
        return httpx.Response(200, json=_ok_payload('{"feasible": true, "note": "Within INR 30k"}'))

    _, advice = asyncio.run(
        _gemini(handle_budget).generate_structured(
            LLMRequest(system_instruction="JSON", user_input="Budget"), BudgetAdvice
        )
    )
    assert advice.feasible is True


def test_gemini_malformed_and_invalid_structured_output():
    with pytest.raises(ProviderResponseError):
        asyncio.run(
            _gemini(lambda _: httpx.Response(200, json=_ok_payload("not-json"))).generate_structured(
                LLMRequest(system_instruction="JSON", user_input="x"), CitySummary
            )
        )
    with pytest.raises(ProviderResponseError):
        asyncio.run(
            _gemini(lambda _: httpx.Response(200, json=_ok_payload('{"city": 123}'))).generate_structured(
                LLMRequest(system_instruction="JSON", user_input="x"), CitySummary
            )
        )


def test_gemini_error_classification_and_retries():
    calls = 0

    def rate_limit_then_ok(_req):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"error": "rate_limit"})
        return httpx.Response(200, json=_ok_payload("Recovered"))

    resp = asyncio.run(
        _gemini(rate_limit_then_ok, max_retries=1).generate(
            LLMRequest(system_instruction="sys", user_input="hi")
        )
    )
    assert calls == 2 and resp.content == "Recovered"

    # Auth error is never retried and never leaks key
    auth_calls = 0

    def auth_fail(_req):
        nonlocal auth_calls
        auth_calls += 1
        return httpx.Response(401, json={"error": "bad key"})

    with pytest.raises(ProviderAuthenticationError) as exc:
        asyncio.run(
            _gemini(auth_fail, key="secret-gemini-xyz", max_retries=2).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )
    assert auth_calls == 1
    assert "secret-gemini-xyz" not in str(exc.value)

    with pytest.raises(ProviderRateLimitError):
        asyncio.run(
            _gemini(lambda _: httpx.Response(429), max_retries=0).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )

    def timeout_fn(_req):
        raise httpx.ReadTimeout("timeout")

    with pytest.raises(ProviderTimeoutError):
        asyncio.run(
            _gemini(timeout_fn, max_retries=0).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )

    def net_err(_req):
        raise httpx.ConnectError("down")

    with pytest.raises(ProviderUnavailableError):
        asyncio.run(
            _gemini(net_err, max_retries=0).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )


def test_gemini_missing_key_health_check_and_registry():
    provider = _gemini(lambda _: httpx.Response(200), key=None)
    with pytest.raises(ProviderConfigurationError):
        asyncio.run(provider.generate(LLMRequest(system_instruction="sys", user_input="hi")))
    assert asyncio.run(provider.health_check()) is False

    ok_provider = _gemini(lambda _: httpx.Response(200, json={"name": "models/gemini-2.5-flash"}))
    assert asyncio.run(ok_provider.health_check()) is True
    assert "gemini" in default_registry.list_providers()
