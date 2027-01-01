# Architecture Audit (`reports/architecture-audit.md`)

**Baseline:** `main` @ `edaa387d` · **Repository Layout:**
- **Backend:** `7` API modules, `41` service modules, `18` SQLAlchemy ORM model files, `12` tool modules, `16` Alembic migrations (`0001–0016`), `42` test files.
- **Frontend:** React 19 + TypeScript 5.7 + Vite 6 + Tailwind 3 + Three.js/R3F/GSAP; `4` pages (`LandingPage`, `PlanTripPage`, `CommandCentrePage`, `ApprovalsPage`), `6` feature folders (`approvals`: 3, `assistant`: 1, `chitragupt`: 6, `destinations`: 11, `itinerary`: 9, `trips`: 3), `50` `.ts`/`.tsx` files.
- **MCP Companion App:** `mcp_app/` (`server.py` with `3` tools, `1` UI resource, `238,060 B` built HTML).
- **Eval & POCs:** `backend/framework_evaluation/` + `backend/framework_pocs/{microsoft_agent_framework,crewai,autogen}`.

```mermaid
flowchart TB
  subgraph Experience["Experience Layer (React 19 + Vite + Three.js)"]
    LP["LandingPage (Discover OS: 50 Cities)"]
    PP["PlanTripPage (6-Step Wizard + Modes A/B/C)"]
    CC["CommandCentrePage (Itinerary / Mobility / Routes / Assistant)"]
    AP["ApprovalsPage (Booking Execution & Razorpay)"]
    CD["ChitraguptDock (Voice + Text SSE + Screen State)"]
  end

  subgraph Control["CHITRAGUPT Control Plane & Backend (FastAPI)"]
    API["FastAPI Routers (routes.py, platform_routes.py, catalog_routes.py)"]
    CG["Chitragupt Live + Command Loop (61 Tools, 4 HITL-Gated)"]
    TLS["ThinkingLevelSelector (minimal/low/medium/high)"]
    LLM["LLMProviderRegistry (Gemini / Groq / Ollama / Mock)"]
  end

  subgraph Runtime["Workflow & Optimization Runtime"]
    LG["LangGraph Authoritative Workflow (Durable Registry + Checkpoints)"]
    AG["Bounded AutoGen Attraction Research"]
    OPT["OR-Tools CP-SAT Deterministic Optimizer"]
    BO["Booking Outbox (2-TX Claim/Lease Protocol)"]
  end

  subgraph Data["Persistence & External Services"]
    PG[("PostgreSQL 17.3 (travel_genie, Alembic 0016)")]
    CAT[("Catalog PG DB (travel_genie_catalog, DOUBLE PRECISION[])")]
    MCP["Discovery MCP Server (stdio)"]
    EXT["ORS (Live OK) / Hotelbeds (Status OK) / SerpApi (0/250) / Google (Billing Blocked) / Razorpay (400)"]
  end

  Experience --> API
  CD --> CG
  CG --> TLS
  CG --> LLM
  CG --> API
  API --> LG
  LG --> AG
  LG --> OPT
  API --> BO
  LG --> PG
  BO --> PG
  API --> CAT
  AG --> MCP
  MCP --> EXT
  BO --> EXT
```

## Subsystem Map

| Subsystem | Source Location | Entry Points | Dependencies | Error Handling & Recovery | Existing Tests | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **API Layer** | `backend/app/api/` (`7` files) | `routes.py`, `platform_routes.py`, `catalog_routes.py` | FastAPI `0.162.7`, Pydantic v2 | Structured `AppError`, request IDs, `401`/`403`/`409` | `test_api.py`, `test_platform_upgrade.py` | Live `:8000` verified |
| **LangGraph Workflows** | `backend/app/workflows/` | `graph.py`, `runtime.py`, `conversation_graph.py` | PostgreSQL checkpoints, `WorkflowRegistry` | Durable pre-flight registry, recovery reconciliation | `test_workflow.py`, `test_pending_modification_recovery.py` | `test_pending_modification_recovery.py` fixed & passing |
| **CHITRAGUPT OS** | `chitragupt_live.py`, `chitragupt_tools.py`, `chitragupt_brain.py`, `chitragupt_memory.py` | `/api/chitragupt/*` | `TOOL_REGISTRY` (`61`), `ThinkingLevelSelector`, LLM registry | Single-use HITL confirmation burn (TX A/B), owner isolation | `test_chitragupt.py`, `test_chitragupt_screen_control.py`, `test_connected_os_and_brain.py` | Live Chrome SSE + screen awareness verified |
| **OR-Tools Optimizer** | `backend/app/services/optimization.py` | `optimize_itinerary()` | `ortools 9.12.4544`, `opening_windows.py`, `budget.py` | Deterministic `5s` limit, explicit `infeasible`/`incomplete` | `test_optimization.py` | 12 independent checks passed |
| **Trip Modes & Replanning** | `trip_modes.py`, `trip_replanning.py` | `/api/v1/trips/*` | `trip_destinations`, `activity_progress` (`visit_id`) | `409` stale-version guard, `202` preview gate | `test_platform_upgrade.py`, `test_production_hardening_p0_p1.py` | Verified in pytest |
| **Booking & Outbox** | `booking_foundation.py`, `booking_outbox.py`, `razorpay_payments.py`, `hotelbeds_checkout.py` | `/api/trips/{id}/booking*`, `/razorpay*`, `/hotelbeds*` | `booking_*` tables, Razorpay, Hotelbeds | 2-TX claim/lease (`FOR UPDATE SKIP LOCKED`), uncertain state | `test_booking_foundation.py`, `test_razorpay_payments.py` | Mock-verified; Razorpay live blocked (`400`) |
| **Discovery & MCP** | `backend/app/tools/attraction_server.py`, `mcp_app/server.py` | stdio MCP server | ORS, SerpApi, Google Places/Routes/Geocoding | Fallback to `curated_city_catalog` on `429` | `test_mcp.py`, `test_openrouteservice.py` | ORS live `200`; `mcp_app` standalone OK |
| **Dual PostgreSQL** | `backend/app/db/`, `alembic/versions/0001–0016` | `engine.py`, `catalog_db.py` | PG `17.3` | Silent fallback to `DOUBLE PRECISION[]` (no `pgvector`) | `test_database.py` | `0016 (head)`; hotel dedupe patched |
| **LLM Registry** | `backend/app/llm/` | `default_registry.resolve()` | Gemini, Groq, Ollama, Mock | `_model_for_provider()` fixed cross-provider bleed (`edaa387d`) | `test_remediation_regressions.py` | Gemini, Groq, Ollama live verified |
| **Eval Harness & POCs** | `framework_evaluation/`, `framework_pocs/` | CLI (`python -m framework_evaluation`) | 3 isolated venvs, mock MCP env | Fixed in `edaa387d` + 3 POC test files | `34/34` eval; MAF `6/6`, CrewAI `9/9`, AutoGen `10/10` | Offline suites pass; live benchmark not run |
