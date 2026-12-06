"""Bounded AutoGen AgentChat subsystem for attraction research.

This module is invoked by a LangGraph node as a bounded task. It owns only its
internal team execution state and returns a structured, validated result. It
never touches workflow lifecycle state or approvals.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable, Sequence
from typing import Literal
from uuid import UUID

from autogen_agentchat.agents import BaseChatAgent
from autogen_agentchat.base import Response
from autogen_agentchat.conditions import SourceMatchTermination
from autogen_agentchat.messages import BaseAgentEvent, BaseChatMessage, TextMessage
from autogen_agentchat.teams import SelectorGroupChat
from autogen_core import CancellationToken
from autogen_ext.models.replay import ReplayChatCompletionClient
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.core.config import settings
from app.schemas.attraction import Attraction, AttractionSearchResult

Discovery = Callable[..., Awaitable[AttractionSearchResult]]


class AttractionResearchInput(BaseModel):
    """Explicit input contract for the bounded research subsystem."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: UUID
    destination: str = Field(min_length=2)
    interests: list[str] = Field(default_factory=list)
    category: str | None = None


class AttractionResearchOutput(BaseModel):
    """Structured, validated output returned to LangGraph."""

    model_config = ConfigDict(extra="forbid")

    destination: str = Field(min_length=2)
    attractions: list[Attraction]
    is_mock: bool = True
    generated_by: Literal["autogen_agentchat"] = "autogen_agentchat"

    @model_validator(mode="after")
    def validate_provenance(self) -> "AttractionResearchOutput":
        allowed_sources = {
            "mock_fixture",
            "google_places",
            "serpapi_google_maps",
            "curated_city_catalog",
        }
        place_ids: set[str] = set()
        has_mock = False
        has_google = False
        for attraction in self.attractions:
            if attraction.source not in allowed_sources:
                raise ValueError(
                    f"Research output contains non-fixture attraction provenance: {attraction.source}"
                )
            if attraction.source == "mock_fixture":
                has_mock = True
                if attraction.opening_hours_status == "verified":
                    raise ValueError("Mock fixture opening hours must remain unverified")
            else:
                has_google = True
            if attraction.place_id in place_ids:
                raise ValueError(
                    f"Research output contains duplicate place ID: {attraction.place_id}"
                )
            place_ids.add(attraction.place_id)

        if has_mock and not self.is_mock:
            raise ValueError("Research output must preserve mock provenance")
        if has_google and not has_mock and self.is_mock:
            raise ValueError("Research output with google_places provenance must set is_mock=False")
        return self


class AgentSubsystemError(RuntimeError):
    """Base class for bounded AutoGen subsystem failures."""

    code = "agent_subsystem_error"


class AgentSubsystemTimeout(AgentSubsystemError):
    code = "agent_timeout"


class AgentSubsystemValidationError(AgentSubsystemError):
    code = "agent_invalid_output"


class AgentSubsystemTransientError(AgentSubsystemError):
    code = "agent_transient_failure"


class _ResearchAgent(BaseChatAgent):
    """Shared base for deterministic AgentChat participants."""

    def __init__(self, name: str, description: str) -> None:
        super().__init__(name, description)

    @property
    def produced_message_types(self) -> Sequence[type[BaseChatMessage]]:
        return [TextMessage]

    async def on_reset(self, cancellation_token: CancellationToken) -> None:
        return None


class Researcher(_ResearchAgent):
    """Calls the MCP attraction tool through the shared tool layer."""

    def __init__(self, name: str, description: str, discover: Discovery) -> None:
        super().__init__(name, description)
        self._discover = discover

    async def on_messages(
        self, messages: Sequence[BaseChatMessage], cancellation_token: CancellationToken
    ) -> Response:
        data = json.loads(messages[-1].to_text())
        research_input = AttractionResearchInput.model_validate(data)
        if research_input.category is not None:
            found = await self._discover(
                research_input.destination,
                research_input.interests,
                category=research_input.category,
            )
        else:
            found = await self._discover(research_input.destination, research_input.interests)
        payload = {
            "input": research_input.model_dump(mode="json"),
            "found": found.model_dump(mode="json"),
        }
        return Response(
            chat_message=TextMessage(content=json.dumps(payload), source=self.name)
        )


class Curator(_ResearchAgent):
    """Validates and normalizes the researcher output into the final contract."""

    async def on_messages(
        self, messages: Sequence[BaseChatMessage], cancellation_token: CancellationToken
    ) -> Response:
        data = json.loads(messages[-1].to_text())
        research_input = AttractionResearchInput.model_validate(data["input"])
        found = AttractionSearchResult.model_validate(data["found"])
        if found.destination != research_input.destination:
            raise ValueError("Researcher returned a different destination")
        output = AttractionResearchOutput(
            destination=found.destination,
            attractions=found.attractions,
            is_mock=found.is_mock,
        )
        return Response(
            chat_message=TextMessage(content=output.model_dump_json(), source=self.name)
        )


def _select(messages: Sequence[BaseAgentEvent | BaseChatMessage]) -> str:
    return {"langgraph": "researcher", "researcher": "curator"}[messages[-1].source]


def build_attraction_team(discover: Discovery) -> SelectorGroupChat:
    """Build the bounded AutoGen AgentChat team (no live model calls)."""
    return SelectorGroupChat(
        [
            Researcher("researcher", "MCP attraction research agent", discover),
            Curator("curator", "Attraction result curator and validator"),
        ],
        model_client=ReplayChatCompletionClient([]),
        selector_func=_select,
        termination_condition=SourceMatchTermination(["curator"]),
        max_turns=2,
    )


def parse_research_output(text: str, research_input: AttractionResearchInput) -> AttractionResearchOutput:
    """Validate raw team output before it can enter authoritative state."""
    try:
        output = AttractionResearchOutput.model_validate_json(text)
    except ValidationError as exc:
        raise AgentSubsystemValidationError(
            f"AutoGen research output failed validation: {exc}"
        ) from exc
    if output.destination.casefold() != research_input.destination.casefold():
        raise AgentSubsystemValidationError(
            "AutoGen research output destination does not match the request"
        )
    return output


async def run_attraction_research(
    research_input: AttractionResearchInput,
    *,
    discover: Discovery | None = None,
    timeout_seconds: float | None = None,
) -> AttractionResearchOutput:
    """Run the bounded AutoGen team and return a validated structured result."""
    if discover is None:
        from app.agents.discovery import discover_attractions

        discover = discover_attractions

    team = build_attraction_team(discover)
    task = TextMessage(content=research_input.model_dump_json(), source="langgraph")
    timeout = settings.autogen_timeout_seconds if timeout_seconds is None else timeout_seconds

    try:
        async with asyncio.timeout(timeout):
            result = await team.run(task=task)
    except TimeoutError as exc:
        raise AgentSubsystemTimeout("AutoGen research exceeded its timeout") from exc
    except AgentSubsystemError:
        raise
    except Exception as exc:  # noqa: BLE001 - bounded subsystem boundary
        raise AgentSubsystemTransientError(f"AutoGen research failed: {exc}") from exc

    if not result.messages:
        raise AgentSubsystemValidationError("AutoGen team returned no messages")
    last = result.messages[-1]
    if last.source != "curator":
        raise AgentSubsystemValidationError(
            f"AutoGen team stopped before the curator: {result.stop_reason}"
        )
    return parse_research_output(last.to_text(), research_input)
