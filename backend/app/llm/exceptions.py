"""Normalized LLM provider exception hierarchy (Milestone 5.4.1)."""


class LLMProviderError(RuntimeError):
    """Base class for all normalized LLM provider errors."""


class ProviderAuthenticationError(LLMProviderError):
    """Invalid or missing provider credentials."""


class ProviderRateLimitError(LLMProviderError):
    """Provider rate limit or quota exceeded."""


class ProviderTimeoutError(LLMProviderError):
    """Provider request exceeded configured timeout."""


class ProviderUnavailableError(LLMProviderError):
    """Provider service unreachable or returning 5xx errors."""


class ProviderResponseError(LLMProviderError):
    """Provider returned malformed or schema-invalid output."""


class ProviderConfigurationError(LLMProviderError):
    """Provider is unknown or misconfigured."""
