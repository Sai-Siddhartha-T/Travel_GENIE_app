"""Lazy LLM provider registry and factory."""

from typing import Callable

from app.core.config import settings
from app.llm.contracts import LLMProvider, MockLLMProvider
from app.llm.exceptions import ProviderConfigurationError
from app.llm.gemini import GeminiLLMProvider
from app.llm.groq import GroqLLMProvider
from app.llm.ollama import OllamaLLMProvider
from app.llm.ollama import OLLAMA_BASE_URL, OllamaLLMProvider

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


default_registry = LLMProviderRegistry()
default_registry.register("mock", lambda: MockLLMProvider())
default_registry.register(
    "gemini",
    lambda: GeminiLLMProvider(
        api_key=settings.gemini_api_key,
        default_model=settings.llm_model
        if settings.llm_model != "deterministic-mock"
        else "gemini-2.5-flash",
        max_retries=settings.llm_max_retries,
    ),
)
default_registry.register(
    "groq",
    lambda: GroqLLMProvider(
        api_key=settings.groq_api_key,
        default_model=settings.llm_model
        if settings.llm_model != "deterministic-mock"
        else "llama-3.3-70b-versatile",
        max_retries=settings.llm_max_retries,
    ),
)
default_registry.register(
    "ollama",
    lambda: OllamaLLMProvider(
        base_url=settings.ollama_base_url,
        default_model=settings.llm_model
        if settings.llm_model != "deterministic-mock"
        else "llama3.2",
        max_retries=settings.llm_max_retries,
    ),
)
default_registry.register(
    "ollama",
    lambda: OllamaLLMProvider(
        base_url=settings.ollama_base_url,
        default_model=settings.llm_model
        if settings.llm_model != "deterministic-mock"
        else "llama3",
        max_retries=settings.llm_max_retries,
    ),
)
