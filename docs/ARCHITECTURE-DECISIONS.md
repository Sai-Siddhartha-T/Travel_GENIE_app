# Travel-Genie — Architecture Decision Records

**Version:** 1.0 (proposal)
**Status:** Draft decision records — pending approval
**Format:** Lightweight ADR (context / decision / consequences / alternatives)

## ADR-0001 — Production orchestration framework: Microsoft AutoGen AgentChat

- **Status:** Superseded for production orchestration by **ADR-0011** (combined LangGraph + AutoGen architecture). Retained as the historical decision that led to the AutoGen-based POCs.
- **Date:** 2026-12-04

### Context

Three frameworks were evaluated against an identical deterministic POC workflow
(requirement extraction → attraction discovery → proposal → HITL → approval/reject/modify →
resumption → persistence):

| Framework | Result | Notes |
|---|---|---|
| Microsoft Agent Framework | 6 passed, 1 experimental warning | Functional workflow, `request_info` interruption, file checkpoints |
| CrewAI | 9 passed, 39 deprecation warnings | Two Flows, app-managed review boundary |
| AutoGen AgentChat | 10 passed, 0 warnings | Selector team, stop-and-resume, native snapshots, McpWorkbench |

Provider-level live evaluation has not been executed (see `REAL-LLM-EVALUATION.md`).

### Decision

Use **Microsoft AutoGen AgentChat** as the primary production orchestration framework.

- AutoGen AgentChat for agent orchestration.
- AutoGen Core where required.
- AutoGen Extensions with MCP integration via **McpWorkbench**.
- Gemini, Groq and Ollama through the existing provider configuration (OpenAI-compatible
  endpoints, capability flags, fallbacks, retry policy).

CrewAI and Microsoft Agent Framework are **not** introduced into the production architecture.
Their POCs are preserved for reference only.

### Consequences

- Production orchestration must absorb the POC-proven AutoGen durability pattern (native team
  snapshot/state + application-owned durable storage) without regressing HITL semantics.
- Microsoft has placed AutoGen in maintenance and directs new development toward Microsoft
  Agent Framework; this is an accepted, documented risk.

### Alternatives considered

- **Microsoft Agent Framework** — rejected for production by the final framework decision;
  kept as POC reference.
- **CrewAI** — rejected for production by the final framework decision; kept as POC reference.
- **LangGraph / LangChain / PydanticAI** — rejected during framework evaluation; not re-litigated
  here.

## ADR-0002 — Orchestration separated from business logic

- **Status:** Accepted
- **Date:** 2026-12-04

### Decision

Agent orchestration (AutoGen) is isolated behind an orchestration adapter. Trip lifecycle
services (requirements, validation, persistence, optimization, budget, comparison) are
framework-agnostic application services.

### Consequences

- Replacing AutoGen later does not require rewriting travel services.
- Application services own workflow state transitions and deterministic validation.

## ADR-0003 — Backend framework: FastAPI

- **Status:** Accepted
- **Date:** 2026-12-04

### Decision

FastAPI for the production backend API layer.

### Consequences

- Django not used; avoided dual backend stack. Django Admin deferred to separate admin service
  if ever required.

## ADR-0004 — Persistence: PostgreSQL with PostGIS (+ pgvector later)

- **Status:** Accepted
- **Date:** 2026-12-04

### Decision

PostgreSQL as system of record, with PostGIS geospatial extension for production spatial
queries; pgvector for future RAG/document retrieval.

### Consequences

- POC SQLite stores (`.travel-genie/**/review.db`) are evaluation artifacts; production uses
  PostgreSQL with typed schema and JSONB for flexible structured payloads.

## ADR-0005 — Deterministic constraint solving for itinerary optimization

- **Status:** Accepted (directional)
- **Date:** 2026-12-04

### Decision

Itinerary optimization and feasibility (schedule, opening hours, durations, travel time,
distance, cost) implemented as deterministic services; LLM agents propose, deterministic
services validate/optimize; hard constraints are never traded away by scoring.

OR-Tools is the preferred production solver where appropriate; a deterministic in-house solver
may ship first.

## ADR-0006 — MCP tool server decomposition

- **Status:** Accepted
- **Date:** 2026-12-04

### Decision

Independent MCP tool servers:

- `travel-data` — read-only travel data.
- `travel-action` — execution actions (future), approval-gated.

Integration via AutoGen Extensions/McpWorkbench; stdio in development, streamable HTTP in
production.

## ADR-0007 — HITL approval contract

- **Status:** Accepted
- **Date:** 2026-12-04

### Decision

Approvals bind to `workflow_id`, `itinerary_version` and content hash
(`sha256` over canonical proposal JSON).

- Decisions: `approve`, `reject`, `modify`.
- `modify` requires structured revision + feedback and creates version+1.
- Stale/duplicate/tampered decisions rejected.
- Recovery tested at committed review boundary.

## ADR-0008 — Model provider strategy

- **Status:** Accepted
- **Date:** 2026-12-04

### Decision

Groq (`openai/gpt-oss-120b` → `openai/gpt-oss-20b`), Gemini (`gemini-3.8-flash` → fallbacks),
Ollama (`llama3:latest`) via OpenAI-compatible endpoints; free-tier-only cloud policy; capability
flags `function_calling` + `structured_output`; bounded retries; 429 stop-on-rate-limit semantics.

## ADR-0009 — Frontend stack

- **Status:** Accepted (design-phase)
- **Date:** 2026-12-04

### Decision

React + TypeScript + Tailwind CSS; animation (Framer Motion/GSAP) and 3D (Three.js/R3F) later.

## ADR-0011 — Combined LangGraph + AutoGen production orchestration

- **Status:** Accepted (revised architecture, pending approval)
- **Date:** 2026-12-04

### Context

Following the final framework decision (AutoGen AgentChat primary), the production architecture was
revised to a combined model: LangGraph owns the authoritative trip lifecycle workflow and approval
lifecycle, while AutoGen AgentChat serves as a specialized multi-agent subsystem invoked as a
bounded LangGraph workflow node.

### Decision

- LangGraph: primary workflow orchestrator — owns complete trip lifecycle, workflow state,
  requirement/research/itinerary/optimization coordination, HITL pause/resume, retry/failure
  routing, checkpointing/recovery, final approval.
- AutoGen: specialized bounded agents (Destination Research, Attraction Research, Travel Planning,
  Recommendation Analyst); invoked by LangGraph as bounded nodes; returns structured validated
  results; never owns lifecycle or approval.

### Consequences

- LangGraph must remain authoritative for state and approvals; AutoGen state is execution-scoped.
- Cross-framework orchestration boundary adds integration complexity.
- LangChain used selectively; LangSmith optional.

### Alternatives considered

- AutoGen-only (superseded by ADR-0011).
- LangGraph-only (rejected: bounded collaborative agent tasks retained AutoGen capability).
- CrewAI / Microsoft Agent Framework (rejected per final framework decision).

## ADR-0010 — Controlled booking execution (future)

- **Status:** Accepted (deferred scope)
- **Date:** 2026-12-04

### Decision

Future booking execution behind an approval-gated gateway with idempotency keys and booking
status verification. No booking/payment implementation in current phase.

## Decision status summary

| ADR-0001 | AutoGen AgentChat primary orchestration | Superseded by ADR-0011 (combined architecture) |
| ADR-0002 | Orchestration / business logic separation | Accepted |
| ADR-0003 | FastAPI backend | Accepted |
| ADR-0004 | PostgreSQL + PostGIS (+ pgvector) | Accepted |
| ADR-0005 | Deterministic optimization | Accepted |
| ADR-0006 | MCP tool servers | Accepted |
| ADR-0007 | HITL versioned approval | Accepted |
| ADR-0008 | Provider strategy | Accepted |
| ADR-0009 | Frontend stack | Accepted (design phase) |
| ADR-0010 | Booking execution gateway (deferred) | Accepted (deferred) |
| ADR-0011 | Combined LangGraph + AutoGen production orchestration | Accepted (revised) |

---

*Companion documents: `PRODUCTION-ARCHITECTURE.md`, `DATABASE-DESIGN.md`, `API-DESIGN.md`,
`IMPLEMENTATION-ROADMAP.md`.*
