# Travel Genie 2.0 — Target Architecture (`reports/TRAVEL-GENIE-2.0-ARCHITECTURE.md`)

**Design Discipline:** Small bounded specialist set (**6 roles max**, **no agent swarms**). **CHITRAGUPT** is the control plane. **Deterministic backend services** own all calculations, permissions, state transitions, data integrity, and execution authorization. **PostgreSQL** remains the single durable source of truth (no Kafka, no Neo4j until proven necessary).

```mermaid
flowchart TB
  subgraph UX["1. Experience Layer (React 19 + Three.js + Mobile-Ready)"]
    Web["Discover OS / Wizard / Command Centre / Approvals"]
    Voice["Voice (gemini-live-1) + Text + Screen State"]
    Viz["SVG / Optional Google Maps + What-If Lab + Vision Upload"]
  end

  subgraph CP["2. CHITRAGUPT Control Plane & Typed Travel Command Language"]
    TCL["TravelCommand IR (Intent / Scope / Constraints / Approval Flag)"]
    Auth["Unified Approval & Permission Gateway (HITL + RBAC)"]
    GW["Central LLM Intelligence Gateway (Task Routing + Fallback + Cost Ledger)"]
  end

  subgraph Agents["3. Bounded Specialist Runtime (LangGraph Authoritative)"]
    SP1["Travel Planner"]
    SP2["Discovery (MCP)"]
    SP3["Optimization (CP-SAT Wrapper)"]
    SP4["Traveller Intelligence"]
    SP5["Situation Monitor"]
    SP6["Execution (2-TX Outbox)"]
  end

  subgraph Intel["4. Knowledge, Intelligence & Simulation"]
    Mem["Traveller Memory (Explicit vs Inferred + Confidence + pgvector)"]
    Risk["Deterministic Disruption & Risk Engine (Weather/Traffic/Hours)"]
    Twin["Travel Digital Twin + Scenario Simulator + Pareto 3-Profile"]
    Opt["OR-Tools CP-SAT (Fixed 'fastest' + Meal Breaks + Same-Day)"]
  end

  subgraph Data["5. Durable Event & Storage Core (PostgreSQL 17 + PostGIS + pgvector)"]
    DB[("Authoritative PG (Trips, Versions, Progress, Outbox, Audit)")]
    EvLog[("Append-Only trip_domain_events + PG LISTEN/NOTIFY")]
    Obs["OTel Traces + Secret-Redacted Logs + Eval Harness"]
  end

  UX --> TCL
  TCL --> Auth
  TCL --> GW
  Auth --> Agents
  GW --> Agents
  SP1 & SP2 & SP3 & SP4 & SP5 & SP6 --> Intel
  Intel --> Opt
  Agents --> EvLog
  Agents --> DB
  SP6 -->|"2-TX Claim/Lease + External Outside TX"| DB
  Agents -.-> Obs
  EvLog -.->|"Real-Time SSE Fan-Out"| UX
```

## Key Architectural Contracts
1. **Execution Sandbox Lifecycle (Generalized from `booking_outbox.py`):**
   `PROPOSED → VALIDATED → AUTHORIZED → EXECUTING → SUCCEEDED | FAILED | UNCERTAIN → RECONCILED`
2. **Event-Driven Persistence:** Replace in-memory `trip_events.py` with PG `trip_domain_events` + `LISTEN/NOTIFY` (supports multi-worker SSE + replay without Kafka).
3. **Deterministic Risk Boundary:** Weather/traffic/closure risk scores are computed purely by deterministic formulas or calibrated statistical models — **never hallucinated by LLMs**.
4. **LLM Gateway Routing Table:**
   - Simple intent/acknowledgement → `gemini-3.5-flash-lite` or local `llama3.2:latest`
   - Complex multi-city reasoning → `gemini-3.8-flash` / `openai/gpt-oss-120b`
   - Structured JSON extraction → schema-constrained model (`max_tokens >= 256` on `gpt-oss`)
   - Vision / screenshot → multimodal Gemini
   - Routes, budgets, risk scores, state transitions → **deterministic Python / OR-Tools**
