# Travel-Genie — Agentic Workflow Proof of Concept

## 1. Objective

Build a minimal agentic travel-planning workflow to evaluate AutoGen, CrewAI and Microsoft Agent Framework.

The same workflow, input data, mock tools and acceptance tests must be used for all three candidates.

## 2. Workflow

User Travel Request
→ Requirement Extraction
→ Attraction Discovery
→ Itinerary Generation
→ Human Approval
→ Approval / Rejection / Modification
→ Workflow Resumption
→ Persist Final Itinerary

## 3. Input Schema

TravelRequest:

- origin: string
- destination: string
- departure_date: date
- return_date: date
- travellers: integer
- interests: list[string]
- budget: number
- currency: string

Validate all inputs before starting the workflow.

## 4. Agent Responsibilities

### Requirement Extraction Agent
- Interpret the travel request.
- Extract structured requirements.
- Identify missing information.
- Request clarification where necessary.

### Attraction Discovery Agent
- Invoke the attraction discovery tool.
- Retrieve attraction names, coordinates and available metadata.
- Preserve source information.
- Never invent unavailable information.

### Itinerary Planning Agent
- Generate a proposed multi-day itinerary.
- Use the discovered attractions.
- Respect trip duration and user interests.
- Return structured output.

## 5. Mock MCP Tool

Create one MCP tool:

search_attractions(destination, interests)

For the initial POC, return deterministic fixture data.

Each result should contain:

- place_id
- name
- latitude
- longitude
- category
- opening_hours_status
- source

Clearly identify mock data. Do not represent it as live information.

## 6. Human-in-the-Loop

The workflow must pause when the itinerary is ready.

The human must be able to:

- Approve the itinerary.
- Reject the itinerary.
- Request modifications.

The workflow must resume from its saved state after receiving the decision.

Approval must be associated with the exact itinerary version being reviewed.

## 7. State Management

Maintain:

- workflow_id
- user_request
- extracted_requirements
- discovered_attractions
- proposed_itinerary
- itinerary_version
- approval_status
- human_feedback
- final_itinerary
- workflow_status

## 8. Required Test Scenarios

1. Valid request produces an itinerary.
2. Missing required information triggers clarification.
3. MCP tool returns valid structured results.
4. Workflow pauses for human approval.
5. Approval resumes the workflow.
6. Rejection prevents final approval.
7. Modification produces a revised itinerary.
8. Workflow resumes after process restart.
9. Invalid tool responses are handled safely.
10. Duplicate approval submissions do not cause duplicate execution.

## 9. Technical Constraints

- Use Python for the backend POC.
- Use the same LLM model for each framework.
- Use the same Pydantic schemas.
- Use the same mock MCP server.
- Use identical test scenarios.
- Keep framework-specific implementations isolated.
- Record execution errors and implementation complexity.
- Do not implement payments or real bookings in this POC.

## 10. Completion Criteria

The POC is complete when all three frameworks have been evaluated against the same workflow and test suite, with documented results and limitations.
