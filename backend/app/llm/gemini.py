"""Google Gemini LLM provider adapter (Milestone 5.4.2)."""

import asyncio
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
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiLLMProvider:
    """Async Google Gemini adapter implementing LLMProvider."""

    def __init__(
        self,
        api_key: SecretStr | None,
        default_model: str = "gemini-3.5-flash-lite",
        max_retries: int = 1,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.api_key = api_key
        self.default_model = default_model
        self.max_retries = max(0, max_retries)
        self.transport = transport

    def _require_key(self) -> str:
        if self.api_key is None or not self.api_key.get_secret_value().strip():
            raise ProviderConfigurationError("GEMINI_API_KEY is not configured")
        return self.api_key.get_secret_value()

    async def _post_generate(self, model: str, body: dict, timeout: float) -> dict:
        key = self._require_key()
        url = f"{GEMINI_BASE_URL}/models/{model}:generateContent"
        headers = {"x-goog-api-key": key, "Content-Type": "application/json"}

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
                raise ProviderTimeoutError("Gemini request timed out") from exc
            except httpx.RequestError as exc:
                if attempt < self.max_retries:
                    continue
                raise ProviderUnavailableError("Gemini service unreachable") from exc

            if response.status_code in (401, 403):
                raise ProviderAuthenticationError("Gemini authentication failed")
            if response.status_code == 429:
                if attempt < self.max_retries:
                    continue
                raise ProviderRateLimitError("Gemini rate limit exceeded")
            if response.status_code >= 500:
                if attempt < self.max_retries:
                    continue
                raise ProviderUnavailableError(f"Gemini server error ({response.status_code})")
            if not response.is_success:
                raise ProviderResponseError(f"Gemini invalid request ({response.status_code})")

            try:
                data = response.json()
            except ValueError as exc:
                raise ProviderResponseError("Gemini returned invalid JSON") from exc
            if not isinstance(data, dict):
                raise ProviderResponseError("Gemini response must be a JSON object")
            return data

        raise ProviderUnavailableError("Gemini request failed after retries")

    def _build_body(self, request: LLMRequest, json_mode: bool = False) -> dict:
        gen_cfg: dict = {
            "temperature": request.temperature,
            "maxOutputTokens": request.max_output_tokens,
        }
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
        return {
            "system_instruction": {"parts": [{"text": request.system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": request.user_input}]}],
            "generationConfig": gen_cfg,
        }

    def _parse_response(self, data: dict, model: str, request: LLMRequest, latency_ms: float) -> LLMResponse:
        candidates = data.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ProviderResponseError("Gemini response missing candidates")
        first = candidates[0]
        parts = ((first.get("content") or {}).get("parts")) if isinstance(first, dict) else None
        if not isinstance(parts, list) or not parts or not isinstance(parts[0].get("text"), str):
            raise ProviderResponseError("Gemini response missing text part")

        usage_meta = data.get("usageMetadata")
        usage = None
        if isinstance(usage_meta, dict):
            usage = TokenUsage(
                prompt_tokens=int(usage_meta.get("promptTokenCount", 0)),
                completion_tokens=int(usage_meta.get("candidatesTokenCount", 0)),
                total_tokens=int(usage_meta.get("totalTokenCount", 0)),
            )

        return LLMResponse(
            content=parts[0]["text"],
            provider="gemini",
            model=model,
            usage=usage,
            latency_ms=latency_ms,
            finish_reason=str(first.get("finishReason", "STOP")),
            request_id=request.request_id,
        )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        t0 = time.monotonic()
        data = await self._post_generate(model, self._build_body(request), request.timeout_seconds)
        return self._parse_response(data, model, request, (time.monotonic() - t0) * 1000.0)

    async def generate_structured(
        self, request: LLMRequest, schema: type[T]
    ) -> tuple[LLMResponse, T]:
        model = request.model or self.default_model
        t0 = time.monotonic()
        body = self._build_body(request, json_mode=True)
        body["generationConfig"]["responseJsonSchema"] = schema.model_json_schema()
        data = await self._post_generate(model, body, request.timeout_seconds)
        resp = self._parse_response(data, model, request, (time.monotonic() - t0) * 1000.0)
        try:
            parsed = schema.model_validate_json(resp.content)
        except ValidationError as exc:
            raise ProviderResponseError("Gemini structured output failed schema validation") from exc
        resp.structured_output = parsed.model_dump(mode="json")
        return resp, parsed

    async def health_check(self) -> bool:
        try:
            key = self._require_key()
            url = f"{GEMINI_BASE_URL}/models/{self.default_model}"
            async with httpx.AsyncClient(
                timeout=5.0, transport=self.transport, trust_env=False
            ) as client:
                res = await client.get(url, headers={"x-goog-api-key": key})
            return res.is_success
        except Exception:  # noqa: BLE001
            return False
