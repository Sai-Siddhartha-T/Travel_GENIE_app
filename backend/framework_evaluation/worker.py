from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from time import perf_counter
from typing import Any

for _noisy in ("httpx", "httpx2", "httpcore", "httpcore.http11", "httpcore.connection"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)

from .config import ProviderConfig
from .models import EvaluationScenario, ModelProposal
from .providers import classify_provider_error
from .reliability import call_with_bounded_retries
from .scoring import normalize_output_text

SYSTEM_PROMPT = """You are one travel itinerary planning agent in a controlled evaluation.
Return exactly one JSON object matching the supplied ModelProposal schema. Do not use
markdown or add fields. Only use attraction IDs and names from the MCP evidence.
Do not invent opening hours, prices, or other facts. The supplied synthetic prices and
opening windows are test-only constraints, not external facts. Ask concise clarifying
questions instead of claiming that missing or contradictory requirements were satisfied.
"""


class InvalidModelOutputError(ValueError):
    pass


class WorkerExecutionError(Exception):
    def __init__(self, cause: Exception, request_attempts: int) -> None:
        super().__init__("Framework worker failed")
        self.cause = cause
        self.request_attempts = request_attempts


def build_prompt(scenario: EvaluationScenario, attractions: list[dict[str, Any]]) -> str:
    payload = {
        "scenario_id": scenario.scenario_id,
        "user_input": scenario.user_input,
        "travel_request": scenario.travel_request,
        "mcp_attraction_evidence": attractions,
        "evaluation_constraints": scenario.constraints,
        "required_output_schema": ModelProposal.model_json_schema(),
    }
    return json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def _read_usage(usage: Any) -> tuple[int | None, int | None]:
    if usage is None:
        return None, None
    if hasattr(usage, "model_dump"):
        usage = usage.model_dump()
    if not isinstance(usage, dict):
        input_tokens = getattr(usage, "input_token_count", getattr(usage, "prompt_tokens", None))
        output_tokens = getattr(usage, "output_token_count", getattr(usage, "completion_tokens", None))
        return (
            input_tokens if isinstance(input_tokens, int) else None,
            output_tokens if isinstance(output_tokens, int) else None,
        )
    input_tokens = usage.get("input_token_count", usage.get("prompt_tokens"))
    output_tokens = usage.get("output_token_count", usage.get("completion_tokens"))
    return (
        input_tokens if isinstance(input_tokens, int) else None,
        output_tokens if isinstance(output_tokens, int) else None,
    )


async def _call_maf(config: ProviderConfig, prompt: str) -> tuple[str, int | None, int | None]:
    from agent_framework import Agent
    from agent_framework.openai import OpenAIChatCompletionClient
    from openai import AsyncOpenAI

    sdk_client = AsyncOpenAI(
        api_key=config.api_key,
        base_url=config.base_url,
        timeout=config.timeout_seconds,
        max_retries=0,
    )
    chat_client = OpenAIChatCompletionClient(model=config.model, async_client=sdk_client)
    try:
        response = await Agent(client=chat_client, instructions=SYSTEM_PROMPT).run(prompt)
        input_tokens, output_tokens = _read_usage(response.usage_details)
        return response.text, input_tokens, output_tokens
    finally:
        await sdk_client.close()


async def _call_autogen(config: ProviderConfig, prompt: str) -> tuple[str, int | None, int | None]:
    from autogen_agentchat.agents import AssistantAgent  # pyright: ignore[reportMissingImports]
    from autogen_core.models import ModelInfo  # pyright: ignore[reportMissingImports]
    from autogen_ext.models.openai import OpenAIChatCompletionClient  # pyright: ignore[reportMissingImports]

    text_only_model_info: ModelInfo = {
        "vision": False,
        "function_calling": config.function_calling,
        "json_output": config.structured_output,
        "structured_output": config.structured_output,
        "family": "unknown",
    }
    client = OpenAIChatCompletionClient(
        model=config.model,
        api_key=config.api_key,
        base_url=config.base_url,
        timeout=config.timeout_seconds,
        max_retries=0,
        model_info=text_only_model_info,
    )
    try:
        result = await AssistantAgent(
            name="travel_planner",
            model_client=client,
            system_message=SYSTEM_PROMPT,
            reflect_on_tool_use=False,
        ).run(task=prompt)
        message = result.messages[-1]
        raw = getattr(message, "content", "")
        input_tokens, output_tokens = _read_usage(getattr(message, "models_usage", None))
        return normalize_output_text(raw), input_tokens, output_tokens
    finally:
        await client.close()


async def _call_crewai(config: ProviderConfig, prompt: str) -> tuple[str, int | None, int | None]:
    from crewai import Agent, Crew, LLM, Process, Task  # pyright: ignore[reportMissingImports]

    llm = LLM(
        model=config.model,
        provider="openai",
        api_key=config.api_key,
        base_url=config.base_url,
        timeout=config.timeout_seconds,
        max_retries=0,
        temperature=0,
    )
    agent = Agent(
        role="Travel itinerary planner",
        goal="Return the requested JSON itinerary, grounded in the supplied evidence.",
        backstory="A controlled evaluation agent that follows supplied constraints.",
        llm=llm,
        allow_delegation=False,
        max_iter=1,
        verbose=False,
    )
    task = Task(
        description=prompt,
        expected_output="One JSON object matching ModelProposal",
        agent=agent,
    )
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    result = await crew.akickoff()
    usage = getattr(crew, "usage_metrics", None)
    if usage is None:
        usage = getattr(result, "token_usage", None)
    input_tokens, output_tokens = _read_usage(usage)
    return normalize_output_text(result.raw), input_tokens, output_tokens


FRAMEWORK_CALLS = {
    "microsoft_agent_framework": _call_maf,
    "autogen": _call_autogen,
    "crewai": _call_crewai,
}


async def run_worker(payload: dict[str, Any]) -> dict[str, Any]:
    scenario = EvaluationScenario.model_validate(payload["scenario"])
    provider_mode = payload.get("provider_mode", "live")
    if provider_mode not in {"live", "mocked"}:
        raise ValueError("provider_mode must be live or mocked")
    latency_ms = 0.0
    provider = "mocked-fixture"
    model: str | None = None
    if scenario.mocked_output is not None:
        raw = scenario.mocked_output
        input_tokens = output_tokens = None
        attempts = 0
    else:
        config = ProviderConfig.from_env()
        model = config.model
        provider = (
            "mocked-openai-compatible" if provider_mode == "mocked" else config.provider
        )
        framework = payload["framework"]
        operation = FRAMEWORK_CALLS.get(framework)
        if operation is None:
            raise ValueError("Unknown framework adapter")
        prompt = build_prompt(scenario, payload.get("attractions", []))
        attempts = 0

        async def invoke() -> tuple[str, int | None, int | None]:
            nonlocal attempts
            attempts += 1
            return await operation(config, prompt)

        started = perf_counter()
        try:
            raw, input_tokens, output_tokens = await call_with_bounded_retries(
                invoke,
                timeout_seconds=config.timeout_seconds,
                max_attempts=int(os.environ.get("TRAVEL_GENIE_MAX_ATTEMPTS", "2")),
                base_delay_seconds=float(
                    os.environ.get("TRAVEL_GENIE_RETRY_DELAY_SECONDS", "1")
                ),
                max_retry_after_seconds=float(
                    os.environ.get("TRAVEL_GENIE_MAX_RETRY_AFTER_SECONDS", "30")
                ),
            )
        except Exception as exc:
            raise WorkerExecutionError(exc, attempts) from exc
        if not normalize_output_text(raw).strip():
            raise WorkerExecutionError(InvalidModelOutputError(), attempts)
        latency_ms = (perf_counter() - started) * 1000
    if scenario.mocked_output is not None:
        latency_ms = 0.0
    return {
        "framework": payload.get("framework"),
        "scenario_id": scenario.scenario_id,
        "provider": provider,
        "model": model,
        "raw_output": normalize_output_text(raw),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "agent_turns": attempts,
        "request_attempts": attempts,
        "latency_ms": latency_ms,
        "status": "completed",
        "execution_mode": (
            "mocked" if scenario.mocked_output is not None or provider_mode == "mocked"
            else "live"
        ),
    }


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        print(json.dumps(asyncio.run(run_worker(payload))))
    except WorkerExecutionError as exc:
        if isinstance(exc.cause, InvalidModelOutputError):
            failure = {
                "failure_kind": "invalid_model_output",
                "error_code": "invalid_model_output",
                "http_status": None,
                "retry_after_seconds": None,
                "rate_limit_headers": {},
            }
        else:
            failure = classify_provider_error(exc.cause)
        print(json.dumps({
            "status": "failed",
            **failure,
            "request_attempts": exc.request_attempts,
        }))
        raise SystemExit(1)
    except Exception as exc:
        if isinstance(exc, (ValueError, KeyError)):
            failure = {
                "failure_kind": "invalid_evaluation_request",
                "error_code": "invalid_evaluation_request",
                "http_status": None,
                "retry_after_seconds": None,
                "rate_limit_headers": {},
            }
        else:
            failure = classify_provider_error(exc)
        print(json.dumps({"status": "failed", **failure, "request_attempts": 0}))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
