# Travel-Genie — Production Architecture

**Version:** 1.1 (revised — combined LangGraph + AutoGen architecture)
**Status:** Revised architecture design — pending approval
**Part of:** Travel-Genie architecture documentation set
**Related documents:** `PRD.md`, `POC-SPEC.md`, `FRAMEWORK-EVALUATION.md`, `AUTOGEN-EVALUATION.md`, `CREWAI-EVALUATION.md`, `REAL-LLM-EVALUATION.md`, `ARCHITECTURE-DECISIONS.md`, `DATABASE-DESIGN.md`, `API-DESIGN.md`, `IMPLEMENTATION-ROADMAP.md`, `ORCHESTRATION-DECISION.md`, `UI-UX-DIRECTION.md`

## 1. Purpose and scope

This document designs the production architecture for Travel-Genie under the **combined
LangGraph + AutoGen** architecture.

- **LangGraph** is the primary workflow orchestrator and owns the authoritative trip lifecycle,
  workflow state, deterministic coordination, HITL approval lifecycle and final approval.
- **AutoGen AgentChat** is a specialized multi-agent subsystem, invoked by LangGraph as a
  bounded workflow node, which returns structured validated results.

The design responds to the completed framework POCs and provider evaluation while respecting the
final framework decision direction (AutoGen AgentChat) and this revision (LangGraph primary).

## 2. Architectural principles

1. **LangGraph owns the authoritative workflow state and approval lifecycle.**
2. **AutoGen owns only bounded, internal team execution state** and never owns the overall trip
   lifecycle or final approval.
3. **Orchestration is separated from business logic** — LangGraph orchestrates; deterministic
   services validate and optimize.
4. **Deterministic systems own hard constraints** — agents propose, services validate.
5. **Explicit authorization for consequential actions.**
6. **Structured, validated agent outputs flow into authoritative state.**

## 3. System context

```mermaid
flowchart TB
    FE["React + TypeScript + Tailwind CSS"]
    API["FastAPI API layer"]
    LG["LangGraph Orchestrator<br/>(primary workflow authority)"]
    DET["Deterministic services<br/>scheduling, optimization, budget, comparison"]
    AUTO["AutoGen AgentChat<br/>(bounded multi-agent subsystem)"]
    MCPD["MCP tool server: travel-data"]
    MPOC["MCP tool server: travel-action<br/>(future, approval-gated)"]
    LP["LangChain<br/>(selective: models, structured outputs, prompts, tools)"]
    LS["LangSmith<br/>(optional tracing/observability)"]
    PR["Model providers<br/>Groq / Gemini / Ollama"]
    PG[("PostgreSQL + PostGIS")]

    FE -->|REST JSON| API
    API --> LG
    LG --> DET
    LG -->|bounded agent node| AUTO
    AUTO -->|tool calls| MCPD
    AUTO -->|approved action calls| MPOC
    LG -->|direct tool calls where justified| MCPD
    LG --> LP
    LG -->|chat completion| PR
    LG --> PG
    LG --> LS
    DET --> PR
```

## 4. Component responsibilities

| Component | Responsibility |
|---|---|
| React frontend | Conversational + review UI, maps, budget views |
| FastAPI API | REST facade, validation, authn/authz, rate limit, error mapping |
| **LangGraph orchestrator** | **Authoritative workflow state; requirement/research/itinerary/optimization coordination; HITL pause/resume; retry/failure routing; checkpointing/recovery; final approval lifecycle** |
| **AutoGen subsystem** | **Bounded collaborative agent tasks (Destination Research, Attraction Research, Travel Planning, Recommendation Analyst); returns structured validated results** |
| Deterministic services | Scheduling, clustering, route/time, budget ledger, comparisons |
| MCP servers | travel-data (read), travel-action (future, gated) |
| LangChain | Selective: LLM integrations, structured outputs, prompt templates, reusable tools/retrievers |
| LangSmith | Optional tracing/observability |
| Providers | Groq, Gemini, Ollama |

## 5. Execution model and data flows

### 5.1 LangGraph-owned lifecycle

LangGraph owns the trip lifecycle: requirement coordination → research coordination → itinerary
generation → deterministic validation → optimization → HITL pause/resume → approval → final
itinerary. LangGraph persists authoritative checkpointed state.

### 5.2 AutoGen as bounded node

When collaborative agent execution is useful (e.g., research team, planning team, recommendation
analysis), LangGraph invokes an AutoGen team as a bounded workflow node. AutoGen executes the
bounded task and returns a structured, Pydantic-validated result to LangGraph, which writes it
into authoritative state.

### 5.3 HITL

Primary approval boundary: LangGraph `interrupt`/checkpoint + resume. Approval binds to
workflow ID, itinerary version, content hash. AutoGen may assist with revisions through bounded
nodes but cannot approve or commit.

## 6. State ownership

- **LangGraph owns:** trip workflow ID, current workflow state, current itinerary version, research
  task status, approval status, final approved itinerary.
- **AutoGen owns:** internal team execution state only, during a bounded run.
- Persistence of both where necessary; LangGraph is authority for progression.

## 7. Security, observability, MCP, tech requirements

(Security/ops/MCP/LangChain/LangSmith content as in the prior version, updated so LangSmith is
optional and MCP remains the single tool contract used by both layers.)

## 8. Summary of revised stack

| Layer | Choice |
|---|---|
| Frontend | React + TS + Tailwind |
| Backend | FastAPI |
| Orchestration | **LangGraph (primary)** + **AutoGen AgentChat (bounded subsystem)** |
| LLM plumbing | **Selective LangChain** |
| Observability | **Optional LangSmith** |
| DB | PostgreSQL + PostGIS |
| Models | Groq, Gemini, Ollama |

## 9. Risks

- Cross-framework state boundary (LangGraph ↔ AutoGen) — primary new risk.
- AutoGen maintenance mode / MAF direction — still open strategic risk.

## 10. Non-goals

No frontend implementation, no deployment, no booking/payment execution, no new framework POC, no
framework re-selection.

---

*Companion documents: `ARCHITECTURE-DECISIONS.md`, `DATABASE-DESIGN.md`, `API-DESIGN.md`,
`IMPLEMENTATION-ROADMAP.md`, `ORCHESTRATION-DECISION.md`, `UI-UX-DIRECTION.md`.*
