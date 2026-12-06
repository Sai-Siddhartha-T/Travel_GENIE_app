"""Local Ollama LLM provider adapter (Milestone 7.2)."""

import asyncio
import time
from dataclasses import dataclass
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.contracts import LLMRequest, LLMResponse, TokenUsage
from app.llm.exceptions import (
    ProviderConfigurationError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)

OLLAMA_BASE_URL = "http://localhost:11434"

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class OllamaHealth:
    service_available: bool
    model_available: bool


class OllamaLLMProvider:
    """Async Ollama /api/chat adapter implementing LLMProvider."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        default_model: str = "llama3.2",
        max_retries: int = 1,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        if not base_url.strip():
            raise ProviderConfigurationError("OLLAMA_BASE_URL cannot be empty")
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.max_retries = max(0, max_retries)
        self.transport = transport

    async def _post_chat(self, body: dict, timeout: float) -> dict:
        url = f"{self.base_url}/api/chat"
        for attempt in range(self.max_retries + 1):
            try:
                async with (
                    asyncio.timeout(timeout),
                    httpx.AsyncClient(
                        timeout=timeout, transport=self.transport, trust_env=False
                    ) as client,
                ):
                    res = await client.post(url, json=body)
            except (TimeoutError, httpx.TimeoutException) as exc:
                if attempt < self.max_retries:
                    continue
                raise ProviderTimeoutError("Ollama request timed out") from exc
            except httpx.RequestError as exc:
                if attempt < self.max_retries:
                    continue
                raise ProviderUnavailableError("Ollama service unreachable") from exc

            if res.status_code == 429:
                if attempt < self.max_retries:
                    continue
                raise ProviderRateLimitError("Ollama rate limited request (429)")
            if res.status_code >= 500:
                if attempt < self.max_retries:
                    continue
                raise ProviderUnavailableError(f"Ollama server error ({res.status_code})")
            if not res.is_success:
                raise ProviderResponseError(f"Ollama invalid request ({res.status_code})")
            try:
                data = res.json()
            except ValueError as exc:
                raise ProviderResponseError("Ollama returned invalid JSON") from exc
            if not isinstance(data, dict):
                raise ProviderResponseError("Ollama response must be a JSON object")
            return data
        raise ProviderUnavailableError("Ollama request failed after retries")

    def _build_body(self, request: LLMRequest, model: str, json_mode: bool = False) -> dict:
        body: dict = {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": request.system_instruction},
                {"role": "user", "content": request.user_input},
            ],
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_output_tokens,
            },
        }
        if json_mode:
            body["format"] = "json"
        return body

    def _parse_response(
        self, data: dict, model: str, request: LLMRequest, latency_ms: float
    ) -> LLMResponse:
        msg = data.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, str):
            raise ProviderResponseError("Ollama response missing message.content")
        usage_obj = data.get("usage")
        if isinstance(usage_obj, dict):
            p = int(usage_obj.get("prompt_eval_count", usage_obj.get("prompt_tokens", 0)) or 0)
            c = int(usage_obj.get("completion_eval_count", usage_obj.get("completion_tokens", 0)) or 0)
            t = int(usage_obj.get("total_eval_count", usage_obj.get("total_tokens", p + c)) or (p + c))
            usage = TokenUsage(prompt_tokens=p, completion_tokens=c, total_tokens=t)
        else:
            prompt_eval = int(data.get("prompt_eval_count", 0) or 0)
            eval_count = int(data.get("eval_count", 0) or 0)
            usage = (
                TokenUsage(
                    prompt_tokens=prompt_eval,
                    completion_tokens=eval_count,
                    total_tokens=prompt_eval + eval_count,
                )
                if (prompt_eval or eval_count)
                else None
            )
        return LLMResponse(
            content=content,
            provider="ollama",
            model=str(data.get("model") or model),
            usage=usage,
            latency_ms=latency_ms,
            finish_reason=str(data.get("done_reason") or "stop"),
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
        data = await self._post_chat(
            self._build_body(request, model, json_mode=True), request.timeout_seconds
        )
        resp = self._parse_response(data, model, request, (time.monotonic() - t0) * 1000.0)
        try:
            parsed = schema.model_validate_json(resp.content)
        except ValidationError as exc:
            raise ProviderResponseError("Ollama structured output failed schema validation") from exc
        resp.structured_output = parsed.model_dump(mode="json")
        return resp, parsed

    async def check_health(self) -> OllamaHealth:
        try:
            async with httpx.AsyncClient(
                timeout=3.0, transport=self.transport, trust_env=False
            ) as client:
                res = await client.get(f"{self.base_url}/api/tags")
            if not res.is_success:
                return OllamaHealth(service_available=False, model_available=False)
            data = res.json()
            models = data.get("models", []) if isinstance(data, dict) else []
            target = self.default_model
            model_found = False
            for entry in models:
                if not isinstance(entry, dict):
                    continue
                for key in ("name", "model"):
                    val = entry.get(key)
                    if isinstance(val, str) and (
                        val == target or (":" not in target and val.split(":", 1)[0] == target)
                    ):
                        model_found = True
                        break
                if model_found:
                    break
            return OllamaHealth(service_available=True, model_available=model_found)
        except Exception:  # noqa: BLE001
            return OllamaHealth(service_available=False, model_available=False)

    async def health_check(self) -> bool:
        health = await self.check_health()
        return health.service_available and health.model_available
