# Travel Genie 2.0 — Product & Architecture Gap Analysis (`reports/TRAVEL-GENIE-2.0-GAP-ANALYSIS.md`)

**Principle:** Reuse working Travel-Genie subsystems. Do **not** add Kafka, Neo4j, or large agent swarms without demonstrated need.

## 1. Seven Flagship Capabilities Assessment

| Flagship | Already Exists? | What to Reuse | What Is Missing / Weak | Complexity | Architectural Change? |
| :--- | :---: | :--- | :--- | :---: | :---: |
| **1. Personal Travel Intelligence** | **PARTIAL** | `chitragupt_memory.py` (`ChitraguptUserMemory`, `ChitraguptBehaviorEvent`, `owner_profile_id`) | **Weak:** `compute_semantic_embedding()` is a **24-dim SHA-256 token-hash**, NOT semantic embeddings; no explicit-vs-inferred confidence separation, decay, or explanation UI | Medium | Extend existing PG tables (`preference_origin`, `confidence`, `evidence_event_ids`); real embeddings + `pgvector` once installed |
| **2. Autonomous Trip Director** | **PARTIAL** | `trip_replanning.py`, `itinerary_versions`, `activity_progress` (`visit_id`), `409` stale guard, `202` preview gate | Proactive external disruption detection & scheduled monitoring loop; one-click diff explanation UX | Medium | Add background situation-check worker reusing `preview_trip_replan()` |
| **3. Predictive Disruption Intelligence** | **NO** | `trip_events.py` (in-memory SSE), `openrouteservice.py`, `opening_windows.py` | Weather, live traffic, transport delay & closure ingestion; deterministic calibrated risk scoring (never LLM-invented scores!) | High | New `situation_signals` table + deterministic risk rules engine |
| **4. Travel Digital Twin** | **PARTIAL** | `optimization.py` (CP-SAT spatial/time/cost/opening-window model) | No sandboxed multi-scenario clone/comparison runner; same-day trips rejected; no meal-break nodes; `"fastest"` is no-op | Medium | Wrap `optimize_itinerary()` in stateless `ScenarioSimulator` cloning trip state without mutating DB |
| **5. Natural Language Travel Control Plane** | **PARTIAL** | `chitragupt_tools.py` (`61` tools), `chitragupt_screen_tools.py` (`7` tools), `thinking_level_selector.py` | No formal versioned `TravelCommand` Pydantic IR separating LLM interpretation from deterministic validation/undo | Low–Medium | Introduce typed `TravelCommand` schema mapping onto existing `TOOL_REGISTRY` |
| **6. Travel What-If Laboratory** | **NO** | `optimize_itinerary()`, `calculate_budget_breakdown()` | No 3-profile generator (`budget`, `comfort`, `experience`) or side-by-side Pareto trade-off UI | Medium | Stateless 3× CP-SAT solver pass + comparison API + diff cards |
| **7. Visual Travel Understanding** | **NO** | `GeminiLLMProvider` (multimodal capable API) | No image upload pipeline, entity extraction, place resolution, geospatial check, or uncertain-recognition confirmation UI | High | New vision extraction endpoint feeding existing `resolve_destination()` + `optimize_itinerary()` |

## 2. Five Architectural Upgrades Assessment

| Upgrade | Verdict | Rationale grounded in repo |
| :--- | :---: | :--- |
| **A. Event-Driven Trip Runtime** | **ADOPT (PostgreSQL-first)** | Extend `WorkflowRegistry` + add append-only `trip_domain_events` table + PG `LISTEN/NOTIFY` (replace in-memory `trip_events.py`). **Skip Kafka.** |
| **B. Agent Execution Sandbox** | **ADOPT (Generalize existing)** | `booking_outbox.py` **already implements** the exact 2-TX claim/lease (`FOR UPDATE SKIP LOCKED`), idempotency & `uncertain_timeout` pattern! Generalize `ToolSpec` with declarative `category`, `risk_tier`, `idempotent`, and `requires_confirmation`. |
| **C. Traveller Knowledge Graph** | **DEFER Neo4j (Use PG)** | Relational PG tables (`trips`, `trip_destinations`, `activity_progress`, `chitragupt_user_memories`) handle current traversals easily; revisit graph DB only after multi-hop query bottlenecks are proven. |
| **D. Model Routing & Intelligence Gateway** | **ADOPT (Extend existing)** | Already have `ThinkingLevelSelector` + `LLMProviderRegistry` (now fixed in `edaa387d`). Add per-task routing, cost ledger, token budgets, circuit breakers, and Gemini pricing config. |
| **E. Agent Observability & Evaluation** | **ADOPT (Extend existing)** | Already have JSON structured logs + `ChitraguptToolAuditLog` + `SecretRedactionFilter`. Add OpenTelemetry spans + multi-turn tool-calling eval track + `N >= 3` repeats. |

## 3. Experimental Capabilities Triage (Do NOT Build First)
| Capability | Existing | Feasibility | Value | Priority |
| :--- | :---: | :---: | :---: | :---: |
| Travel Financial Intelligence (budget tracking/FX) | Partial (`budget.py`) | High | High | **Phase 2–3** |
| Multi-Traveller Consensus Engine | None | Medium | Medium | **Phase 4** |
| Living Travel Journal | None | High | Medium | **Phase 4** |
| Destination Discovery by Mood | Partial (category tags) | High | Medium | **Phase 3** |
| Proactive Travel Concierge | Partial (Chitragupt) | Medium | High | **Phase 3** |
| Travel AR Companion | None | Low (mobile AR hardware) | Niche | **Defer / Phase 5+** |
