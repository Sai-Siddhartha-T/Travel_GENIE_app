"""Groq OpenAI-compatible LLM provider adapter (Milestone 5.4.3)."""

import asyncio
import json
import time
from typing import TypeVar

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

from app.llm.contracts import LLMRequest, LLMResponse, TokenUsage
from app.llm.exceptions import (
    ProviderAuthenticationError,
    ProviderConfigurationError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)

T = TypeVar("T", bound=BaseModel)
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqLLMProvider:
    """Async Groq adapter implementing LLMProvider."""

    def __init__(
        self,
        api_key: SecretStr | None,
        default_model: str = "openai/gpt-oss-20b",
        base_url: str = GROQ_BASE_URL,
        max_retries: int = 1,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.api_key = api_key
        self.default_model = default_model
        self.base_url = base_url.rstrip("/")
        self.max_retries = max(0, max_retries)
        self.transport = transport

    def _require_key(self) -> str:
        if self.api_key is None or not self.api_key.get_secret_value().strip():
            raise ProviderConfigurationError("GROQ_API_KEY is not configured")
        return self.api_key.get_secret_value()

    async def _post_chat(self, body: dict, timeout: float) -> dict:
        key = self._require_key()
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

        for attempt in range(self.max_retries + 1):
            try:
                async with (
                    asyncio.timeout(timeout),
                    httpx.AsyncClient(
                        timeout=timeout, transport=self.transport, trust_env=False
                    ) as client,
                ):
                    response = await client.post(url, headers=headers, json=body)
            except (TimeoutError, httpx.TimeoutException) as exc:
                if attempt < self.max_retries:
                    continue
                raise ProviderTimeoutError("Groq request timed out") from exc
            except httpx.RequestError as exc:
                if attempt < self.max_retries:
                    continue
                raise ProviderUnavailableError("Groq service unreachable") from exc

            if response.status_code in (401, 403):
                raise ProviderAuthenticationError("Groq authentication failed")
            if response.status_code == 429:
                if attempt < self.max_retries:
                    continue
                raise ProviderRateLimitError("Groq rate limit exceeded")
            if response.status_code >= 500:
                if attempt < self.max_retries:
                    continue
                raise ProviderUnavailableError(f"Groq server error ({response.status_code})")
            if not response.is_success:
                raise ProviderResponseError(f"Groq invalid request ({response.status_code})")

            try:
                data = response.json()
            except ValueError as exc:
                raise ProviderResponseError("Groq returned invalid JSON") from exc
            if not isinstance(data, dict):
                raise ProviderResponseError("Groq response must be a JSON object")
            return data

        raise ProviderUnavailableError("Groq request failed after retries")

    def _build_body(self, request: LLMRequest, model: str, json_mode: bool = False) -> dict:
        max_tokens = request.max_output_tokens
        if "gpt-oss" in model.casefold() and (max_tokens is None or max_tokens < 256):
            # Reasoning tokens consume part of max_tokens on gpt-oss models.
            max_tokens = 256
        body: dict = {
            "model": model,
            "messages": [
                {"role": "system", "content": request.system_instruction},
                {"role": "user", "content": request.user_input},
            ],
            "temperature": request.temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        return body

    def _parse_response(
        self, data: dict, model: str, request: LLMRequest, latency_ms: float
    ) -> LLMResponse:
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderResponseError("Groq response missing choices")
        first = choices[0]
        msg = first.get("message") if isinstance(first, dict) else None
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, str):
            raise ProviderResponseError("Groq response missing message content")

        raw_usage = data.get("usage")
        usage = None
        if isinstance(raw_usage, dict):
            usage = TokenUsage(
                prompt_tokens=int(raw_usage.get("prompt_tokens", 0)),
                completion_tokens=int(raw_usage.get("completion_tokens", 0)),
                total_tokens=int(raw_usage.get("total_tokens", 0)),
            )

        return LLMResponse(
            content=content,
            provider="groq",
            model=str(data.get("model") or model),
            usage=usage,
            latency_ms=latency_ms,
            finish_reason=str(first.get("finish_reason") or "stop"),
            request_id=request.request_id,
        )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        t0 = time.monotonic()
        data = await self._post_chat(self._build_body(request, model), request.timeout_seconds)
        return self._parse_response(data, model, request, (time.monotonic() - t0) * 1000.0)

    async def generate_structured(
        self, request: LLMRequest, schema: type[T]
    ) -> tuple[LLMResponse, T]:
        model = request.model or self.default_model
        t0 = time.monotonic()
        body = self._build_body(request, model, json_mode=True)
        body["messages"][0]["content"] += "\nReturn a JSON object matching this JSON Schema: " + json.dumps(schema.model_json_schema())
        data = await self._post_chat(body, request.timeout_seconds)
        resp = self._parse_response(data, model, request, (time.monotonic() - t0) * 1000.0)
        try:
            parsed = schema.model_validate_json(resp.content)
        except ValidationError as exc:
            raise ProviderResponseError("Groq structured output failed schema validation") from exc
        resp.structured_output = parsed.model_dump(mode="json")
        return resp, parsed

    async def health_check(self) -> bool:
        try:
            key = self._require_key()
            url = f"{self.base_url}/models"
            async with httpx.AsyncClient(
                timeout=5.0, transport=self.transport, trust_env=False
            ) as client:
                res = await client.get(url, headers={"Authorization": f"Bearer {key}"})
            return res.is_success
        except Exception:  # noqa: BLE001
            return False
