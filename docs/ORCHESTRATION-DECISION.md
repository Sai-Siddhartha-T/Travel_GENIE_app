# Travel-Genie — Orchestration Decision: Combined LangGraph + AutoGen

**Version:** 1.1 (revised)
**Status:** Accepted (revised architecture, pending documentation approval)
**Supersedes:** ADR-0001 (AutoGen AgentChat as primary production orchestration) in its
production-orchestration aspect.

## 1. Decision

Use **LangGraph as the primary workflow orchestrator** and **AutoGen AgentChat as a specialized
multi-agent subsystem**.

- LangGraph owns the complete Travel-Genie trip lifecycle: workflow state, requirement
  extraction coordination, research task coordination, itinerary generation workflow, deterministic
  validation coordination, itinerary optimization coordination, HITL pause/resume, retry and failure
  routing, checkpointing/recovery, and final itinerary approval lifecycle.
- LangGraph owns the authoritative workflow state and approval lifecycle.
- AutoGen is invoked by LangGraph as a **bounded workflow node** when collaborative agent
  execution is useful.
- AutoGen returns structured, validated results to LangGraph.
- AutoGen does **not** own the overall trip lifecycle or final approval state.

## 2. Responsibilities

### 2.1 LangGraph owns

| Responsibility | Detail |
|---|---|
| Workflow state | Single authoritative trip workflow state |
| Requirement extraction coordination | Clarification, structured requirement capture |
| Research task coordination | Destination + attraction research orchestration |
| Itinerary generation workflow | Multi-step itinerary workflow |
| Deterministic validation coordination | Schedule/budget/opening-hours checks |
| Itinerary optimization coordination | Route/time/cost optimization |
| HITL pause/resume | Interrupt/resume approval boundary |
| Retry and failure routing | Failure handling and re-routing |
| Checkpointing and recovery | Durable workflow checkpoints |
| Final itinerary approval lifecycle | Approve/reject/modify/commit |

### 2.2 AutoGen owns (bounded)

| Component | Role |
|---|---|
| Destination Research Agent | Destination-level research via MCP |
| Attraction Research Agent | Attraction discovery via MCP |
| Travel Planning Agent | Itinerary proposal generation |
| Recommendation Analyst | Recommendation/budget-oriented analysis |

AutoGen executes bounded collaborative tasks (team runs with termination conditions) and returns
structured validated results.

## 3. State ownership

### 3.1 Authoritative state (LangGraph)

- Trip workflow ID.
- Current workflow state.
- Current itinerary version.
- Research task status.
- Approval status.
- Final approved itinerary reference.

### 3.2 AutoGen-owned state

- Internal team execution state (conversation, agent states, intermediate messages) for the
  duration of a bounded run.

### 3.3 Persistence and authority

- Persist both where necessary.
- LangGraph is the authority for workflow progression, versions and approvals.
- AutoGen internal state is execution-scoped and never authoritative for lifecycle decisions.

### 3.4 Consistency and recovery rules

1. LangGraph persists checkpoint at each node boundary, including delegated AutoGen outputs.
2. AutoGen outputs are validated (Pydantic) before entering LangGraph state.
3. On AutoGen failure: LangGraph performs retry/failure routing using its authoritative state;
   AutoGen internal state is not used to advance the lifecycle.
4. Decisions are only accepted at the LangGraph approval boundary, bound to workflow ID, version
   and content hash.

## 4. HITL design

- Primary approval boundary: LangGraph checkpointing / interrupt / resume.
- Approval binds to workflow ID, itinerary version and content hash.
- AutoGen may assist with revisions (through bounded nodes) but cannot independently approve or
  commit an itinerary.

## 5. LangChain usage (selective)

- LLM integrations (OpenAI-compatible clients for Groq/Gemini/Ollama).
- Structured outputs via Pydantic validation.
- Prompt templates where justified.
- Reusable tools/retrievers where justified.

Avoid unnecessary abstraction layers.

## 6. LangSmith usage (optional)

- LangGraph tracing primary.
- AutoGen task observability where integration permits.
- Model-call latency and token usage.
- Debugging and evaluation datasets.

Must be optional; application must function when tracing is disabled. No personal travel
information or secrets in traces without appropriate privacy controls.

## 7. MCP integration

- MCP remains the standardized external tool interface.
- Both LangGraph nodes and AutoGen agents access MCP through a shared tool layer.
- Avoid competing tool contracts or duplicated business logic.
- Keep existing attraction MCP server and schemas compatible.

## 8. Execution boundary diagram

```mermaid
flowchart TD
    LG["LangGraph Orchestrator<br/>(authority: state, lifecycle, HITL, approval)"]
    subgraph Bounded["Bounded AutoGen node(s)"]
        AUTO["AutoGen AgentChat team"]
        MCP["MCP travel-data / travel-action"]
    end
    LG -->|"invoke node"| AUTO
    AUTO --> MCP
    AUTO -->|"structured validated result"| LG
    LG -->|"checkpoint / interrupt / resume / decide"| PG[("PostgreSQL + PostGIS")]
```

## 9. Testing requirements

- Process restarts during delegated AutoGen execution.
- Duplicate decisions.
- Stale approvals.
- Failures during delegated agent execution.
- HITL resume after AutoGen failure.
- State consistency between LangGraph checkpoints and AutoGen outputs.

## 10. Genuine technical blockers / open items (revised architecture)

1. **Cross-framework state boundary:** coordinating LangGraph checkpoints with AutoGen bounded-run
   state reliably (resume semantics, failure routing) is the primary new engineering risk; requires
   an integration spike before production hardening.
2. **AutoGen maintenance-mode direction:** Microsoft Agent Framework is the successor; AutoGen
   remains a subsystem, not the primary orchestrator, reducing but not eliminating strategic risk.
3. **LangGraph checkpoint backend selection** for production (in-memory vs Postgres-backed) pending
   implementation phase.
4. **Live model capability verification** for combined path (function calling + structured output)
   remains pending free-tier attestation — unchanged from prior phase.

No new framework POC is required and the framework-selection discussion is closed per this
revision.

---

*Companion documents: `PRODUCTION-ARCHITECTURE.md`, `ARCHITECTURE-DECISIONS.md`, `IMPLEMENTATION-ROADMAP.md`, `UI-UX-DIRECTION.md`.*
