from uuid import uuid4

from crewai.flow.flow import Flow, listen, start
from pydantic import BaseModel, Field

from app.schemas.travel import TravelRequest
from app.schemas.attraction import AttractionSearchResult
from .discovery import discover
from .models import Decision, DeterministicPlanner, State
from .roles import Roles


class Inputs(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    request: dict = Field(default_factory=dict)


class ProposalFlow(Flow[Inputs]):
    def __init__(self, roles: Roles) -> None:
        super().__init__()
        self.roles = roles

    @start()
    async def extract(self) -> TravelRequest:
        return await self.roles.extract(self.state.request)

    @listen(extract)
    async def research(self, trip: TravelRequest) -> tuple[TravelRequest, AttractionSearchResult]:
        return trip, await self.roles.research(await discover(trip))

    @listen(research)
    async def propose(self, evidence: tuple[TravelRequest, AttractionSearchResult]) -> State:
        trip, found = evidence
        visits = await self.roles.plan(trip, found)
        return State(workflow_id=self.state.id, travel_request=self.state.request, extracted_requirements=trip,
                     discovered_attractions=found, proposed_itinerary=visits,
                     workflow_status="awaiting_review" if visits else "no_attractions")


class ReviewFlow(Flow):
    @start()
    def apply_decision(self) -> State:
        state = State.model_validate(self.state["review"])
        decision = Decision.model_validate(self.state["decision"])
        decision.check(state)
        if decision.feedback:
            state.human_feedback.append(decision.feedback)
        if decision.decision == "modify":
            ids = [pid.strip() for pid in decision.feedback.split(",")]
            allowed = {a.place_id for a in state.discovered_attractions.attractions}
            if len(set(ids)) != len(ids) or not set(ids) <= allowed:
                raise ValueError("Modification requires unique discovered place IDs")
            visits = DeterministicPlanner().plan(state.extracted_requirements, ids)
            if visits == state.proposed_itinerary:
                raise ValueError("Revision must change the itinerary")
            state.proposed_itinerary = visits
            state.itinerary_version += 1
        elif decision.decision == "approve":
            state.final_itinerary = state.proposed_itinerary
            state.approval_status = "approved"
            state.workflow_status = "completed"
        else:
            state.approval_status = "rejected"
            state.workflow_status = "rejected"
        return state

