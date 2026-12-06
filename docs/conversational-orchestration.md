# Travel-Genie Conversational Orchestration (Milestone 5.2)

## 1. Architecture
- **Dedicated Conversation Graph:** `build_conversation_graph()` in `backend/app/workflows/conversation_graph.py` orchestrates conversational turns without owning or mutating `Trip` / `WorkflowRun` / `ItineraryVersion` state.
- **Thread ID Strategy:** `conv:{conversation_id}` isolates conversational checkpoints from trip lifecycle checkpoints (`{workflow_id}`).
- **Concurrency & Idempotency:** User messages are persisted first under `SELECT ... FOR UPDATE` on `conversations`. Duplicate `idempotency_key` requests return the existing message without re-running the graph.

## 2. Graph Nodes & Message Lifecycle
1. `load_context`: Loads `Trip`, `WorkflowRun`, latest `ItineraryVersion`, and recent `ConversationMessage`s.
2. `classify_intent`: Produces a validated `IntentClassification` across 10 categories via a pluggable `IntentClassifier` interface (deterministic structured classifier by default; LLM adapters deferred to Milestone 5.4).
3. `respond`: Generates a grounded read-only answer from persisted trip/itinerary/budget/warning data, or validates an `ActionRequest` and requests clarification without executing unsupported mutations.
4. `persist_response`: Persists `role="assistant"` `ConversationMessage` and updates the user message `status` to `"completed"` (or `"failed"` on error).
