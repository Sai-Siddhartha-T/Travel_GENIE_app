# Travel-Genie — Implementation Roadmap

**Version:** 1.1 (revised — combined LangGraph + AutoGen architecture)
**Status:** Design deliverable — pending approval
**Companion documents:** `PRODUCTION-ARCHITECTURE.md`, `DATABASE-DESIGN.md`, `API-DESIGN.md`, `ARCHITECTURE-DECISIONS.md`, `ORCHESTRATION-DECISION.md`, `UI-UX-DIRECTION.md`

## 1. Purpose

Sequence implementation of the combined LangGraph + AutoGen production architecture after the
framework POCs and provider evaluation, without rewriting completed POCs and without starting new
framework comparisons.

## 2. Milestone sequence

### Milestone 0 — Engineering foundation

**Goal:** FastAPI backend skeleton, configuration, local persistence, shared schema reuse.

**Deliverables:**
- FastAPI app skeleton with routers, health endpoint, structured error handling.
- Local PostgreSQL (+ PostGIS) provisioning (dev).
- Reuse existing Pydantic schemas (`app.schemas.travel`, `app.schemas.attraction`).

### Milestone 1 — Combined orchestration spine (recommended first implementation milestone)

**Goal:** End-to-end trip planning workflow with **LangGraph as primary orchestrator** and **AutoGen
as bounded multi-agent subsystem**, on production persistence, with HITL.

**Deliverables:**
- LangGraph workflow (state, nodes, checkpointing, interrupt/resume, retry/failure routing).
- LangGraph invokes AutoGen bounded nodes (research, planning, recommendation) returning
  structured validated results.
- HITL decision API + versioned content-hash ledger (PostgreSQL).
- Deterministic proposal validation and planning reuse.

**Exit criteria:** Restart/revision/approval behavior parity with POC semantics via new store; tests
green; AutoGen never owns lifecycle or approval.

### Milestone 2 — Real attraction data and proposal validation

**Status:** Completed (Google Places API (New), OpenRouteService & Google Routes MCP tools, provenance enforcement).

### Milestone 3 — Optimization, scheduling and budget intelligence

**Status:** Implemented (backend, tests, documentation; offline PostgreSQL-verified).

**Deliverables:**
- Field-level attraction provenance (`FieldProvenance`) with overwrite protection (`merge_attraction_record`), 8 canonical attraction categories, cache TTL metadata, and per-ID `provider_errors`.
- IST opening-hours intelligence (`opening_windows.py`) supporting multiple daily periods, after-midnight closures, weekday closures, `specialDays`, `truncated` periods, and `business_status` checks.
- Structured optional `HotelOrigin` (coordinates, check-in/out window, non-invented missing coordinates, nightly cost estimate).
- Audited OR-Tools CP-SAT optimizer (`optimization.py`) fixing missing-route `incomplete` handling, `MockRoutes` `"DRIVE"` fixtures, `mandated_place_ids`, `transition_buffer_minutes`, and `FEASIBLE` vs `OPTIMAL` solver honesty.
- Category-aware INR `BudgetBreakdown` (`budget.py`) distinguishing `confirmed`, `quoted`, `estimated`, and `unknown` costs across `admission`, `transport`, `hotel`, `meals`, and `other`.
- Full LangGraph + AutoGen/MCP + PostgreSQL integration (`nodes.py`, `discovery.py`, `attraction_research.py`, `itinerary.py`, `decisions.py`, `version_store.py`), persisting `PlannedVisit.start_time` and `duration_minutes`.

### Milestone 4 — Comparisons and decision support

### Milestone 5 — Controlled booking execution gateway (future)

### Milestone 6 — Memory, multilingual, operations hardening

## 3. First implementation milestone recommendation

**Recommendation: Milestone 1 — the combined orchestration spine.**

Rationale:

1. It builds on the proven POC semantics (AutoGen stop-and-resume, HITL ledger, content hash) but
   places LangGraph as the authoritative orchestrator.
2. It delivers the critical architectural risk early: LangGraph-authoritative state with bounded
   AutoGen delegation and durable checkpoints.
3. It requires no live model credentials or external APIs, keeping scope controlled.

**Suggested scope for the first milestone:**

- LangGraph orchestration runtime (state + nodes + checkpointing + HITL).
- LangGraph → AutoGen bounded node integration with structured validation.
- HITL REST decision endpoint per API design.
- Deterministic proposal validation/planning reuse.

**Explicitly deferred to later milestones:** live LLM usage, real travel data, optimization solver
adoption, comparisons, booking execution, frontend, deployment.

## 4. Implementation dependencies

| Area | Dependency |
|---|---|
| Backend runtime | Python 3.12, FastAPI, Uvicorn, Pydantic v2, async driver |
| Orchestration | **LangGraph** (primary) + **AutoGen AgentChat** (`0.7.5`) bounded nodes |
| LLM plumbing | **Selective LangChain** (OpenAI-compatible models for Groq/Gemini/Ollama, structured outputs) |
| Observability | **Optional LangSmith** |
| DB | PostgreSQL 16 + PostGIS |
| Optimization | OR-Tools (candidate) or deterministic solver |
| Testing | pytest, existing harness patterns |

## 5. Risks and mitigations mapped to roadmap

| Risk | Mitigation |
|---|---|
| Cross-framework state boundary (LangGraph ↔ AutoGen) | Bounded node contract, structured validation, LangGraph authority |
| AutoGen maintenance-mode direction | Subsystem boundary, not primary orchestrator |
| Live model capability gaps | Preflight, fallbacks, free-tier gating |
| Optimization correctness | Deterministic hard constraints |
| HITL integrity | Version + hash binding, transactional ledger |

## 6. Approval gate

Full implementation should begin only after architecture approval. The recommended immediate next
step is **Milestone 1** scoped as the combined orchestration spine described above.

---

*Companion documents: `PRODUCTION-ARCHITECTURE.md`, `DATABASE-DESIGN.md`, `API-DESIGN.md`, `ARCHITECTURE-DECISIONS.md`, `ORCHESTRATION-DECISION.md`, `UI-UX-DIRECTION.md`.*
