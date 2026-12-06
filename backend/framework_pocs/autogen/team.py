import json
from collections.abc import Mapping, Sequence
from typing import Any

from autogen_agentchat.agents import BaseChatAgent
from autogen_agentchat.base import Response
from autogen_agentchat.conditions import SourceMatchTermination
from autogen_agentchat.messages import BaseAgentEvent, BaseChatMessage, TextMessage
from autogen_agentchat.teams import SelectorGroupChat
from autogen_core import CancellationToken
from autogen_ext.models.replay import ReplayChatCompletionClient
from app.schemas.travel import TravelRequest
from app.schemas.attraction import AttractionSearchResult
from .discovery import discover
from .models import Decision, DeterministicPlanner, State, Visit


def revision(state: State, feedback: str) -> list[Visit]:
    ids = [pid.strip() for pid in feedback.split(",")]
    allowed = {a.place_id for a in state.discovered_attractions.attractions}
    if len(set(ids)) != len(ids) or not set(ids) <= allowed:
        raise ValueError("Modification requires unique discovered place IDs")
    visits = DeterministicPlanner().plan(state.extracted_requirements, ids)
    if visits == state.proposed_itinerary:
        raise ValueError("Revision must change the itinerary")
    return visits


class TravelAgent(BaseChatAgent):
    @property
    def produced_message_types(self) -> Sequence[type[BaseChatMessage]]:
        return [TextMessage]

    def reply(self, payload: dict) -> Response:
        return Response(chat_message=TextMessage(content=json.dumps(payload), source=self.name))

    async def on_reset(self, cancellation_token: CancellationToken) -> None:
        pass


class Analyst(TravelAgent):
    async def on_messages(self, messages: Sequence[BaseChatMessage], cancellation_token: CancellationToken) -> Response:
        data = json.loads(messages[-1].to_text())
        trip = TravelRequest.model_validate(data["travel_request"])
        return self.reply({**data, "extracted_requirements": trip.model_dump(mode="json")})


class Researcher(TravelAgent):
    async def on_messages(self, messages: Sequence[BaseChatMessage], cancellation_token: CancellationToken) -> Response:
        data = json.loads(messages[-1].to_text())
        found = await discover(TravelRequest.model_validate(data["extracted_requirements"]))
        return self.reply({**data, "discovered_attractions": found.model_dump(mode="json")})


class Planner(TravelAgent):
    review: State | None = None

    async def save_state(self) -> Mapping[str, Any]:
        return {"review": self.review.model_dump(mode="json") if self.review else None}

    async def load_state(self, state: Mapping[str, Any]) -> None:
        self.review = State.model_validate(state["review"]) if state["review"] is not None else None

    async def on_reset(self, cancellation_token: CancellationToken) -> None:
        self.review = None

    async def on_messages(self, messages: Sequence[BaseChatMessage], cancellation_token: CancellationToken) -> Response:
        message = messages[-1]
        data = json.loads(message.to_text())
        if message.source == "human":
            if self.review is None:
                raise ValueError("Missing restored planner review")
            self.apply(Decision.model_validate(data))
        else:
            trip = TravelRequest.model_validate(data["extracted_requirements"])
            found = AttractionSearchResult.model_validate(data["discovered_attractions"])
            visits = DeterministicPlanner().plan(trip, [a.place_id for a in found.attractions])
            self.review = State(**data, proposed_itinerary=visits,
                                workflow_status="awaiting_review" if visits else "no_attractions")
        return self.reply(self.review.model_dump(mode="json"))

    def apply(self, decision: Decision) -> None:
        state = self.review
        if state is None:
            raise ValueError("Missing pending review")
        decision.check(state)
        if decision.feedback:
            state.human_feedback.append(decision.feedback)
        if decision.decision == "modify":
            state.proposed_itinerary = revision(state, decision.feedback)
            state.itinerary_version += 1
        elif decision.decision == "approve":
            state.final_itinerary = state.proposed_itinerary
            state.approval_status = "approved"
            state.workflow_status = "completed"
        else:
            state.approval_status = "rejected"
            state.workflow_status = "rejected"


def select(messages: Sequence[BaseAgentEvent | BaseChatMessage]) -> str:
    return {"application": "analyst", "analyst": "researcher", "researcher": "planner",
            "human": "planner"}[messages[-1].source]


def build_team() -> SelectorGroupChat:
    return SelectorGroupChat(
        [Analyst("analyst", "Travel Requirement Analyst"), Researcher("researcher", "Attraction Research Agent"),
         Planner("planner", "Itinerary Planner")],
        model_client=ReplayChatCompletionClient([]), selector_func=select,
        termination_condition=SourceMatchTermination(["planner"]), max_turns=3,
    )

