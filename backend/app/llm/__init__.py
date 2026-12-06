"""Unified LLM provider abstraction (Milestone 5.4.1)."""

from app.llm.contracts import LLMProvider, LLMRequest, LLMResponse, MockLLMProvider, TokenUsage
from app.llm.exceptions import (
    LLMProviderError,
    ProviderAuthenticationError,
    ProviderConfigurationError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.llm.gemini import GeminiLLMProvider
from app.llm.groq import GroqLLMProvider
from app.llm.ollama import OLLAMA_BASE_URL, OllamaHealth, OllamaLLMProvider
from app.llm.registry import LLMProviderRegistry, default_registry

__all__ = [
    "GeminiLLMProvider",
    "GroqLLMProvider",
    "LLMProvider",
    "LLMProviderError",
    "LLMProviderRegistry",
    "LLMRequest",
    "LLMResponse",
    "MockLLMProvider",
    "OllamaHealth",
    "OllamaLLMProvider",
    "OLLAMA_BASE_URL",
    "ProviderAuthenticationError",
    "ProviderConfigurationError",
    "ProviderRateLimitError",
    "ProviderResponseError",
    "ProviderTimeoutError",
    "ProviderUnavailableError",
    "TokenUsage",
    "default_registry",
]
