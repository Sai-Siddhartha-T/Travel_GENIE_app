"""Unified LLM provider contracts and deterministic mock provider."""

from typing import Any, Protocol, TypeVar
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictStr

T = TypeVar("T", bound=BaseModel)


class TokenUsage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)


class LLMRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system_instruction: StrictStr = Field(min_length=1)
    user_input: StrictStr = Field(min_length=1)
    model: StrictStr | None = None
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_output_tokens: int = Field(default=1024, ge=1, le=32768)
    timeout_seconds: float = Field(default=30.0, gt=0, le=120.0)
    request_id: UUID = Field(default_factory=uuid4)


class LLMResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: StrictStr
    provider: StrictStr = Field(min_length=1)
    model: StrictStr = Field(min_length=1)
    usage: TokenUsage | None = None
    latency_ms: float = Field(ge=0.0)
    finish_reason: StrictStr = "stop"
    structured_output: dict[str, Any] | None = None
    request_id: UUID


class LLMProvider(Protocol):
    async def generate(self, request: LLMRequest) -> LLMResponse: ...
    async def generate_structured(
        self, request: LLMRequest, schema: type[T]
    ) -> tuple[LLMResponse, T]: ...
    async def health_check(self) -> bool: ...


class MockLLMProvider:
    """Deterministic offline LLM provider for automated testing."""

    def __init__(self, model: str = "deterministic-mock", canned_json: str | None = None):
        self.model = model
        self.canned_json = canned_json

    async def generate(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(
            content=self.canned_json or f"Mock response for: {request.user_input[:60]}",
            provider="mock",
            model=request.model or self.model,
            usage=TokenUsage(prompt_tokens=10, completion_tokens=10, total_tokens=20),
            latency_ms=1.0,
            finish_reason="stop",
            request_id=request.request_id,
        )

    async def generate_structured(
        self, request: LLMRequest, schema: type[T]
    ) -> tuple[LLMResponse, T]:
        raw = self.canned_json or "{}"
        parsed = schema.model_validate_json(raw)
        resp = LLMResponse(
            content=raw,
            provider="mock",
            model=request.model or self.model,
            usage=TokenUsage(prompt_tokens=10, completion_tokens=10, total_tokens=20),
            latency_ms=1.0,
            finish_reason="stop",
            structured_output=parsed.model_dump(mode="json"),
            request_id=request.request_id,
        )
        return resp, parsed

    async def health_check(self) -> bool:
        return True
