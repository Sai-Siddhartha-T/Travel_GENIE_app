from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import os
from pathlib import Path
from typing import Mapping
from urllib.parse import urlparse


DEFAULT_CONFIG_PATH = Path(__file__).with_name("config.yaml")


@dataclass(frozen=True)
class ProviderConfig:
    provider: str
    model: str
    api_key: str = field(repr=False)
    base_url: str | None = None
    timeout_seconds: float = 30.0
    input_price_per_million: Decimal | None = None
    output_price_per_million: Decimal | None = None
    function_calling: bool = False
    structured_output: bool = False

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> ProviderConfig:
        env = os.environ if environ is None else environ
        provider = env.get("TRAVEL_GENIE_PROVIDER", "openai-compatible")
        model = env.get("TRAVEL_GENIE_MODEL", "").strip()
        if not model:
            raise ValueError("TRAVEL_GENIE_MODEL must name the model to evaluate")

        if provider == "openai-compatible":
            key_name = "OPENAI_API_KEY"
            api_key = env.get("TRAVEL_GENIE_API_KEY") or env.get(key_name, "")
            base_url = env.get("TRAVEL_GENIE_BASE_URL") or env.get("OPENAI_BASE_URL") or None
        elif provider in {"groq", "gemini", "ollama"}:
            key_name = {
                "groq": "GROQ_API_KEY",
                "gemini": "GEMINI_API_KEY",
                "ollama": "OLLAMA_API_KEY",
            }[provider]
            api_key = env.get("TRAVEL_GENIE_API_KEY") or env.get(key_name, "")
            base_url = env.get("TRAVEL_GENIE_BASE_URL") or env.get(
                f"{provider.upper()}_BASE_URL"
            )
            if provider == "ollama":
                api_key = api_key or "ollama"
            if not api_key.strip():
                raise ValueError(f"{key_name} is required for live evaluation")
            return cls(
                provider=provider,
                model=model,
                api_key=api_key,
                base_url=base_url or None,
                function_calling=env.get("TRAVEL_GENIE_FUNCTION_CALLING") == "true",
                structured_output=env.get("TRAVEL_GENIE_STRUCTURED_OUTPUT") == "true",
            )
        else:
            raise ValueError("TRAVEL_GENIE_PROVIDER must be openai-compatible, groq, gemini, or ollama")

        if not api_key.strip():
            raise ValueError(f"{key_name} is required for live evaluation")
        if base_url and not base_url.startswith(("https://", "http://")):
            raise ValueError("OPENAI_BASE_URL must be an HTTP(S) URL")
        input_price = _optional_price(env.get("TRAVEL_GENIE_INPUT_PRICE_PER_MILLION"))
        output_price = _optional_price(env.get("TRAVEL_GENIE_OUTPUT_PRICE_PER_MILLION"))
        if (input_price is None) != (output_price is None):
            raise ValueError("Configure both input and output token prices, or neither")
        return cls(provider, model, api_key, base_url, 30.0, input_price, output_price)


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    enabled: bool
    primary_model: str
    fallback_models: tuple[str, ...]
    base_url: str
    api_key_env: str | None
    free_tier_confirmation_env: str | None
    local: bool
    capabilities: Mapping[str, bool | str]
    model_capabilities: Mapping[str, Mapping[str, bool | str]]
    model_prices: Mapping[str, Mapping[str, str]]
    capability_source: str
    free_tier_documentation: str

    @property
    def models(self) -> tuple[str, ...]:
        return (self.primary_model, *self.fallback_models)


@dataclass(frozen=True)
class EvaluationSettings:
    providers: Mapping[str, ProviderSpec]
    default_provider: str
    free_tier_only: bool
    max_scenarios_per_framework_provider: int
    max_preflight_requests_per_model: int
    max_parallel_live_requests: int
    max_transient_attempts_per_model: int
    base_retry_delay_seconds: float
    max_retry_after_seconds: float
    required_capabilities: tuple[str, ...]


def load_evaluation_settings(path: Path | None = None) -> EvaluationSettings:
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("PyYAML is required to load the provider configuration") from exc

    config_path = path or DEFAULT_CONFIG_PATH
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Unable to read evaluation configuration: {config_path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError("Evaluation configuration is not valid YAML") from exc
    if not isinstance(raw, dict):
        raise ValueError("Evaluation configuration must be a YAML mapping")

    policy = raw.get("policy")
    raw_providers = raw.get("providers")
    if not isinstance(policy, dict) or not isinstance(raw_providers, dict):
        raise ValueError("Evaluation configuration requires policy and providers mappings")
    if policy.get("free_tier_only") is not True:
        raise ValueError("The evaluation harness requires free_tier_only: true")

    providers: dict[str, ProviderSpec] = {}
    for name, value in raw_providers.items():
        if not isinstance(name, str) or not isinstance(value, dict):
            raise ValueError("Each provider entry must be a named mapping")
        primary = value.get("primary_model")
        fallbacks = value.get("fallback_models", [])
        if not isinstance(primary, str) or not primary.strip():
            raise ValueError(f"{name} must configure a primary_model")
        if not isinstance(fallbacks, list) or not all(
            isinstance(model, str) and model.strip() for model in fallbacks
        ):
            raise ValueError(f"{name} fallback_models must be a list of model IDs")
        if len(set((primary, *fallbacks))) != len((primary, *fallbacks)):
            raise ValueError(f"{name} has duplicate model IDs")
        capabilities = value.get("capabilities", {})
        model_capabilities = value.get("model_capabilities", {})
        prices = value.get("model_prices", {})
        if (
            not isinstance(capabilities, dict)
            or not isinstance(model_capabilities, dict)
            or not isinstance(prices, dict)
        ):
            raise ValueError(
                f"{name} capabilities, model_capabilities, and model_prices must be mappings"
            )
        providers[name] = ProviderSpec(
            name=name,
            enabled=value.get("enabled") is True,
            primary_model=primary,
            fallback_models=tuple(fallbacks),
            base_url=str(value.get("base_url", "")),
            api_key_env=value.get("api_key_env"),
            free_tier_confirmation_env=value.get("free_tier_confirmation_env"),
            local=value.get("local") is True,
            capabilities=capabilities,
            model_capabilities=model_capabilities,
            model_prices=prices,
            capability_source=str(value.get("capability_source", "")),
            free_tier_documentation=str(value.get("free_tier_documentation", "")),
        )

    default_provider = policy.get("default_provider")
    if default_provider not in providers or not providers[default_provider].enabled:
        raise ValueError("policy.default_provider must name an enabled provider")
    required = policy.get("required_capabilities", [])
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        raise ValueError("policy.required_capabilities must be a list of strings")

    settings = EvaluationSettings(
        providers=providers,
        default_provider=default_provider,
        free_tier_only=True,
        max_scenarios_per_framework_provider=_positive_int(
            policy, "max_scenarios_per_framework_provider"
        ),
        max_preflight_requests_per_model=_positive_int(
            policy, "max_preflight_requests_per_model"
        ),
        max_parallel_live_requests=_positive_int(policy, "max_parallel_live_requests"),
        max_transient_attempts_per_model=_positive_int(
            policy, "max_transient_attempts_per_model"
        ),
        base_retry_delay_seconds=_nonnegative_float(policy, "base_retry_delay_seconds"),
        max_retry_after_seconds=_nonnegative_float(policy, "max_retry_after_seconds"),
        required_capabilities=tuple(required),
    )
    if settings.max_scenarios_per_framework_provider > 5:
        raise ValueError("max_scenarios_per_framework_provider cannot exceed 5")
    if settings.max_preflight_requests_per_model > 3:
        raise ValueError("max_preflight_requests_per_model cannot exceed 3")
    if settings.max_parallel_live_requests != 1:
        raise ValueError("max_parallel_live_requests must remain 1")
    if settings.max_transient_attempts_per_model > 2:
        raise ValueError("max_transient_attempts_per_model cannot exceed 2")
    return settings


def provider_config_for(
    spec: ProviderSpec,
    model: str,
    environ: Mapping[str, str] | None = None,
    *,
    timeout_seconds: float = 30.0,
    capabilities: Mapping[str, bool] | None = None,
) -> ProviderConfig:
    env = os.environ if environ is None else environ
    if model not in spec.models:
        raise ValueError("Requested model is not in the provider's configured model order")
    if spec.local:
        api_key = "ollama"
        base_url = env.get("OLLAMA_BASE_URL", spec.base_url).rstrip("/")
        parsed = urlparse(base_url)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parsed.path not in {"", "/"}
        ):
            raise ValueError("Ollama must use a local HTTP endpoint")
        base_url = f"{base_url}/v1"
    else:
        key_name = spec.api_key_env
        api_key = env.get(key_name or "", "")
        if not api_key.strip():
            raise ValueError(f"{key_name or 'provider API key'} is required")
        base_url = spec.base_url

    verified = capabilities or spec.capabilities
    rates = spec.model_prices.get(model, {})
    input_price = _optional_price(rates.get("input_usd_per_million"))
    output_price = _optional_price(rates.get("output_usd_per_million"))
    return ProviderConfig(
        provider=spec.name,
        model=model,
        api_key=api_key,
        base_url=base_url,
        timeout_seconds=timeout_seconds,
        input_price_per_million=input_price,
        output_price_per_million=output_price,
        function_calling=verified.get("function_calling") is True,
        structured_output=verified.get("structured_output") is True,
    )


def _positive_int(mapping: Mapping[str, object], key: str) -> int:
    value = mapping.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"policy.{key} must be a positive integer")
    return value


def _nonnegative_float(mapping: Mapping[str, object], key: str) -> float:
    value = mapping.get(key)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
        raise ValueError(f"policy.{key} must be a non-negative number")
    return float(value)


def _optional_price(raw: str | None) -> Decimal | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        price = Decimal(str(raw))
    except InvalidOperation as exc:
        raise ValueError("Token prices must be decimal numbers") from exc
    if not price.is_finite() or price < 0:
        raise ValueError("Token prices must be finite and non-negative")
    return price


def estimate_cost_usd(config: ProviderConfig, input_tokens: int | None,
                      output_tokens: int | None) -> float | None:
    if (input_tokens is None or output_tokens is None
            or config.input_price_per_million is None
            or config.output_price_per_million is None):
        return None
    total = (
        Decimal(input_tokens) * config.input_price_per_million
        + Decimal(output_tokens) * config.output_price_per_million
    ) / Decimal(1_000_000)
    return float(total)
