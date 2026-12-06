# Travel-Genie — Milestone 7.1 Full Backend Integration Audit

## 1. Classification Legend
- **A**: Implemented and integrated into the actual workflow.
- **B**: Implemented and accessible through an API or MCP tool, but not workflow-integrated.
- **C**: Implemented only as a provider, service, or isolated component.
- **D**: Mock-backed or deterministic placeholder.
- **E**: Not implemented.

## 2. Complete Feature Integration Matrix

| Capability | Class | Evidence & Source Files | Gap / Notes |
| :--- | :--- | :--- | :--- |
| **Trip Creation & LangGraph Orchestrator** | **A** | `POST /api/trips` (`routes.py`), `WorkflowRuntime` (`runtime.py`), `build_graph` (`graph.py`) | Authoritative PostgreSQL + LangGraph checkpoints. |
| **Attraction Discovery (Google Places / SerpApi / Mock)** | **A / D** | `attraction_server.py`, `nodes.py` (`research_attractions`) | Defaults to `MockProvider` (`D`) in tests; live-capable via `serpapi` or `google`. |
| **Route Matrix (ORS / Google / Mock)** | **A / D** | `attraction_server.py`, `nodes.py` (`retrieve_routes`) | ORS is default in dev; `conftest.py` sets `ROUTES_PROVIDER=mock`. |
| **OR-Tools CP-SAT Optimization & Opening Hours** | **A** | `optimization.py`, `opening_windows.py`, `nodes.py` (`plan_itinerary_node`) | Evaluates India-local `Asia/Kolkata` windows, hotel origin/return, travel caps. |
| **Itinerary Versioning & HITL Approve/Reject** | **A** | `POST /api/trips/{id}/decision`, `version_store.py`, `decisions.py` | Bound to `itinerary_version` + `content_hash`. |
| **Conversation Persistence & LangGraph Turn** | **A / D** | `GET/POST /api/trips/{id}/conversation`, `conversation_graph.py` | Uses `DeterministicIntentClassifier` (`D`); no live LLM wired yet. |
| **AutoGen 0.7.5 Specialists** | **A / D** | `specialists.py` (`ConversationSpecialist`, `RoundRobinGroupChat`) | Uses `ReplayChatCompletionClient` / deterministic payload (`D`). |
| **Unified LLM Registry + Gemini & Groq Adapters** | **C** | `backend/app/llm/{contracts,registry,gemini,groq}.py` | Implemented & tested with mocks; **not wired** into `conversation_graph.py` or `specialists.py`. |
| **Ollama Adapter** | **E** | `config.py` has `llm_provider="ollama"` literal only | No `OllamaLLMProvider` class exists yet. |
| **Google Geocoding (`GoogleGeocodingProvider`)** | **B** | `google_geocoding.py`, MCP `geocode_address` in `attraction_server.py` | Not called by `validate_requirements` or `HotelOrigin`. |
| **SerpApi Hotels (`search_hotels`) & Restaurants (`nearby`)** | **B / C** | `serpapi_places.py`, MCP `search_hotels` in `attraction_server.py` | Not wired into LangGraph workflow or REST APIs. |
| **ORS Directions Polyline Geometry** | **C** | `Route.geometry` in `schemas/route.py` | `OpenRouteService.route()` does not decode/populate polyline yet; `retrieve_routes` uses `matrix()`. |
| **Budget Intelligence** | **A / C** | `budget.py`, `BudgetPanel.tsx` | Supports 5 categories & confidence; live attraction/hotel/flight prices remain `unknown` until providers supply them. |
| **Booking Execution State Machine (Flights/Hotels/Rides/Payments)** | **E** | `ApprovalsPage.tsx` (explicit Booking Execution Gate notice) | No Amadeus, Booking.com, Uber/Ola, IRCTC, or Razorpay integration. |
| **Frontend OS Surfaces (`/`, `/plan`, `/trips/:id`, `/trips/:id/approvals`)** | **A** | `LandingPage.tsx`, `PlanTripPage.tsx`, `CommandCentrePage.tsx`, `ApprovalsPage.tsx` | Connected to all existing REST endpoints; 20 cities use `photographic_parallax_fallback`. |

## 3. Critical Check Findings
1. **LLM & AutoGen:** `LLM_PROVIDER=ollama` has no adapter yet; `GeminiLLMProvider` and `GroqLLMProvider` exist in `app/llm/` (`C`), while `conversation_graph.py` and `specialists.py` still run deterministic/replay logic (`D`).
2. **Itinerary Modifications:** `ApprovalsPage.tsx` intentionally disables `modify` because `decisions.py` does not re-run OR-Tools CP-SAT on user-supplied stop-order edits.
3. **Synchronous Conversation Execution:** `POST /api/trips/{id}/conversation/messages` runs `run_conversation_turn` synchronously in the request transaction; before live LLMs are wired, this should move to `BackgroundTasks` / async polling.
4. **Security:** `GOOGLE_MAPS_API_KEY`, `ORS_API_KEY`, `SERPAPI_API_KEY`, `GEMINI_API_KEY`, and `GROQ_API_KEY` are all `SecretStr` in `.env` (`.gitignore`d). Guest `access_token` is hashed (`SHA-256`) in PostgreSQL and stored per-trip in `sessionStorage`.

## 4. Prioritized Implementation Backlog
1. **Milestone 7.2:** Implement `OllamaLLMProvider` and wire `default_registry.resolve(settings.llm_provider)` into `conversation_graph.py` / `specialists.py` with async `BackgroundTasks` execution.
2. **Milestone 7.3:** Wire `GoogleGeocodingProvider` + `SerpApiPlacesProvider.search_hotels` / `nearby` into LangGraph & REST endpoints for Command Centre `DecisionIntelligencePanel`.
3. **Milestone 7.4:** Fix `decisions.py` `modify` path to re-run `optimize_itinerary` and re-enable `Modify` in `ApprovalsPage.tsx`.
4. **Milestone 8.0:** Booking Execution State Machine & Partner Integrations (Amadeus, Hotel inventory, Razorpay, Uber/Ola deep links).

## 5. Proposed End-to-End Pune → Hyderabad Test Scenario
1. User selects `Pune → Hyderabad` on `/`, launches `/plan` (4 travellers, 6 days, ₹30,000 INR, `DRIVE`, optional hotel coordinates).
2. `POST /api/trips` returns `202` + `access_token`; `WorkflowProgress` polls `GET /api/trips/{id}/workflow` until `awaiting_review`.
3. `CommandCentrePage` renders `ItineraryMap`, `DailyItineraryPanel`, `BudgetPanel`, and `WorkflowStepper`.
4. User asks `"What is my budget?"` in `AssistantPanel` -> `POST /api/trips/{id}/conversation/messages` runs LangGraph + AutoGen `budget_analysis` -> persisted reply appears.
5. User opens `/trips/{id}/approvals`, reviews `itinerary_version` + `content_hash`, and submits `approve` -> `POST /api/trips/{id}/decision` -> `workflow_status = "completed"`.
