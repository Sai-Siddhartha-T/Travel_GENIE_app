"""Bridge between Travel-Genie LLMProvider and AutoGen 0.7.5 ChatCompletionClient."""

from typing import Any, Mapping, Sequence

from autogen_core.models import (
    ChatCompletionClient,
    CreateResult,
    LLMMessage,
    ModelCapabilities,
    ModelInfo,
    RequestUsage,
)
from pydantic import BaseModel

from app.llm.contracts import LLMProvider, LLMRequest


class LLMProviderChatCompletionClient(ChatCompletionClient):
    """Adapts any unified LLMProvider into an AutoGen 0.7.5 ChatCompletionClient."""

    def __init__(self, provider: LLMProvider, model_name: str = "unified-llm"):
        self._provider = provider
        self._model_name = model_name
        self._total_usage = RequestUsage(prompt_tokens=0, completion_tokens=0)

    @property
    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(vision=False, function_calling=False, json_output=True)

    @property
    def model_info(self) -> ModelInfo:
        return ModelInfo(
            vision=False,
            function_calling=False,
            json_output=True,
            family="unknown",
            structured_output=True,
        )

    async def create(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Any] = (),
        tool_choice: Any = "auto",
        json_output: bool | type[Any] | None = None,
        extra_create_args: Mapping[str, Any] = {},
        cancellation_token: Any = None,
    ) -> CreateResult:
        sys_parts: list[str] = []
        user_parts: list[str] = []
        for msg in messages:
            content = getattr(msg, "content", "")
            text = content if isinstance(content, str) else str(content)
            if type(msg).__name__ == "SystemMessage":
                sys_parts.append(text)
            else:
                user_parts.append(text)

        req = LLMRequest(
            system_instruction="\n".join(sys_parts) or "You are a Travel-Genie specialist.",
            user_input="\n".join(user_parts) or "Analyze the provided trip context.",
        )
        if isinstance(json_output, type) and issubclass(json_output, BaseModel):
            resp, structured = await self._provider.generate_structured(req, json_output)
            usage = RequestUsage(
                prompt_tokens=resp.usage.prompt_tokens if resp.usage else 0,
                completion_tokens=resp.usage.completion_tokens if resp.usage else 0,
            )
            self._total_usage = RequestUsage(
                prompt_tokens=self._total_usage.prompt_tokens + usage.prompt_tokens,
                completion_tokens=self._total_usage.completion_tokens + usage.completion_tokens,
            )
            return CreateResult(
                finish_reason="stop",
                content=structured.model_dump_json(),
                usage=usage,
                cached=False,
            )

        resp = await self._provider.generate(req)
        usage = RequestUsage(
            prompt_tokens=resp.usage.prompt_tokens if resp.usage else 0,
            completion_tokens=resp.usage.completion_tokens if resp.usage else 0,
        )
        self._total_usage = RequestUsage(
            prompt_tokens=self._total_usage.prompt_tokens + usage.prompt_tokens,
            completion_tokens=self._total_usage.completion_tokens + usage.completion_tokens,
        )
        return CreateResult(
            finish_reason="stop",
            content=resp.content,
            usage=usage,
            cached=False,
        )

    def create_stream(self, *args: Any, **kwargs: Any):
        raise NotImplementedError("Streaming is not enabled for bounded specialists")

    async def close(self) -> None:
        return None

    def actual_usage(self) -> RequestUsage:
        return self._total_usage

    def total_usage(self) -> RequestUsage:
        return self._total_usage

    def count_tokens(self, messages: Sequence[LLMMessage], *, tools: Sequence[Any] = ()) -> int:
        return sum(len(str(getattr(m, "content", ""))) // 4 for m in messages)

    def remaining_tokens(self, messages: Sequence[LLMMessage], *, tools: Sequence[Any] = ()) -> int:
        return max(0, 8192 - self.count_tokens(messages, tools=tools))
