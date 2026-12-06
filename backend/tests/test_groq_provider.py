"""Mocked HTTP tests for Milestone 5.4.3 Groq LLM provider adapter."""

import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.llm import (
    GroqLLMProvider,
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


def _groq(handler, key="synthetic-groq-key", max_retries=1):
    return GroqLLMProvider(
        api_key=SecretStr(key) if key is not None else None,
        default_model="llama-3.3-70b-versatile",
        max_retries=max_retries,
        transport=httpx.MockTransport(handler),
    )


def _ok_payload(text: str, model: str = "llama-3.3-70b-versatile") -> dict:
    return {
        "model": model,
        "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 15, "completion_tokens": 10, "total_tokens": 25},
    }


def test_groq_generate_and_system_instruction():
    def handle(req: httpx.Request) -> httpx.Response:
        assert req.headers["Authorization"] == "Bearer synthetic-groq-key"
        assert str(req.url) == "https://api.groq.com/openai/v1/chat/completions"
        body = json.loads(req.content)
        assert body["messages"][0] == {"role": "system", "content": "Be concise"}
        assert body["messages"][1] == {"role": "user", "content": "Describe Jaipur"}
        return httpx.Response(200, json=_ok_payload("Jaipur is the Pink City."))

    resp = asyncio.run(
        _groq(handle).generate(LLMRequest(system_instruction="Be concise", user_input="Describe Jaipur"))
    )
    assert resp.provider == "groq"
    assert resp.content == "Jaipur is the Pink City."
    assert resp.usage is not None and resp.usage.total_tokens == 25


def test_groq_structured_output_and_invalid_json():
    def handle(_req):
        return httpx.Response(200, json=_ok_payload('{"city": "Jaipur", "highlights": ["Hawa Mahal"]}'))

    _, parsed = asyncio.run(
        _groq(handle).generate_structured(
            LLMRequest(system_instruction="JSON", user_input="Jaipur"), CitySummary
        )
    )
    assert parsed.city == "Jaipur"

    with pytest.raises(ProviderResponseError):
        asyncio.run(
            _groq(lambda _: httpx.Response(200, json=_ok_payload("bad-json"))).generate_structured(
                LLMRequest(system_instruction="JSON", user_input="x"), CitySummary
            )
        )


def test_groq_error_classification_retries_and_redaction():
    calls = 0

    def retry_then_ok(_req):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"error": "unavailable"})
        return httpx.Response(200, json=_ok_payload("Recovered"))

    resp = asyncio.run(
        _groq(retry_then_ok, max_retries=1).generate(
            LLMRequest(system_instruction="sys", user_input="hi")
        )
    )
    assert calls == 2 and resp.content == "Recovered"

    with pytest.raises(ProviderAuthenticationError) as exc:
        asyncio.run(
            _groq(lambda _: httpx.Response(401), key="secret-groq-xyz", max_retries=2).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )
    assert "secret-groq-xyz" not in str(exc.value)

    with pytest.raises(ProviderRateLimitError):
        asyncio.run(
            _groq(lambda _: httpx.Response(429), max_retries=0).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )

    def timeout_fn(_req):
        raise httpx.ReadTimeout("timeout")

    with pytest.raises(ProviderTimeoutError):
        asyncio.run(
            _groq(timeout_fn, max_retries=0).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )

    def net_err(_req):
        raise httpx.ConnectError("down")

    with pytest.raises(ProviderUnavailableError):
        asyncio.run(
            _groq(net_err, max_retries=0).generate(
                LLMRequest(system_instruction="sys", user_input="hi")
            )
        )


def test_groq_missing_key_health_check_and_registry():
    provider = _groq(lambda _: httpx.Response(200), key=None)
    with pytest.raises(ProviderConfigurationError):
        asyncio.run(provider.generate(LLMRequest(system_instruction="sys", user_input="hi")))
    assert asyncio.run(provider.health_check()) is False

    ok_provider = _groq(lambda _: httpx.Response(200, json={"data": []}))
    assert asyncio.run(ok_provider.health_check()) is True
    assert "groq" in default_registry.list_providers()
