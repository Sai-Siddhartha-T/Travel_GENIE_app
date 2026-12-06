"""Unit tests for Milestone 5.4.1 Unified LLM Provider Abstraction."""

import asyncio
from uuid import uuid4

import pytest
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, settings
from app.llm import (
    LLMProviderRegistry,
    LLMRequest,
    MockLLMProvider,
    ProviderAuthenticationError,
    ProviderConfigurationError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    default_registry,
)


class SampleSchema(BaseModel):
    city: str
    score: int


def test_registry_lookup_and_unknown_rejection():
    assert "mock" in default_registry.list_providers()
    provider = default_registry.resolve("mock")
    assert isinstance(provider, MockLLMProvider)

    with pytest.raises(ProviderConfigurationError, match="Unknown LLM provider"):
        default_registry.resolve("nonexistent")

    reg = LLMProviderRegistry()
    with pytest.raises(ProviderConfigurationError, match="empty"):
        reg.register("  ", lambda: MockLLMProvider())


def test_lazy_factory_not_called_on_registration():
    called = False

    def factory():
        nonlocal called
        called = True
        return MockLLMProvider()

    reg = LLMProviderRegistry()
    reg.register("lazy", factory)
    assert called is False
    reg.resolve("lazy")
    assert called is True


def test_strict_request_validation():
    with pytest.raises(ValidationError):
        LLMRequest(system_instruction="", user_input="hi")
    with pytest.raises(ValidationError):
        LLMRequest(system_instruction="sys", user_input="hi", temperature=3.0)


def test_mock_provider_generate_and_structured():
    req = LLMRequest(system_instruction="Be concise", user_input="Explain Charminar")
    provider = MockLLMProvider(canned_json='{"city": "Hyderabad", "score": 5}')

    resp = asyncio.run(provider.generate(req))
    assert resp.provider == "mock"
    assert resp.request_id == req.request_id

    s_resp, parsed = asyncio.run(provider.generate_structured(req, SampleSchema))
    assert parsed.city == "Hyderabad"
    assert parsed.score == 5
    assert s_resp.structured_output == {"city": "Hyderabad", "score": 5}
    assert asyncio.run(provider.health_check()) is True


def test_normalized_exception_hierarchy():
    for exc_cls in (
        ProviderAuthenticationError,
        ProviderRateLimitError,
        ProviderTimeoutError,
        ProviderUnavailableError,
        ProviderResponseError,
        ProviderConfigurationError,
    ):
        err = exc_cls("boom")
        assert isinstance(err, RuntimeError)


def test_default_llm_settings_are_offline_safe():
    # The declared code-level default stays "mock"; the environment may
    # override it via LLM_PROVIDER (e.g. for local Ollama deployments).
    assert Settings.model_fields["llm_provider"].default == "mock"
    assert settings.llm_max_retries >= 0
