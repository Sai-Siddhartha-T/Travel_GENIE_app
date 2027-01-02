"""Application configuration loaded from environment variables."""

from typing import Literal
from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the Travel-Genie backend."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    hotelbeds_hotel_api_key: SecretStr | None = None
    hotelbeds_hotel_api_secret: SecretStr | None = None

    environment: str = "development"
    # SQLAlchemy SQL echo is opt-in because it logs statement parameters,
    # which include travel dates, destinations and budgets.
    sql_echo: bool = False

    database_url: str = "postgresql+psycopg://postgres@127.0.0.1:5432/travel_genie"
    database_sync_url: str = "postgresql+psycopg://postgres@127.0.0.1:5432/travel_genie"
    database_test_url: str = "postgresql+psycopg://postgres@127.0.0.1:5432/travel_genie_test"
    database_test_sync_url: str = "postgresql+psycopg://postgres@127.0.0.1:5432/travel_genie_test"

    # LangGraph checkpoint persistence (same PostgreSQL instance by default).
    checkpoint_database_url: str = "postgresql://postgres@127.0.0.1:5432/travel_genie"

    # Separate PostgreSQL Catalog & Booking DB (travel modes, hotels, food, passenger forms, tickets).
    # No hardcoded password defaults — configure CATALOG_DB_PASSWORD / CATALOG_DATABASE_URL via .env.
    catalog_db_host: str = "127.0.0.1"
    catalog_db_port: int = 5432
    catalog_db_name: str = "travel_genie_catalog"
    catalog_db_user: str = "tg_catalog_admin"
    catalog_db_password: SecretStr | None = None
    catalog_database_url: SecretStr | None = None

    attraction_provider: Literal["mock", "google", "serpapi"] = "mock"
    hotel_provider: Literal["mock", "serpapi"] = "mock"
    restaurant_provider: Literal["mock", "serpapi"] = "mock"
    transport_provider: Literal["mock", "live"] = "mock"
    geocoding_provider: Literal["mock", "google"] = "mock"
    routes_provider: Literal["mock", "google", "ors"] = "ors"
    routes_timeout_seconds: float = Field(default=6.0, gt=0, le=30)
    google_maps_api_key: SecretStr | None = None
    serpapi_api_key: SecretStr | None = None
    ors_api_key: SecretStr | None = None
    ors_timeout_seconds: float = Field(default=6.0, gt=0, le=30)
    places_cache_ttl_seconds: int = Field(default=0, ge=0, le=86400)

    # Bounded AutoGen subsystem limits.
    autogen_timeout_seconds: float = 30.0
    autogen_max_attempts: int = 2
    mcp_timeout_seconds: float = 30.0

    # Unified LLM provider settings (Milestone 5.4.1).
    llm_provider: Literal["mock", "gemini", "groq", "ollama"] = "mock"
    llm_model: str = "deterministic-mock"
    llm_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    llm_max_retries: int = Field(default=1, ge=0, le=5)
    llm_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    llm_max_output_tokens: int = Field(default=1024, ge=1, le=32768)
    gemini_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    ollama_base_url: str = Field(default="http://localhost:11434")

    # Deterministic product limits.
    max_trip_duration_days: int = 30
    max_travellers: int = 50
    max_multi_destinations: int = Field(default=10, ge=2, le=25)

    # Optional observability. The application must work with tracing disabled.
    langsmith_tracing: bool = False
    langsmith_api_key: str | None = None
    langsmith_project: str = "travel-genie"
    otel_enabled: bool = True
    otel_exporter_otlp_endpoint: str | None = None
    otel_service_name: str = "travel-genie-api"
    langfuse_enabled: bool = False
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # Interoperability & "Brain & Hands" pluggable adapters (all opt-in / safe defaults).
    a2a_enabled: bool = True
    a2a_api_key: SecretStr | None = None
    sandbox_provider: Literal["disabled", "local_restricted", "e2b"] = "local_restricted"
    e2b_enabled: bool = False
    e2b_api_key: SecretStr | None = None
    e2b_timeout_seconds: int = Field(default=30, ge=5, le=300)
    browser_provider: Literal["deep_link", "browserbase"] = "deep_link"
    browserbase_enabled: bool = False
    browserbase_api_key: SecretStr | None = None
    browserbase_project_id: str | None = None

    # Razorpay Test-Mode payment configuration (Milestone 8.1).
    razorpay_mode: Literal["test", "live"] = "test"
    razorpay_allow_live_mode: bool = False
    razorpay_key_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("RAZORPAY_KEY_ID", "RAZORPAY_API_KEY"),
    )
    razorpay_key_secret: SecretStr | None = None
    razorpay_webhook_secret: SecretStr | None = None
    razorpay_base_url: str = "https://api.razorpay.com/v1"
    razorpay_timeout_seconds: float = Field(default=8.0, gt=0, le=30)

    # GENIE — CHITRAGUPT (Gemini Live 1 real-time speech-to-speech OS)
    gemini_live_model: str = "gemini-live-1"
    gemini_live_voice: str = "Fola"
    gemini_live_thinking_level: Literal["minimal", "low", "medium", "high"] = "low"
    chitragupt_auto_thinking: bool = True
    chitragupt_default_thinking_level: Literal["minimal", "low", "medium", "high"] = "medium"
    gemini_live_session_ttl_seconds: int = Field(default=600, ge=60, le=3600)
    gemini_live_max_concurrent_sessions: int = Field(default=20, ge=1, le=200)
    chitragupt_guest_session_secret: SecretStr | None = None
    cors_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    log_level: str = "INFO"


settings = Settings()


def validate_production_settings() -> None:
    """Fail fast in production if required secrets or secure URLs are missing (never logs values)."""
    if settings.environment.strip().lower() not in ("production", "prod"):
        return
    missing: list[str] = []
    if not settings.catalog_database_url or not settings.catalog_database_url.get_secret_value().strip():
        missing.append("CATALOG_DATABASE_URL")
    if not settings.chitragupt_guest_session_secret or not settings.chitragupt_guest_session_secret.get_secret_value().strip():
        missing.append("CHITRAGUPT_GUEST_SESSION_SECRET")
    if settings.razorpay_mode == "live" and settings.razorpay_allow_live_mode:
        if not settings.razorpay_key_id or not settings.razorpay_key_id.strip():
            missing.append("RAZORPAY_API_KEY")
        if not settings.razorpay_key_secret or not settings.razorpay_key_secret.get_secret_value().strip():
            missing.append("RAZORPAY_KEY_SECRET")
        if not settings.razorpay_webhook_secret or not settings.razorpay_webhook_secret.get_secret_value().strip():
            missing.append("RAZORPAY_WEBHOOK_SECRET")
    if settings.llm_provider == "gemini" and (
        not settings.gemini_api_key or not settings.gemini_api_key.get_secret_value().strip()
    ):
        missing.append("GEMINI_API_KEY")
    if settings.llm_provider == "groq" and (
        not settings.groq_api_key or not settings.groq_api_key.get_secret_value().strip()
    ):
        missing.append("GROQ_API_KEY")
    if settings.attraction_provider == "google" and (
        not settings.google_maps_api_key or not settings.google_maps_api_key.get_secret_value().strip()
    ):
        missing.append("GOOGLE_MAPS_API_KEY")
    if settings.routes_provider == "ors" and (
        not settings.ors_api_key or not settings.ors_api_key.get_secret_value().strip()
    ):
        missing.append("ORS_API_KEY")
    if missing:
        raise RuntimeError(
            "Production startup blocked — missing required secret environment variable(s): "
            + ", ".join(missing)
        )


def provider_readiness() -> dict[str, object]:
    """Return provider configuration readiness without exposing credentials."""
    has_google_key = bool(
        settings.google_maps_api_key
        and settings.google_maps_api_key.get_secret_value().strip()
    )
    has_ors_key = bool(
        settings.ors_api_key
        and settings.ors_api_key.get_secret_value().strip()
    )
    has_serpapi_key = bool(
        settings.serpapi_api_key
        and settings.serpapi_api_key.get_secret_value().strip()
    )
    issues: list[str] = []
    if settings.attraction_provider == "google" and not has_google_key:
        issues.append("ATTRACTION_PROVIDER=google requires GOOGLE_MAPS_API_KEY")
    if settings.attraction_provider == "serpapi" and not has_serpapi_key:
        issues.append("ATTRACTION_PROVIDER=serpapi requires SERPAPI_API_KEY")
    if settings.geocoding_provider == "google" and not has_google_key:
        issues.append("GEOCODING_PROVIDER=google requires GOOGLE_MAPS_API_KEY")
    if settings.routes_provider == "google" and not has_google_key:
        issues.append("ROUTES_PROVIDER=google requires GOOGLE_MAPS_API_KEY")
    if settings.routes_provider == "ors" and not has_ors_key:
        issues.append("ROUTES_PROVIDER=ors requires ORS_API_KEY")
    return {
        "attraction_provider": settings.attraction_provider,
        "hotel_provider": settings.hotel_provider,
        "restaurant_provider": settings.restaurant_provider,
        "geocoding_provider": settings.geocoding_provider,
        "routes_provider": settings.routes_provider,
        "google_maps_api_key_configured": has_google_key,
        "ors_api_key_configured": has_ors_key,
        "serpapi_api_key_configured": has_serpapi_key,
        "ready": len(issues) == 0,
        "issues": issues,
    }


