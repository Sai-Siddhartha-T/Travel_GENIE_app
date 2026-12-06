from agent_framework import RunContext, step, workflow

from app.schemas.travel import TravelRequest
from .discovery import discover
from .models import Decision, DeterministicPlanner, Planner, State


@step
async def prepare(message: dict) -> dict:
    trip = TravelRequest.model_validate(message["travel_request"])
    found = await discover(trip)
    planner: Planner = DeterministicPlanner()
    visits = planner.plan(trip, [item.place_id for item in found.attractions])
    state = State(**message, extracted_requirements=trip, discovered_attractions=found,
                  proposed_itinerary=visits, workflow_status="awaiting_review" if visits else "no_attractions")
    return state.model_dump(mode="json")


@workflow
async def travel_review(message: dict, ctx: RunContext) -> dict:
    state = State.model_validate(await prepare(message))
    while state.workflow_status == "awaiting_review":
        response = await ctx.request_info(state.model_dump(mode="json"), response_type=dict,
                                          request_id=f"review-{state.itinerary_version}")
        decision = Decision.model_validate(response)
        decision.check(state)
        if decision.feedback:
            state.human_feedback.append(decision.feedback)
        if decision.decision == "modify":
            # The deterministic revision contract accepts an explicit ordered subset.
            ids = [pid.strip() for pid in decision.feedback.split(",")]
            allowed = {item.place_id for item in state.discovered_attractions.attractions}
            if len(set(ids)) != len(ids) or not set(ids) <= allowed:
                raise ValueError("Modification requires comma-separated unique discovered place IDs")
            revised = DeterministicPlanner().plan(state.extracted_requirements, ids)
            if revised == state.proposed_itinerary:
                raise ValueError("Revision must change the itinerary")
            state.proposed_itinerary = revised
            state.itinerary_version += 1
        elif decision.decision == "approve":
            state.final_itinerary = state.proposed_itinerary
            state.approval_status = "approved"
            state.workflow_status = "completed"
        else:
            state.approval_status = "rejected"
            state.workflow_status = "rejected"
    return state.model_dump(mode="json")
