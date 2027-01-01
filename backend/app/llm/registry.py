"""Lazy LLM provider registry and factory."""

from typing import Callable

from app.core.config import settings
from app.llm.contracts import LLMProvider, MockLLMProvider
from app.llm.exceptions import ProviderConfigurationError
from app.llm.gemini import GeminiLLMProvider
from app.llm.groq import GroqLLMProvider
from app.llm.ollama import OllamaLLMProvider

ProviderFactory = Callable[[], LLMProvider]


class LLMProviderRegistry:
    """Registry mapping stable provider IDs to lazy factory callables."""

    def __init__(self) -> None:
        self._factories: dict[str, ProviderFactory] = {}

    def register(self, name: str, factory: ProviderFactory) -> None:
        key = name.strip().lower()
        if not key:
            raise ProviderConfigurationError("Provider name cannot be empty")
        self._factories[key] = factory

    def resolve(self, name: str) -> LLMProvider:
        key = name.strip().lower()
        factory = self._factories.get(key)
        if factory is None:
            raise ProviderConfigurationError(f"Unknown LLM provider: {name}")
        return factory()

    def list_providers(self) -> list[str]:
        return sorted(self._factories.keys())


_PROVIDER_DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-20b",
    "ollama": "llama3.2:latest",
}


def _model_for_provider(provider_name: str) -> str:
    """Use settings.llm_model only when it targets the active provider; avoid cross-provider model bleed."""
    active_provider = (settings.llm_provider or "").strip().lower()
    configured = (settings.llm_model or "").strip()
    if configured and configured != "deterministic-mock" and active_provider == provider_name:
        return configured
    return _PROVIDER_DEFAULT_MODELS[provider_name]


default_registry = LLMProviderRegistry()
default_registry.register("mock", lambda: MockLLMProvider())
default_registry.register(
    "gemini",
    lambda: GeminiLLMProvider(
        api_key=settings.gemini_api_key,
        default_model=_model_for_provider("gemini"),
        max_retries=settings.llm_max_retries,
    ),
)
default_registry.register(
    "groq",
    lambda: GroqLLMProvider(
        api_key=settings.groq_api_key,
        default_model=_model_for_provider("groq"),
        max_retries=settings.llm_max_retries,
    ),
)
default_registry.register(
    "ollama",
    lambda: OllamaLLMProvider(
        base_url=settings.ollama_base_url,
        default_model=_model_for_provider("ollama"),
        max_retries=settings.llm_max_retries,
    ),
)
