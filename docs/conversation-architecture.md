# Travel-Genie Conversation Architecture (Milestone 5.1)

## 1. Purpose & Scope
Milestone 5.1 establishes persistent conversation state and authenticated REST endpoints bound to existing `trips` records in PostgreSQL. **LLM conversational processing and LangGraph conversational nodes are intentionally deferred to Milestone 5.2.**

## 2. Data Model
- **`conversations`** (one primary conversation per trip via `UNIQUE (trip_id)`):
  - `id` (`UUID`, PK)
  - `trip_id` (`UUID`, FK -> `trips.id` `ON DELETE CASCADE`, `UNIQUE`)
  - `status` (`active` | `archived`)
  - `created_at`, `updated_at`, `last_message_at` (`TIMESTAMPTZ`)
- **`conversation_messages`**:
  - `id` (`UUID`, PK)
  - `conversation_id` (`UUID`, FK -> `conversations.id` `ON DELETE CASCADE`)
  - `role` (`user` | `assistant`)
  - `content` (`TEXT`, non-empty, max 4000 chars)
  - `message_type` (`text` | `clarification` | `action_suggestion`)
  - `status` (`accepted` | `processing` | `completed` | `failed`)
  - `idempotency_key` (`VARCHAR(128)`, nullable, `UNIQUE (conversation_id, idempotency_key)`)
  - `metadata_json` (`JSONB`, default `{}`)
  - `sequence_number` (`INTEGER`, `UNIQUE (conversation_id, sequence_number)`)
  - `created_at` (`TIMESTAMPTZ`)

## 3. Concurrency, Idempotency & Security
- **Access Control:** Reuses `_require_trip_access(request, trip)` (`X-Trip-Access-Token` / `Authorization: Bearer`) on all conversation endpoints.
- **Race-Safe Creation & Ordering:** Uses `INSERT ... ON CONFLICT (trip_id) DO NOTHING` followed by `SELECT ... FOR UPDATE` on `conversations` so concurrent first-message submissions never race on conversation creation and `sequence_number` (`MAX(sequence_number) + 1`) is strictly monotonic.
- **Idempotency:** Duplicate `POST` requests with the same `(conversation_id, idempotency_key)` return the existing message without creating a duplicate.
- **Privacy:** Message content and access tokens are never logged.

## 4. Future Milestone 5.2 & Frontend Integration
- Milestone 5.2 will load `trip` + `conversation_messages`, run bounded LangGraph/AutoGen/MCP reasoning, and persist `role="assistant"` replies without creating a competing workflow state authority.
- The frontend `AssistantPanel` will consume `GET /api/trips/{trip_id}/conversation` and `POST /api/trips/{trip_id}/conversation/messages`.
