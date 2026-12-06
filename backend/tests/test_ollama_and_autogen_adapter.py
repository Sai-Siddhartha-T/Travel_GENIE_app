"""Offline tests for OllamaLLMProvider, LLMProviderChatCompletionClient, and specialist wiring (Milestone 7.2)."""

from uuid import uuid4

import httpx
import pytest
from pydantic import BaseModel

from app.agents.specialists import (
    DestinationResearchContext,
    SpecialistRequest,
    SpecialistResponse,
    run_bounded_specialist,
)
from app.core.config import settings
from app.llm.autogen_adapter import LLMProviderChatCompletionClient
from app.llm.contracts import LLMRequest, LLMResponse, MockLLMProvider
from app.llm.exceptions import ProviderResponseError, ProviderTimeoutError, ProviderUnavailableError
from app.llm.ollama import OllamaLLMProvider
from app.llm.registry import default_registry


class _SampleSchema(BaseModel):
    city: str
    score: int


def _request() -> SpecialistRequest:
    trip_id = uuid4()
    return SpecialistRequest(
        task_id=uuid4(),
        trip_id=trip_id,
        specialist="destination_research",
        context=DestinationResearchContext(
            trip_id=trip_id,
            destination="Hyderabad",
            interests=["heritage"],
        ),
    )


@pytest.mark.anyio
async def test_ollama_provider_generate_and_structured_mocked() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}]})
        if request.url.path == "/api/chat":
            payload = request.read().decode("utf-8")
            if '"format": "json"' in payload or '"format":"json"' in payload:
                content = '{"city": "Hyderabad", "score": 9}'
            else:
                content = "Hyderabad has rich heritage."
            return httpx.Response(
                200,
                json={
                    "model": "llama3.2",
                    "message": {"role": "assistant", "content": content},
                    "prompt_eval_count": 12,
                    "eval_count": 8,
                },
            )
        return httpx.Response(404)

    provider = OllamaLLMProvider(
        base_url="http://127.0.0.1:11434",
        default_model="llama3.2",
        transport=httpx.MockTransport(handler),
    )

    assert await provider.health_check() is True
    resp = await provider.generate(
        LLMRequest(system_instruction="Be concise.", user_input="Describe Hyderabad.")
    )
    assert resp.provider == "ollama"
    assert resp.content == "Hyderabad has rich heritage."
    assert resp.usage is not None
    assert resp.usage.prompt_tokens == 12
    assert resp.usage.completion_tokens == 8

    _, structured = await provider.generate_structured(
        LLMRequest(system_instruction="Return JSON.", user_input="Score Hyderabad."),
        _SampleSchema,
    )
    assert structured == _SampleSchema(city="Hyderabad", score=9)


@pytest.mark.anyio
async def test_ollama_provider_error_mapping() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    timeout_provider = OllamaLLMProvider(
        max_retries=0,
        transport=httpx.MockTransport(timeout_handler),
    )
    with pytest.raises(ProviderTimeoutError):
        await timeout_provider.generate(
            LLMRequest(system_instruction="sys", user_input="usr")
        )

    def bad_status_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "unavailable"})

    down_provider = OllamaLLMProvider(
        max_retries=0,
        transport=httpx.MockTransport(bad_status_handler),
    )
    with pytest.raises(ProviderUnavailableError):
        await down_provider.generate(
            LLMRequest(system_instruction="sys", user_input="usr")
        )
    assert await down_provider.health_check() is False

    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"message": {"role": "assistant", "content": "not json"}},
        )

    bad_json_provider = OllamaLLMProvider(
        max_retries=0,
        transport=httpx.MockTransport(bad_json_handler),
    )
    with pytest.raises(ProviderResponseError):
        await bad_json_provider.generate_structured(
            LLMRequest(system_instruction="sys", user_input="usr"),
            _SampleSchema,
        )


def test_registry_resolves_ollama() -> None:
    provider = default_registry.resolve("ollama")
    assert isinstance(provider, OllamaLLMProvider)


@pytest.mark.anyio
async def test_autogen_adapter_executes_bounded_specialist() -> None:
    req = _request()
    expected = SpecialistResponse(
        task_id=req.task_id,
        specialist="destination_research",
        findings="Charminar is a verified heritage stop in Hyderabad.",
        evidence=["Charminar"],
        unknowns=[],
        confidence="verified",
        error=None,
    )

    mock_provider = MockLLMProvider(canned_json=expected.model_dump_json())
    result = await run_bounded_specialist(
        req,
        client_factory=lambda _r: LLMProviderChatCompletionClient(mock_provider, "mock-v1"),
    )
    assert result.error is None
    assert result.task_id == req.task_id
    assert result.findings == "Charminar is a verified heritage stop in Hyderabad."


@pytest.mark.anyio
async def test_specialist_uses_configured_provider_without_mock_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    req = _request()
    expected = SpecialistResponse(
        task_id=req.task_id,
        specialist="destination_research",
        findings="Live-routed Ollama specialist response.",
        evidence=["Charminar"],
        unknowns=[],
        confidence="partial",
        error=None,
    )

    class _FakeLiveProvider:
        async def generate(self, request: LLMRequest) -> LLMResponse:
            return LLMResponse(
                content=expected.model_dump_json(),
                provider="ollama",
                model="llama3.2",
                latency_ms=1.0,
                request_id=request.request_id,
            )

        async def generate_structured(
            self, request: LLMRequest, schema: type[BaseModel]
        ) -> tuple[LLMResponse, BaseModel]:
            resp = LLMResponse(
                content=expected.model_dump_json(),
                provider="ollama",
                model="llama3.2",
                latency_ms=1.0,
                request_id=request.request_id,
            )
            return resp, schema.model_validate_json(expected.model_dump_json())

        async def health_check(self) -> bool:
            return True

    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(default_registry, "resolve", lambda name: _FakeLiveProvider())

    result = await run_bounded_specialist(req)
    assert result.error is None
    assert result.findings == "Live-routed Ollama specialist response."

    class _FailingProvider:
        async def generate(self, request: LLMRequest) -> LLMResponse:
            raise ProviderUnavailableError("Provider down")

        async def generate_structured(
            self, request: LLMRequest, schema: type[BaseModel]
        ) -> tuple[LLMResponse, BaseModel]:
            raise ProviderUnavailableError("Provider down")

        async def health_check(self) -> bool:
            return False

    monkeypatch.setattr(default_registry, "resolve", lambda name: _FailingProvider())
    failed = await run_bounded_specialist(req)
    assert failed.error == "specialist_execution_error"
    assert failed.confidence == "insufficient"
