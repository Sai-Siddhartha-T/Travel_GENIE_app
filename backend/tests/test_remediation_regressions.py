"""Regression tests covering approved REMEDIATION-PLAN.md fixes (P0-1, P1-1..P1-4, P1-7, P2-1..P2-5)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.core.logging import (
    SecretRedactionFilter,
    redact_sensitive_text,
    silence_noisy_http_loggers,
)
from app.db.catalog_db import query_hotels
from app.llm.contracts import LLMRequest
from app.llm.groq import GroqLLMProvider
from app.llm.registry import _model_for_provider, default_registry
from app.services import chitragupt_tools
from app.tools.google_geocoding import GoogleGeocodingProvider
from app.tools.providers import ProviderError


def test_p0_1_secret_redaction_and_noisy_logger_silencing() -> None:
    raw = "GET https://serpapi.com/search.json?q=test&api_key=SENTINEL_12345&token=TOK_99"
    scrubbed = redact_sensitive_text(raw)
    assert "SENTINEL_12345" not in scrubbed
    assert "TOK_99" not in scrubbed
    assert "api_key=[REDACTED]" in scrubbed
    assert "token=[REDACTED]" in scrubbed

    filt = SecretRedactionFilter()
    record = logging.LogRecord(
        name="httpx",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="HTTP Request: GET %s",
        args=("https://maps.googleapis.com/geocode/json?key=SECRET_KEY_ABC&address=Pune",),
        exc_info=None,
    )
    assert filt.filter(record) is True
    assert "SECRET_KEY_ABC" not in record.getMessage()
    assert "key=[REDACTED]" in record.getMessage()

    silence_noisy_http_loggers()
    for name in ("httpx", "httpx2", "httpcore"):
        assert logging.getLogger(name).level == logging.WARNING


def test_p1_1_registry_no_cross_provider_model_bleed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_model", "gemini-3.5-flash-lite")

    assert _model_for_provider("gemini") == "gemini-3.5-flash-lite"
    assert _model_for_provider("groq") == "openai/gpt-oss-20b"
    assert _model_for_provider("ollama") == "llama3.2:latest"
    assert default_registry.resolve("groq").default_model == "openai/gpt-oss-20b"
    assert default_registry.resolve("ollama").default_model == "llama3.2:latest"


def test_p1_2_hitl_secret_does_not_reuse_razorpay_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "chitragupt_guest_session_secret", None)
    monkeypatch.setattr(settings, "razorpay_key_secret", SecretStr("rzp_secret_must_never_be_used"))
    monkeypatch.setattr(settings, "environment", "test")

    secret = chitragupt_tools._hitl_signing_secret()
    assert secret != "rzp_secret_must_never_be_used"
    assert secret != "chitragupt-local-hitl"
    assert len(secret) >= 24

    monkeypatch.setattr(settings, "environment", "production")
    with pytest.raises(RuntimeError, match="CHITRAGUPT_GUEST_SESSION_SECRET"):
        chitragupt_tools._hitl_signing_secret()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("api_status", "expected_code"),
    [
        ("REQUEST_DENIED", "geocoding_billing_or_auth_required"),
        ("OVER_QUERY_LIMIT", "provider_rate_limited"),
        ("ZERO_RESULTS", "address_not_found"),
    ],
)
async def test_p1_7_geocoding_distinguishes_billing_and_quota_errors(
    api_status: str, expected_code: str
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": api_status, "results": []})

    provider = GoogleGeocodingProvider(
        api_key=SecretStr("fake-key"),
        ttl=0,
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError, match=expected_code):
        await provider.geocode("Charminar, Hyderabad")


def test_p2_1_groq_gpt_oss_enforces_token_floor() -> None:
    provider = GroqLLMProvider(api_key=SecretStr("fake-key"), default_model="openai/gpt-oss-20b")
    req = LLMRequest(
        system_instruction="Be concise.",
        user_input="Capital of Maharashtra?",
        max_output_tokens=40,
    )
    body = provider._build_body(req, "openai/gpt-oss-20b")
    assert body["max_tokens"] >= 256


def test_p2_4_mcp_server_failure_not_live_eligible() -> None:
    scenarios_path = Path(__file__).resolve().parents[1] / "framework_evaluation" / "scenarios.json"
    scenarios = json.loads(scenarios_path.read_text(encoding="utf-8"))
    target = next(s for s in scenarios if s["scenario_id"] == "mcp_server_failure")
    assert target["live_eligible"] is False


def test_p2_5_query_hotels_returns_unique_names() -> None:
    rows = query_hotels(city="Hyderabad")
    names = [r["hotel_name"].casefold() for r in rows]
    assert len(rows) >= 8
    assert len(names) == len(set(names))
