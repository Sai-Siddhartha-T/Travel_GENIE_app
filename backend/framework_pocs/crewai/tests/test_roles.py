"""Exercise the real Crew and Task machinery with an in-process model substitute."""
import asyncio

from crewai import BaseLLM

from app.schemas.attraction import Attraction, AttractionSearchResult
from app.schemas.travel import TravelRequest
from framework_pocs.crewai.roles import Itinerary, Roles, Visit


class FixedResponse(BaseLLM):
    answer: str = ""

    def call(self, messages, **kwargs) -> str:
        return "Final Answer: " + self.answer

    async def acall(self, messages, **kwargs) -> str:
        return self.call(messages, **kwargs)


def test_role_tasks_with_offline_provider() -> None:
    trip = TravelRequest(origin="Pune", destination="Hyderabad", departure_date="2027-01-01",
                         return_date="2027-01-03", travellers=2, budget=5000, currency="INR")
    evidence = AttractionSearchResult(destination=trip.destination, attractions=[
        Attraction(place_id="test", name="Test place", latitude=0, longitude=0,
                   category="Test", opening_hours_status="not_verified", source="mock_fixture")])
    visits = [Visit(date=trip.departure_date, place_id="test")]
    model = FixedResponse(model="in-process-test")
    roles = Roles(model)
    model.answer = trip.model_dump_json()
    assert asyncio.run(roles.extract(trip.model_dump(mode="json"))) == trip
    model.answer = evidence.model_dump_json()
    assert asyncio.run(roles.research(evidence)) == evidence
    model.answer = Itinerary(visits=visits).model_dump_json()
    assert asyncio.run(roles.plan(trip, evidence)) == visits
