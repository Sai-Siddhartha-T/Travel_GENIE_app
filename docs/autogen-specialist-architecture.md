# AutoGen Bounded Specialist Subsystem (Milestone 5.3)

## 1. Ownership and boundaries

- **LangGraph** (`backend/app/workflows/conversation_graph.py`) is the only
  top-level conversation orchestrator. It classifies intent, selects a
  specialist, projects context, invokes the bounded AutoGen task, validates the
  result and decides whether to use it or a grounded fallback. It owns no
  second workflow state machine.
- **AutoGen 0.7.5** (`backend/app/agents/specialists.py`) executes exactly one
  bounded specialist task per invocation. The real AutoGen runtime is used:
  an `AssistantAgent` calls an injected `ChatCompletionClient` with
  `output_content_type=SpecialistResponse`, and the agent runs inside a
  `RoundRobinGroupChat` with `max_turns` and a termination condition.
- **PostgreSQL** remains the sole authority for workflow, conversation,
  itinerary-version and HITL persistence.
- **OR-Tools** (`backend/app/services/optimization.py`) remains the sole
  authority for itinerary scheduling and ordering. No second optimizer exists.
- **Approval is not booking authorization.** HITL approval only records the
  final itinerary version; no booking, payment or reservation side effect is
  performed.

## 2. Actual AutoGen execution path

`run_bounded_specialist(request)` performs the following:

1. Builds a `ChatCompletionClient`. The default is a deterministic
   `ReplayChatCompletionClient` containing grounded model output. Tests inject
   recording, blocking or malformed-output clients through `client_factory`.
   No live LLM provider is called in this milestone.
2. Builds an AutoGen `AssistantAgent` named after the specialist with
   `output_content_type=SpecialistResponse`. AutoGen therefore requests
   structured output from the model client and parses the response itself.
3. Builds a `RoundRobinGroupChat` with one participant. `max_turns` is passed
   directly to the team as the hard turn cap. `SourceMatchTermination` stops
   early once the specialist has answered.
4. Sends a `TextMessage` containing only the user question and the projected
   specialist context. Conversation history is never sent.
5. Runs the team with a `CancellationToken` and a watchdog that cancels the
   token after the execution deadline.
6. Extracts the specialist's `StructuredMessage[SpecialistResponse]` (or text
   message) and re-validates it with `validate_result`.
7. Returns a validated `SpecialistResponse` or a controlled failure response.

`StructuredMessage[SpecialistResponse]` is registered as a custom team message
type so the group chat can serialize the structured output.

## 3. Specialist-specific minimized contexts

Each specialist has a separate Pydantic context model. Context projection reads
only the persisted proposal and the minimum trip fields needed for that role.

### Destination research

`DestinationResearchContext`:

- `trip_id`
- `destination`
- `interests`
- `attractions` (`place_id`, name, category, coordinates, opening-hours
  status, discovery `source`/provenance)

It deliberately excludes origin, trip dates, budget, travellers, approval
state, workflow state, conversation history, tokens and personal data.

### Itinerary analysis

`ItineraryAnalysisContext`:

- `trip_id`
- `stops` (place ID, name, coordinates, day/date, arrival/departure,
  visit minutes, opening-hours status)
- `routes` (origin/destination coordinates, distance, duration, status,
  travel mode, source), filtered to endpoints that are actual stops or the
  hotel origin
- `day_windows` (date, start/end minute)
- `max_daily_travel_minutes`
- `default_visit_minutes`

It excludes approval state, workflow status, conversation history, budget
breakdown, access tokens, database sessions and unrelated trip metadata.

### Budget analysis

`BudgetAnalysisContext`:

- `trip_id`
- `travellers` (group size)
- `budget` (group budget)
- `currency`
- `budget_fit`
- `estimated_total` (when available)
- `costs` (known cost components with category, amount in paise and provenance)

It excludes approval state, workflow status, conversation history, route
geometry, attraction descriptions and personal data.

`SpecialistRequest` validates that the context type matches the requested role
and that `request.trip_id == context.trip_id`. `SpecialistResponse` carries the
`task_id`; `validate_result` rejects a response whose task ID does not match the
request.

## 4. Runtime limits and controlled cancellation

- **Turn cap:** `max_turns` is validated as a strict integer in `[1, 4]` and is
  passed directly to `RoundRobinGroupChat(max_turns=...)`. The AgentChat group
  chat manager stops the team after that many completed agent turns. Tests
  disable early termination and prove that the model client is called exactly
  `max_turns` times.
- **Duration limit:** `timeout_seconds` is validated in `(0, 30]` and is also
  capped by `settings.autogen_timeout_seconds`. A watchdog task calls
  `CancellationToken.cancel()` at the deadline. The token is passed through
  AutoGen into `ChatCompletionClient.create`.
- **Cooperative cancellation limitation:** Python coroutine cancellation cannot
  guarantee termination of arbitrary non-cooperative native or blocking code.
  A client that ignores the token may continue running after the deadline. If a
  genuine hard wall-clock execution deadline is required, the specialist task
  must run in an isolated process that can be terminated; this milestone does
  not add process isolation.
- **Failure containment:** timeout, execution errors and validation errors are
  converted into a controlled `SpecialistResponse` with `error` set and
  `confidence="insufficient"`. The conversation graph never treats a response
  with `error` set as a successful assistant answer.

## 5. Validation boundaries

`SpecialistResponse` is a Pydantic model with `extra="forbid"` and strict
string fields:

- `task_id: UUID`
- `specialist` (one of the three roles)
- `findings: StrictStr` (non-empty)
- `evidence: list[StrictStr]`
- `unknowns: list[StrictStr]`
- `confidence: "verified" | "partial" | "insufficient"`
- `error: StrictStr | None`

`validate_result(request, raw)`:

- Accepts JSON text, a mapping, a Pydantic model or a `SpecialistResponse`.
- Re-validates even an already-constructed response, so
  `model_copy(update={"findings": 12345})` cannot bypass validation.
- Rejects malformed JSON, non-object payloads, missing required fields, wrong
  types (for example `findings=12345`), extra fields, blank findings,
  specialist identity mismatches and task-ID mismatches.
- Raises `ValueError`/`TypeError` at the boundary; the caller converts that to
  a controlled failure or grounded fallback.

AutoGen also validates the structured output before emitting
`StructuredMessage[SpecialistResponse]`. The application re-validates at the
boundary so a malformed model response can never be persisted as a successful
assistant answer.

## 6. Conversation failure handling

`backend/app/workflows/conversation_graph.py` wraps the entire specialist path
in a `try/except`. If context projection, AutoGen execution or strict
re-validation fails, the graph uses the deterministic grounded reply generator
for the classified intent. The assistant message persisted by
`run_conversation_turn` is therefore always either:

- the validated specialist findings (with an optional unknowns note), or
- a grounded fallback reply.

A malformed specialist object such as `findings=12345` is rejected and the
fallback is used. If the graph itself raises, the conversation service marks the
user message failed and does not persist an assistant answer.

## 7. OR-Tools ownership and modification flow

All itinerary modifications that change selected stops or ordering flow through
`backend/app/services/itinerary.py::modify_proposal`:

1. Parse the reviewer-supplied place IDs and reject unknown or duplicate IDs.
2. Load the current immutable `ItineraryProposal`.
3. Rebuild the authoritative `OptimizationRequest` from the original request,
   attractions and persisted routes.
4. Apply the requested selection and ordering with
   `preserve_selection_order=True` and `allow_exclusions=False`.
5. Call the existing `optimize_itinerary` CP-SAT pipeline exactly once.
6. Reject `incomplete`/`infeasible` results with the solver status, warnings and
   alternatives, plus actionable guidance when no detail is available.
7. Return a new proposal at `itinerary_version + 1`.

The original proposal is never mutated. `record_decision` stores the new
version with a new content hash and preserves the previous `ItineraryVersion`
row. HITL decisions are keyed by `(workflow_id, itinerary_version)` and must
match both the exact current version and content hash. Approval sets the final
itinerary but does not book anything.

## 8. Known limitations

- The default specialist model is a deterministic replay client. Production
  provider adapters (Gemini, Groq, Ollama or OpenAI) are deferred to Milestone
  5.4. The AutoGen execution path is real; the model is mocked.
- Timeout cancellation is cooperative. Non-cooperative native/blocking code
  requires process isolation for a hard deadline.
- The specialist team has one participant. `max_turns > 1` is a hard safety cap
  for tests and future multi-agent specialists; the normal structured-output
  path terminates after the first specialist response.
- Specialist output is advisory conversation content. It never mutates
  itinerary state, approval state or booking state.
