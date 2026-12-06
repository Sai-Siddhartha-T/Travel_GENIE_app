"""Model-backed roles are opt-in. Deterministic runs use ordinary typed executors."""
from crewai import Agent, BaseLLM, Crew, Task
from pydantic import BaseModel

from app.schemas.attraction import AttractionSearchResult
from app.schemas.travel import TravelRequest
from .models import DeterministicPlanner, Visit


class Itinerary(BaseModel):
    visits: list[Visit]


class Roles:
    def __init__(self, model: str | BaseLLM | None = None) -> None:
        self.model = model

    async def task[T: BaseModel](self, role: str, goal: str, data: str, schema: type[T]) -> T:
        agent = Agent(role=role, goal=goal, backstory="Travel-Genie trip planning specialist.",
                      llm=self.model, allow_delegation=False)
        task = Task(description=goal + "\nInput data: {payload}", expected_output="JSON matching the output schema",
                    agent=agent, output_pydantic=schema)
        result = await Crew(agents=[agent], tasks=[task], verbose=False).akickoff(inputs={"payload": data})
        return schema.model_validate(result.pydantic)

    async def extract(self, raw: dict) -> TravelRequest:
        trip = TravelRequest.model_validate(raw)
        if self.model:
            extracted = await self.task("Travel Requirement Analyst", "Extract the supplied trip requirements.",
                                        trip.model_dump_json(), TravelRequest)
            if extracted != trip:
                raise ValueError("Agent changed supplied trip requirements")
        return trip

    async def research(self, evidence: AttractionSearchResult) -> AttractionSearchResult:
        if self.model:
            result = await self.task("Attraction Research Agent", "Return the supplied MCP records with provenance.",
                                     evidence.model_dump_json(), AttractionSearchResult)
            if result != evidence:
                raise ValueError("Agent changed MCP evidence")
        return evidence

    async def plan(self, trip: TravelRequest, found: AttractionSearchResult) -> list[Visit]:
        ids = [place.place_id for place in found.attractions]
        if not self.model or not ids:
            return DeterministicPlanner().plan(trip, ids)
        plan = await self.task("Itinerary Planner", "Schedule each discovered place once within the trip dates.",
                               trip.model_dump_json() + "\n" + found.model_dump_json(), Itinerary)
        if sorted(v.place_id for v in plan.visits) != sorted(ids) or any(
            not trip.departure_date <= visit.date <= trip.return_date for visit in plan.visits
        ):
            raise ValueError("Planner returned invalid dates or places")
        return plan.visits

