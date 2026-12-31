# Travel-Genie

**Agentic AI Travel Planning, Decision-Making & Execution Operating System for India — powered by `GENIE — CHITRAGUPT`**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.162-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=020617)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.2-064e3b)
![AutoGen](https://img.shields.io/badge/AutoGen-0.7.5-0f5c4d)
![MCP](https://img.shields.io/badge/MCP-2.3-111827)
![OR--Tools](https://img.shields.io/badge/OR--Tools_CP--SAT-9.12-4285F4)
![Gemini Live](https://img.shields.io/badge/Gemini_Live_1-Real--Time_Voice-1a73e8)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%2F17_%2B_pgvector-336791?logo=postgresql&logoColor=white)

Travel-Genie unifies a **real-time speech-to-speech AI operating assistant (`GENIE — CHITRAGUPT`)**, **three unified trip-planning modes**, **versioned live trip replanning**, **50 canonical Indian destinations**, **deterministic optimization**, **dual PostgreSQL persistence**, and a **simplified, zero-jargon crystal-glass web workspace** into one cohesive travel operating system.

> **Booking & Payments Disclaimer:** Travel-Genie implements full booking transaction foundations, passenger forms, authorization records, idempotency, webhook verification, and Razorpay **test-mode** checkout alongside official airline/IRCTC/Ola redirect links. **It is not yet a live commercial travel-supplier booking engine.** Never treat test-mode payments or simulated tickets as externally confirmed reservations. See [docs/booking-provider-readiness-matrix.md](docs/booking-provider-readiness-matrix.md).

---

## Table of Contents

- [Key Capabilities](#key-capabilities)
- [System Architecture](#system-architecture)
- [Three Unified Planning Modes](#three-unified-planning-modes)
- [Live Trip Replanning & Versioning](#live-trip-replanning--versioning)
- [GENIE — CHITRAGUPT Operating Assistant](#genie--chitragupt-operating-assistant)
- [50 Indian Destinations Registry](#50-indian-destinations-registry)
- [Dual-Database Architecture & Migrations](#dual-database-architecture--migrations)
- [API & Real-Time SSE Reference](#api--real-time-sse-reference)
- [Security, HITL Safety & Invariants](#security-hitl-safety--invariants)
- [Technology Stack](#technology-stack)
- [Repository Layout](#repository-layout)
- [Environment Variables Reference](#environment-variables-reference)
- [Local Development (Windows PowerShell)](#local-development-windows-powershell)
- [Testing & Verification Status](#testing--verification-status)
- [Deployment (Railway + Vercel)](#deployment-railway--vercel)
- [Known Limitations & Documentation Index](#known-limitations--documentation-index)

---

## Key Capabilities

| Pillar | What Is Implemented |
| :--- | :--- |
| **Three Unified Planning Modes** | **Explore One City** (no origin required, zero intercity legs), **Multi-City Trip** (strict sequential `Destination N-1 → N` journeys with drag-and-drop reordering, configurable up to 10 stops), and **City to City** (full origin → destination planning with 6-step wizard). |
| **Live Trip Replanning** | Active-trip progress tracking (`NOT_STARTED`, `IN_PROGRESS`, `COMPLETED`, `SKIPPED`, `CANCELLED`, `RESCHEDULED`), pin protection, booking conflict detection, preview-before-apply diffs, immutable `v+1` commits on the same trip, version compare, and auditable rollback. |
| **GENIE — CHITRAGUPT Voice & Agentic OS** | Native **`gemini-live-1`** speech-to-speech (WebRTC + ephemeral auth tokens + barge-in), **12 Indian languages + code-switching**, **automatic thinking-level selection** (`minimal` / `low` / `medium` / `high`), **61 authoritative tools** (incl. **7 live screen-awareness & UI control tools**), PII-redacted `LiveScreenState`, 2-frame `ui_verified` ACK loop, persistent per-user semantic memory, emotion-aware tone adaptation, and habit/intent profiling. |
| **Production Hardening (P0/P1)** | Strict per-principal/guest tenant isolation (`owner_profile_id`), destination-aware multi-city replanning, unified preview-and-approval on active `PUT /destinations` (`202 awaiting_approval`), `409 Conflict` stale-version guard, stable `visit_id` diffing, recursive PII audit redaction, atomic single-use HITL token burn, 2-TX booking outbox claim/lease worker, honest 6-category budget ledger, and per-destination `coverage_matrix`. |
| **Unified Multi-LLM Brain + World Knowledge** | Automatic failover across **Gemini → Groq → Ollama** via `default_registry`, grounded with live **SerpApi Google Search** outside-world context and full active trip/route/past-plan injection. |
| **50 Canonical Indian Destinations** | Single Pydantic-validated registry ([destinations.py](backend/app/data/destinations.py)) uniting the original 20 + 30 newly added cities, towns, hill stations, and coastal/mountain regions with real GPS coordinates, aliases, landmarks, and parity checks. |
| **Mobility, Stays, Food & Ola Cab** | 8 official Indian airlines direct booking links (IndiGo, Air India, Air India Express, Akasa Air, SpiceJet, Fly91, Star Air, IndiaOne Air), SerpApi flight feed, IRCTC train schedules, budget-strict hotels & cafés, **GPS "Find Places/Hotels Near Me"**, and HITL-gated **Ola Web Deep Link** booking. |
| **Deterministic Orchestration & Optimization** | **LangGraph 1.2** workflow authority + durable PostgreSQL checkpoints, **AutoGen 0.7.5** bounded specialist agents (`destination_research`, `budget_analysis`, `itinerary_analysis`), **LangChain-Core 1.9** `StructuredTool` wrappers, **MCP 2.3** discovery & planner servers, and **OR-Tools CP-SAT 9.12** scheduling. |
| **Crystal-Glass, Zero-Jargon UI** | React 19 + TypeScript workspace with immersive **Three.js / React Three Fiber** + **GSAP** split-screen city scenes, ultra-transparent `.tg-glass-card` design parity across all 5 trip workspace pages, real-time **FastAPI SSE** updates, and everyday non-technical labels. |

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend — React 19 + Vite 6 + Crystal-Glass UI"]
        UI["Discover OS | Plan & Launch (3 Modes) | 5-Page Trip Workspace"]
        VFX["Three.js / R3F + GSAP Split-Screen City VFX Stage"]
        DOCK["Persistent CHITRAGUPT Dock (WebRTC Voice + Text + HITL Card)"]
    end

    subgraph Realtime["Real-Time & Voice Layer"]
        GLIVE["Gemini Live 1 (v1beta Live Interactions API)"]
        SSE["FastAPI SSE Streams (/api/trips/{id}/events & /command/stream)"]
    end

    subgraph Backend["FastAPI Authoritative Backend (Python 3.12)"]
        API["REST Routers: Core, Platform (v1), Catalog, Chitragupt"]
        BRAIN["Unified Multi-LLM Brain (Gemini -> Groq -> Ollama + SerpApi)"]
        THINK["ThinkingLevelSelector (minimal | low | medium | high)"]
        TOOLS["61-Tool Authoritative Chitragupt Registry\n(incl. 7 Live Screen-Control Tools)"]
        MODES["trip_modes.py + trip_replanning.py + trip_events.py"]
        LG["LangGraph 1.2 Workflow + Checkpoint Recovery"]
        AG["AutoGen 0.7.5 Bounded Specialists"]
        LC["LangChain-Core 1.9 StructuredTools (Pydantic)"]
        MCP["MCP 2.3 Servers (Discovery + Planner)"]
        OPT["OR-Tools CP-SAT Deterministic Optimizer"]
    end

    subgraph Providers["External & Live Providers (.env)"]
        EXT["Google Maps/Places/Geocoding | OpenRouteService | SerpApi | Hotelbeds | Razorpay Test | Ola Deep Link"]
    end

    subgraph Data["Dual PostgreSQL Persistence"]
        MAINDB[("travel_genie (Alembic 0001-0016)\nTrips (owner_profile_id), Multi-Dest, Progress (visit_id), Replanning, Versions, Memory, Outbox Leases, Audit")]
        CATDB[("travel_genie_catalog (pgvector 0.5.1)\nTravel Modes, Hotels, Food/Cafes, Forms, Tickets")]
    end

    DOCK <-->|"Ephemeral Auth Token"| GLIVE
    DOCK <-->|"Commands / HITL Confirm / ui_verified ACK"| API
    UI <-->|"REST + SSE Live Sync"| API
    SSE --> UI
    API --> THINK --> LG
    API --> BRAIN
    API --> TOOLS --> MODES
    LG --> AG
    LG --> LC
    LG --> MCP --> EXT
    MODES --> OPT
    LG --> MAINDB
    MODES --> MAINDB
    API --> CATDB
    MODES --> SSE
```

### Multi-Stage Human-in-the-Loop (HITL) Authorization Flow

Sensitive travel, booking, ride, and payment actions **never** execute from inferred LLM intent or detected vocal emotion.

```mermaid
sequenceDiagram
    participant U as User (Voice / Text)
    participant C as CHITRAGUPT
    participant B as FastAPI HITL Gate
    participant P as Provider / Deep Link

    U->>C: "Book Ola to Charminar" / "Approve & Pay"
    C->>B: Invoke protected tool
    B-->>C: status: awaiting_confirmation + single-use HMAC token
    C-->>U: Renders Confirm / Cancel card (UI + Speech)
    Note over B: Forged token -> 403 | Replayed token -> 409
    U->>B: Explicit Click: Confirm
    B->>P: Execute authorized step / Emit open_ola_url / Test Checkout
    P-->>B: Structured status / reference
    B-->>U: Live UI update + Audit log persisted
```

---

## Three Unified Planning Modes

All three modes share **one authoritative trip record** (`trips`), immutable itinerary versioning (`itinerary_versions`), progress tracking, and Chitragupt tool access:

| Mode | DB Value | UI Label | Origin Required? | Intercity Legs | Key Capabilities |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **Mode A: Within-City** | `within_city` | **Explore One City** | No (`origin = NULL`) | **Zero** (`[]`) | Single-city geographic planning boundary, morning/afternoon/evening schedule, meal breaks, pinned must-visit stops, local travel-time estimates. |
| **Mode B: Multi-Destination** | `multi_destination` | **Multi-City Trip** | Optional (Stop 1 starts) | Strict sequential **`N-1 → N`** | Add/remove stops, **drag-and-drop reordering** (plus ↑/↓ controls), per-stop stay days & transport mode, automatic leg/date/budget recalculation, configurable stop limit (`MAX_MULTI_DESTINATIONS=10`), pinned stop preservation. |
| **Mode C: City-to-City** | `city_to_city` | **City to City** | Yes | Origin ↔ Destination | Classic 6-step guided Plan & Launch wizard (`Cities → Dates → Travellers → Budget & Mode 4a/4b/4c/4d → Places → Review`) with voice/text checkpoint-by-checkpoint orchestration. |

---

## Live Trip Replanning & Versioning

```mermaid
flowchart LR
    V1["Saved Plan v1\n(Immutable)"] --> MARK["Manual Progress Updates\n(Done | In Progress | Skipped | Pin)"]
    MARK --> REQ["Replan Preview Request\n(Remaining Days | Single Day | Extend/Shorten | Skip City)"]
    REQ --> CHECK["Constraint & Booking Conflict Check\n(Locks Completed, In-Progress & Pinned Stops)"]
    CHECK --> DIFF["Before vs Proposed Diff\n(Added, Removed, Moved, Budget Delta, Warnings)"]
    DIFF -->|Keep Current Plan| REJ["Rejected (v1 Unchanged)"]
    DIFF -->|Apply Changes| V2["Atomic Commit -> Plan v2\n(Same trip_id, New Immutable Version)"]
    V2 --> CMP["Compare Any Two Versions / Auditable Restore -> v3"]
```

Mandatory guarantees enforced in [trip_replanning.py](backend/app/services/trip_replanning.py):

- **Destination-aware multi-city replanning** — resolves `day -> destination_id` (never `trip.destination` for earlier stops); completed and active historical destinations remain immutable.
- **Unified approval gate** — `PUT /api/v1/trips/{trip_id}/destinations` on active or booked trips routes through preview + conflict check (`HTTP 202 awaiting_approval`) instead of mutating silently.
- **Optimistic concurrency & locking** — approvals lock `Trip`, `WorkflowRun`, and `ReplanningRequest` (`FOR UPDATE`) and reject stale `base_version != current_version` with **`HTTP 409 Conflict`**.
- **Stable `visit_id` identity** — activity progress (`activity_progress.visit_id`), version diffs, and migrations match by stable `visit_id` first (never attraction name alone).
- **Honest multi-city budget ledger & route provenance** — counts `hotel_nights = max(0, stay_days - 1)`, preserves unknown transport fares as `None` (`budget_completeness="partial"`), enforces `sum(allocated_budget) <= total_budget` across a 6-category `budget_ledger`, tags synthetic legs `haversine_city_estimate`, and supports `optimize_for: "balanced" | "budget" | "fastest"` on CP-SAT optimization.
- **No clock-based completion guesses** — activities only become `COMPLETED` or `SKIPPED` via explicit user action.
- **Confirmed booking protection** — changes affecting authorized/confirmed `booking_proposals` or `booking_records` emit explicit warnings and **never** cancel or modify an external booking automatically.
- **Non-destructive previews & rollback** — every replan previews first (`awaiting_approval`); approval commits `v+1` on the same `trip_id`. Restoring an earlier version clones it into a new auditable `v+1` record.

---

## GENIE — CHITRAGUPT Operating Assistant

Chitragupt is the persistent conversational operating layer embedded across Discover OS, Plan & Launch, and all 5 trip workspace pages (never obscuring the active screen).

- **Live Voice Engine**: Uses `google-genai 3.7.0` **Live Interactions API** (`client.interactions.create` + `auth_tokens.create`, `api_version="v1beta"`, model `gemini-live-1`). Short-lived ephemeral tokens are minted server-side — `GEMINI_API_KEY` never reaches the browser.
- **Automatic Thinking-Level Orchestration** ([thinking_level_selector.py](backend/app/services/thinking_level_selector.py)):
  - `minimal` — greetings, acknowledgements, simple follow-ups (*Quick response*)
  - `low` — destination/hotel/restaurant/transport lookups (*Quick response*)
  - `medium` — full itineraries, single-day changes, budget comparisons (*Standard reasoning*)
  - `high` — multi-city optimization, conflicting constraints, remaining-days replanning (*Deep planning*)
- **Unified Multi-LLM Brain** ([chitragupt_brain.py](backend/app/services/chitragupt_brain.py)): Routes open-ended & outside-world queries across **Gemini → Groq → Ollama** failover, optionally grounded with live **SerpApi Google Search**, returning `brain_provider` on responses.
- **Semantic Memory & Habit Profiling** ([chitragupt_memory.py](backend/app/services/chitragupt_memory.py)): Persists preferences, dislikes, budget habits, past trips/PNRs, emotion trends, and `top_intents` (`record_intent_signal` + `compute_user_habit_profile`), injected into both voice and text prompts.
- **Multilingual & Code-Switching**: Supports English, Hindi, Telugu, Tamil, Marathi, Kannada, Malayalam, Bengali, Odia, Urdu (RTL), Bhojpuri, and Konkani, plus mixed-language commands (e.g., *"Pune se Hyderabad ka trip plan karo"*).
- **Live Screen Awareness & Verified UI Control** ([chitragupt_screen_tools.py](backend/app/services/chitragupt_screen_tools.py), [screenState.ts](frontend/src/features/chitragupt/screenState.ts)): Sends PII-redacted `LiveScreenState` (metadata only — zero screenshots, zero credentials), binds `activeTripId` strictly to `/trips/:tripId` (never stale `localStorage` on `/` or `/plan`), resolves all 50 cities + aliases via `resolveFrontendCity()`, and waits 2 `requestAnimationFrame`s before returning a `{ ui_verified, ui_mismatch, screen_after }` ACK to Gemini Live 1.
- **Connected 5-Page Sync**: Live UI actions (`select_discover_cities`, `update_plan_draft`, `set_planning_mode`, `set_multi_city_stops`, `set_language`, `select_ui_option`, `patch_screen_form`, `trigger_ui_control`, `trigger_auto_fill_places`, `download_plan`, `highlight_day`, `highlight_place`, `set_ola_ride`, `open_ola_url`, `bind_trip`, `navigate`, `invalidate_queries`) update screens instantly with zero manual refreshes.

<details>
<summary><strong>View All 61 Authoritative Chitragupt Tools (click to expand)</strong></summary>

| Category | Tools |
| :--- | :--- |
| **Discovery & Routes (13)** | `search_destinations`, `search_attractions`, `search_restaurants`, `search_hotels`, `search_flights`, `search_trains`, `search_buses`, `search_cabs`, `calculate_routes`, `compare_transport_options`, `compare_hotels`, `get_route_insights`, `search_world_knowledge` |
| **Live Screen Awareness & Universal UI Control (7)** | `get_screen_state`, `set_planning_mode`, `set_multi_city_stops`, `set_ui_language`, `select_catalog_option`, `patch_screen_field`, `trigger_ui_control` |
| **Plan & Launch Checkpoints / MCP (6)** | `select_discover_cities`, `update_plan_draft`, `auto_fill_places`, `jump_to_checkpoint`, `download_plan`, `launch_plan_and_orchestrate` |
| **Explore One City & Classic Trip (5)** | `create_trip`, `create_within_city_trip`, `generate_city_itinerary`, `get_trip_status`, `get_active_trip` |
| **Multi-City Journeys (5)** | `create_multi_destination_trip`, `add_destination_to_trip`, `remove_destination_from_trip`, `reorder_trip_destinations`, `update_destination_duration` |
| **Active Trip Progress & Live Replanning (9)** | `get_trip_progress`, `mark_activity_completed`, `mark_activity_skipped`, `replan_remaining_days`, `replan_selected_day`, `replan_remaining_destinations`, `compare_itinerary_versions`, `restore_itinerary_version`, `calculate_remaining_trip_budget` |
| **Itinerary, Budget & Specialists (4)** | `get_itinerary`, `modify_itinerary`, `recalculate_budget`, `run_specialist_analysis` |
| **Navigation & Live Ola Cab (4)** | `navigate_page`, `focus_itinerary_view`, `ask_ola_destination`, `prepare_ola_ride` *(HITL)* |
| **Booking & 3-Stage Payments (5)** | `prepare_booking_proposal`, `get_booking_status`, `approve_itinerary` *(HITL)*, `authorize_booking` *(HITL)*, `initiate_payment` *(HITL)* |
| **Memory & Past Plans (3)** | `save_user_memory`, `recall_user_memories`, `get_past_bookings` |

</details>

---

## 50 Indian Destinations Registry

Managed centrally in [destinations.py](backend/app/data/destinations.py) (`validate_destination_registry()` → `valid: true, count: 50, errors: []`) with full alias resolution (`Mysore`↔`Mysuru`, `Bangalore`↔`Bengaluru`, `Pondicherry`↔`Puducherry`, `Aurangabad`↔`Chhatrapati Sambhajinagar`, `Trivandrum`↔`Thiruvananthapuram`, `Alleppey`↔`Alappuzha`, `Calicut`↔`Kozhikode`, `Vizag`↔`Visakhapatnam`, `Allahabad`↔`Prayagraj`, `Kashi`/`Banaras`↔`Varanasi`).

<details>
<summary><strong>View Complete 50-Destination Matrix (click to expand)</strong></summary>

| # | Canonical ID | Display Name | State / UT | Region | Type | Airport Code | Landmarks | Cohort |
| :-: | :--- | :--- | :--- | :--- | :--- | :-: | :-: | :--- |
| 1 | `pune` | **Pune** | Maharashtra | West | `city` | `PNQ` | 6 | Original 20 |
| 2 | `hyderabad` | **Hyderabad** | Telangana | South | `city` | `HYD` | 6 | Original 20 |
| 3 | `chennai` | **Chennai** | Tamil Nadu | South | `city` | `MAA` | 6 | Original 20 |
| 4 | `goa` | **Goa** | Goa | West | `coastal_region` | `GOI` | 6 | Original 20 |
| 5 | `kolkata` | **Kolkata** | West Bengal | East | `city` | `CCU` | 6 | Original 20 |
| 6 | `bengaluru` | **Bengaluru** | Karnataka | South | `city` | `BLR` | 6 | Original 20 |
| 7 | `mumbai` | **Mumbai** | Maharashtra | West | `city` | `BOM` | 6 | Original 20 |
| 8 | `delhi` | **Delhi** | Delhi NCR | North | `city` | `DEL` | 6 | Original 20 |
| 9 | `manali` | **Manali** | Himachal Pradesh | North | `hill_station` | `KUU` | 6 | Original 20 |
| 10 | `ahmedabad` | **Ahmedabad** | Gujarat | West | `city` | `AMD` | 6 | Original 20 |
| 11 | `jaipur` | **Jaipur** | Rajasthan | North | `city` | `JAI` | 6 | Original 20 |
| 12 | `mysore` | **Mysuru** | Karnataka | South | `city` | `MYQ` | 6 | Original 20 |
| 13 | `pondicherry` | **Pondicherry** | Puducherry | South | `coastal_region` | `PNY` | 6 | Original 20 |
| 14 | `agra` | **Agra** | Uttar Pradesh | North | `city` | `AGR` | 6 | Original 20 |
| 15 | `varanasi` | **Varanasi** | Uttar Pradesh | North | `city` | `VNS` | 6 | Original 20 |
| 16 | `udaipur` | **Udaipur** | Rajasthan | North | `city` | `UDR` | 8 | Original 20 |
| 17 | `kochi` | **Kochi** | Kerala | South | `city` | `COK` | 6 | Original 20 |
| 18 | `srinagar` | **Srinagar** | Jammu & Kashmir | North | `city` | `SXR` | 6 | Original 20 |
| 19 | `shimla` | **Shimla** | Himachal Pradesh | North | `hill_station` | `SLV` | 6 | Original 20 |
| 20 | `amritsar` | **Amritsar** | Punjab | North | `city` | `ATQ` | 6 | Original 20 |
| 21 | `jodhpur` | **Jodhpur** | Rajasthan | North | `city` | `JDH` | 5 | Added 30 |
| 22 | `jaisalmer` | **Jaisalmer** | Rajasthan | North | `town` | `JSA` | 4 | Added 30 |
| 23 | `rishikesh` | **Rishikesh** | Uttarakhand | North | `town` | `DED` | 5 | Added 30 |
| 24 | `dehradun` | **Dehradun** | Uttarakhand | North | `city` | `DED` | 4 | Added 30 |
| 25 | `dharamshala` | **Dharamshala** | Himachal Pradesh | North | `hill_station` | `DHM` | 4 | Added 30 |
| 26 | `leh` | **Leh** | Ladakh | North | `region` | `IXL` | 4 | Added 30 |
| 27 | `lucknow` | **Lucknow** | Uttar Pradesh | North | `city` | `LKO` | 4 | Added 30 |
| 28 | `ayodhya` | **Ayodhya** | Uttar Pradesh | North | `town` | `AYJ` | 4 | Added 30 |
| 29 | `prayagraj` | **Prayagraj** | Uttar Pradesh | North | `city` | `IXD` | 4 | Added 30 |
| 30 | `indore` | **Indore** | Madhya Pradesh | Central | `city` | `IDR` | 4 | Added 30 |
| 31 | `bhopal` | **Bhopal** | Madhya Pradesh | Central | `city` | `BHO` | 4 | Added 30 |
| 32 | `nagpur` | **Nagpur** | Maharashtra | Central | `city` | `NAG` | 4 | Added 30 |
| 33 | `nashik` | **Nashik** | Maharashtra | West | `city` | `ISK` | 4 | Added 30 |
| 34 | `chhatrapati-sambhajinagar` | **Chhatrapati Sambhajinagar** | Maharashtra | West | `city` | `IXU` | 4 | Added 30 |
| 35 | `surat` | **Surat** | Gujarat | West | `city` | `STV` | 4 | Added 30 |
| 36 | `vadodara` | **Vadodara** | Gujarat | West | `city` | `BDQ` | 4 | Added 30 |
| 37 | `munnar` | **Munnar** | Kerala | South | `hill_station` | `COK` | 4 | Added 30 |
| 38 | `alappuzha` | **Alappuzha** | Kerala | South | `coastal_region` | `COK` | 4 | Added 30 |
| 39 | `thiruvananthapuram` | **Thiruvananthapuram** | Kerala | South | `city` | `TRV` | 4 | Added 30 |
| 40 | `kozhikode` | **Kozhikode** | Kerala | South | `city` | `CCJ` | 4 | Added 30 |
| 41 | `madurai` | **Madurai** | Tamil Nadu | South | `city` | `IXM` | 4 | Added 30 |
| 42 | `rameswaram` | **Rameswaram** | Tamil Nadu | South | `town` | `IXM` | 4 | Added 30 |
| 43 | `ooty` | **Ooty** | Tamil Nadu | South | `hill_station` | `CJB` | 4 | Added 30 |
| 44 | `kodaikanal` | **Kodaikanal** | Tamil Nadu | South | `hill_station` | `IXM` | 4 | Added 30 |
| 45 | `coimbatore` | **Coimbatore** | Tamil Nadu | South | `city` | `CJB` | 4 | Added 30 |
| 46 | `visakhapatnam` | **Visakhapatnam** | Andhra Pradesh | South | `city` | `VTZ` | 4 | Added 30 |
| 47 | `bhubaneswar` | **Bhubaneswar** | Odisha | East | `city` | `BBI` | 4 | Added 30 |
| 48 | `puri` | **Puri** | Odisha | East | `coastal_region` | `BBI` | 4 | Added 30 |
| 49 | `darjeeling` | **Darjeeling** | West Bengal | East | `hill_station` | `IXB` | 5 | Added 30 |
| 50 | `gangtok` | **Gangtok** | Sikkim | Northeast | `hill_station` | `IXB` | 4 | Added 30 |

</details>

> **Provenance Honesty:** Live attractions, hotels, restaurants, and routes are queried via configured `.env` APIs whenever available. Fallback landmarks carry explicit `source="curated_city_catalog"` provenance and distance estimates carry `source="haversine_city_estimate"` / `source="haversine_estimate"` with `is_live_quote: false`. `GET /api/v1/destinations/parity` reports honest per-destination, per-capability `coverage_matrix` (`attractions`, `hotels`, `routing`, `transport`).

---

## Dual-Database Architecture & Migrations

| Database | Purpose | Key Tables |
| :--- | :--- | :--- |
| **`travel_genie`** (Alembic `0001–0016`) | Authoritative application, LangGraph checkpoints, multi-destination journeys, active-trip progress, replanning diffs, Chitragupt sessions/memory, bookings, outbox leases & audit trail | `trips`, `workflow_runs`, `workflow_registry`, `itinerary_versions`, `planned_visits`, `trip_destinations`, `trip_progress`, `activity_progress`, `replanning_requests`, `replanning_changes`, `conversations`, `pending_modifications`, `booking_proposals`, `booking_authorizations`, `booking_records`, `payment_attempts`, `refund_records`, `chitragupt_sessions`, `chitragupt_tool_audit_logs`, `chitragupt_user_memories`, `chitragupt_behavior_events` |
| **`travel_genie_catalog`** (`pgvector 0.5.1`) | Travel mode catalog, hotels, food & cafés, passenger booking forms, and issued sandbox tickets/vouchers | `catalog_travel_modes`, `catalog_hotels`, `catalog_food_cafes`, `booking_passenger_forms`, `booking_tickets` |

**Alembic Migrations (`backend/alembic/versions/`):** `0001` initial schema · `0002` execution idempotency · `0003` operational indexes · `0004` model uniqueness · `0005` trip access token · `0006` workflow registry reconciliation · `0007` conversation state · `0008` pending modifications · `0009` hospitality candidates · `0010` transport candidates · `0011` booking transaction foundation · `0012` Chitragupt sessions · `0013` Chitragupt memory · `0014` Chitragupt plan draft · `0015` trip modes, nullable origin, multi-destination, progress & live replanning · **`0016` production hardening (P0/P1): `owner_profile_id` tenant isolation, outbox `lease_owner`/`lease_expires_at`, and stable `visit_id`** (zero-loss upgrade).

**Crash-Consistent Outbox Execution** ([booking_outbox.py](backend/app/services/booking_outbox.py)): `run_outbox_worker_cycle()` implements a 2-transaction claim/lease protocol — **TX A** claims row and commits lease (`lease_owner`, `lease_expires_at`) → external adapter runs **outside** any DB transaction → **TX B** finalizes outcome and commits — with automatic expired-lease recovery.

---

## API & Real-Time SSE Reference

Interactive OpenAPI documentation is served at `http://127.0.0.1:8000/docs`.

| Domain | Endpoints |
| :--- | :--- |
| **Health & Readiness** | `GET /health` · `GET /ready` |
| **50 Destinations & Parity** | `GET /api/v1/destinations` · `GET /api/v1/destinations/parity` *(per-destination `coverage_matrix` & aggregate `coverage_counts`)* · `GET /api/v1/destinations/{dest_id}` |
| **Three Planning Modes** | `POST /api/trips` (City-to-City async workflow) · `POST /api/v1/trips/within-city` · `POST /api/v1/trips/multi-destination` · `PUT /api/v1/trips/{trip_id}/destinations` *(`202 awaiting_approval` on active/booked trips)* |
| **Trip Workspace & Review** | `GET /api/trips/{trip_id}` · `/workflow` · `/itinerary` · `POST /api/trips/{trip_id}/decisions` · `/conversations/messages` · `/transport/search` · `/hotels/discover` · `/restaurants/discover` |
| **Progress & Live Replanning** | `GET / PATCH /api/v1/trips/{trip_id}/progress` · `PATCH /api/v1/trips/{trip_id}/activities/{place_id}/progress` · `POST /api/v1/trips/{trip_id}/replan/preview` · `/{request_id}/approve` *(`409` on stale `base_version`)* · `/{request_id}/reject` · `GET /api/v1/trips/{trip_id}/versions/diff` · `POST /api/v1/trips/{trip_id}/versions/{version}/restore` |
| **Catalog, Airlines & GPS** | `GET /api/v1/catalog/travel-modes` · `/hotels` · `/food` · `/food/nearby` · `POST /api/v1/catalog/hotels/nearby` · `GET /api/v1/flights/official` · `GET / POST /api/v1/trips/{trip_id}/booking-status`, `/booking-form`, `/razorpay/create-order`, `/razorpay/complete-payment` |
| **GENIE — CHITRAGUPT** | `POST /api/chitragupt/sessions` · `/sessions/{id}/thinking-level` · `/sessions/{id}/close` · `/tools/execute` · `/confirm` · `/command` · **`/command/stream` (SSE)** · `GET /api/chitragupt/brain/status` *(`tools_count: 61`, caller-scoped `learned_habits`)* · `GET /api/chitragupt/mcp/planner-tools` · `GET / POST / DELETE /api/chitragupt/memory` *(`401` without session or trip token)* |
| **Real-Time SSE Streams** | `GET /api/trips/{trip_id}/events` (`trip_planning_started`, `progress_updated`, `replanning_started`, `approval_required`, `booking_conflict_detected`, `replanning_completed`, `itinerary_version_updated`) · `POST /api/chitragupt/command/stream` |
| **Bookings & Test Suppliers** | `POST /api/trips/{trip_id}/hotelbeds/quote` · `/{proposal_id}/confirm` · `GET /vouchers` · Razorpay webhook/reconcile endpoints |

---

## Security, HITL Safety & Invariants

Workspace engineering invariants are persisted in [.agents/rules/travel_genie_invariants.md](.agents/rules/travel_genie_invariants.md):

1. **Zero Secret Exposure & Frontend `VITE_*` Hygiene**: `GEMINI_API_KEY`, `GROQ_API_KEY`, `RAZORPAY_KEY_SECRET`, `GOOGLE_MAPS_API_KEY`, and supplier secrets stay strictly server-side. Never copy backend keys into `frontend/.env.local` — Vite inlines all `VITE_*` variables into public browser JS (`frontend/dist/assets/*.js`). Leaving `VITE_GOOGLE_MAPS_BROWSER_API_KEY` empty activates the zero-key built-in SVG route map in [ItineraryMap.tsx](frontend/src/features/itinerary/components/ItineraryMap.tsx). Browser voice uses short-lived ephemeral tokens minted via `client.interactions.auth_tokens.create`.
2. **Per-Principal Tenant Isolation (`owner_profile_id`)**: Every Chitragupt memory, behavior event, past trip, and catalog ticket query is scoped to an authenticated principal or session-bound `guest:<session_id>` owner — never a shared `"default"` profile. Unauthenticated `GET /api/chitragupt/memory` returns `401`; unauthenticated `GET /api/chitragupt/brain/status` returns `learned_habits: {}`.
3. **Guest Ownership Boundary**: Per-trip `X-Trip-Access-Token` headers are returned once on creation and stored only as SHA-256 hashes.
4. **Atomic Single-Use HITL Tokens**: `approve_itinerary`, `authorize_booking`, `initiate_payment`, and `prepare_ola_ride` issue HMAC-signed single-use tokens (`403` on forged token, `409` on replay). Tokens are burned atomically in TX A *before* handler execution (`confirmation_status="consumed"`, `confirmation_token_hash=None`), staying permanently dead even on handler failure (`consumed_failed`). Emotion/urgency signals **never** authorize actions.
5. **Recursive PII Audit Redaction**: `_sanitize_args()` recurses across `dict`, `list`, and `tuple`, redacting nested passenger, identity, payment, and auth fields (`full_name`, `id_number`, `passport`, `aadhaar`, `pan`, `phone`, `email`, `dob`, `address`, `cvv`, `token`, `secret`, `otp`, `razorpay_signature`) before persisting tool audit logs.
6. **Checkpoints & Replanning Discipline**: Interactive Plan & Launch pauses one checkpoint at a time; replanning never rewrites completed days, never auto-cancels confirmed bookings, enforces `409` on stale `base_version`, and never creates duplicate trips.
7. **Ultra-Transparent Glass UI & Plain Language**: All cards and Chitragupt panels maintain `.tg-glass-card` opacity parity (`rgba(255,255,255,0.28)` with crisp `#020617` ink) and keep technical terms out of user-facing labels.

---

## Technology Stack

| Layer | Technologies & Verified Versions |
| :--- | :--- |
| **Backend API** | Python 3.12 · FastAPI `0.162.7` · Uvicorn `0.55` · Pydantic `2.14.4` · pydantic-settings |
| **Persistence** | PostgreSQL 16/17 · SQLAlchemy `2.1.9` · Psycopg 3 · Alembic `1.20.1` · pgvector `0.5.1` (catalog DB) |
| **Agentic Stack** | LangGraph `1.2.25` · `langgraph-checkpoint-postgres` `3.2` · LangChain Core `1.9.0` · AutoGen AgentChat/Core `0.7.5` · MCP `2.3.0` |
| **Voice & Multi-LLM** | `google-genai` `3.7.0` (`gemini-live-1`, Live Interactions API) · Gemini · Groq · Ollama |
| **Optimization & Routing** | OR-Tools CP-SAT `9.12.4544` · OpenRouteService · Google Routes/Geocoding/Places · SerpApi · Haversine estimates |
| **Frontend** | React 19 · TypeScript 5.7 · Vite 6 · Tailwind CSS 3 · TanStack Query 5 · React Router 7 |
| **3D, VFX & Mapping** | Three.js `0.187` · React Three Fiber 9 · Drei 10 · GSAP 3 · Framer Motion 12 · Google Maps JS API (optional) |
| **Testing** | pytest `9.2.0` · httpx · TypeScript (`tsc --noEmit`) · Vite production build |

---

## Repository Layout

```text
Travel-Genie/
├── .github/workflows/ci.yml             # CI: backend (8 suites + migrations), frontend build, hygiene/secret scan
├── .agents/rules/
│   └── travel_genie_invariants.md     # Workspace safety, glass UI & 50-city invariants
├── backend/
│   ├── alembic/versions/              # Reversible migrations 0001 -> 0016
│   ├── app/
│   │   ├── agents/                    # Discovery, AutoGen specialists & LangChain-Core tools
│   │   ├── api/                       # Core, platform (v1), catalog & Chitragupt routers
│   │   ├── core/                      # Config, logging, observability, Windows loop
│   │   ├── data/destinations.py       # Single canonical 50-destination registry
│   │   ├── db/                        # Engines, catalog_db (pgvector), models (0001-0016)
│   │   ├── llm/                       # Mock, Gemini, Groq & Ollama unified adapters
│   │   ├── providers/                 # Razorpay test-mode provider client
│   │   ├── schemas/                   # Pydantic v2 contracts (incl. planning.py & chitragupt.py)
│   │   ├── services/                  # trip_modes, trip_replanning, trip_events, optimization, booking_outbox,
│   │   │                              # chitragupt_{brain,command,live,memory,tools,screen_tools,platform_tools,emotion},
│   │   │                              # thinking_level_selector, booking/payment/reconciliation
│   │   ├── tools/                     # MCP servers (discovery + planner), Google/ORS/SerpApi/Hotelbeds
│   │   └── workflows/                 # LangGraph trip & conversation orchestration
│   ├── framework_pocs/                # Isolated MAF / CrewAI / AutoGen POCs
│   ├── framework_evaluation/          # Guarded cross-framework LLM evaluation harness
│   ├── tests/                         # 41 pytest modules (PostgreSQL-backed)
│   ├── Procfile · railway.toml        # Railway deployment config
│   └── run_dev.py
├── frontend/
│   ├── public/cities/                 # 50 destination image directories (WebP)
│   ├── src/assets/cities/             # 50 bundled local WebP hero images
│   ├── src/api/                       # Typed clients (client.ts, trips.ts, platform.ts)
│   ├── src/features/
│   │   ├── approvals/                 # 3-stage checkout, forms, Razorpay test & tickets
│   │   ├── assistant/                 # Unified conversation history view
│   │   ├── chitragupt/                # Provider, WebRTC client, screenState.ts, ultra-glass Dock & Waveform
│   │   ├── destinations/              # 3D CityVfxStage, landmark scenes, city metadata
│   │   ├── itinerary/                 # DailyItineraryPanel, ActiveTripReplanPanel, MobilityAndBookingDock, Map
│   │   └── trips/                     # PlanningModesPanel (3 modes) & 6-step TripWizard
│   ├── src/pages/                     # LandingPage, PlanTripPage, CommandCentrePage, ApprovalsPage
│   ├── src/i18n/translations.tsx      # 12 Indian language UI translations
│   ├── src/styles/tokens.css          # Crystal-glass design tokens
│   └── vercel.json                    # Vercel SPA routing config
├── docs/                              # Documentation index (docs/README.md), architecture, API,
│   ├── integrations/ola-deep-links.md # Official Ola Web/App Deep Link parameter reference
│   ├── history/first_draft.md         # Archived superseded brainstorming notes
│   └── references/                    # Concise upstream Microsoft Agent Framework summary
├── requirements.txt
└── README.md
```

---

## Environment Variables Reference

Configure private values in the Git-ignored root `.env` (see `.env.example` as template). **Never commit real keys.**

| Group | Variables |
| :--- | :--- |
| **Voice & Multi-LLM Brain** | `GEMINI_API_KEY`, `GEMINI_LIVE_MODEL` (`gemini-live-1`), `GEMINI_LIVE_VOICE`, `GEMINI_LIVE_THINKING_LEVEL`, `CHITRAGUPT_AUTO_THINKING`, `CHITRAGUPT_DEFAULT_THINKING_LEVEL`, `GROQ_API_KEY`, `OLLAMA_BASE_URL`, `LLM_PROVIDER`, `LLM_MODEL` |
| **Maps, Routes & Discovery** | `GOOGLE_MAPS_API_KEY`, `GEOCODING_PROVIDER`, `ORS_API_KEY`, `SERPAPI_API_KEY`, `ATTRACTION_PROVIDER`, `HOTEL_PROVIDER`, `RESTAURANT_PROVIDER`, `ROUTES_PROVIDER`, `TRANSPORT_PROVIDER` |
| **Databases** | `DATABASE_URL`, `DATABASE_SYNC_URL`, `DATABASE_TEST_URL`, `CHECKPOINT_DATABASE_URL`, `CATALOG_DB_HOST`, `CATALOG_DB_PORT`, `CATALOG_DB_NAME`, `CATALOG_DB_USER`, `CATALOG_DB_PASSWORD`, `CATALOG_DATABASE_URL` |
| **Payments & Suppliers** | `RAZORPAY_MODE` (`test`), `RAZORPAY_ALLOW_LIVE_MODE` (`false`), `RAZORPAY_API_KEY` / `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `HOTELBEDS_HOTEL_API_KEY`, `HOTELBEDS_HOTEL_API_SECRET` |
| **Eval Harness Only** | `GROQ_FREE_TIER_CONFIRMED`, `GEMINI_FREE_TIER_CONFIRMED` *(used by `backend/framework_evaluation/`, not core `Settings`)* |
| **Limits, Security & Observability** | `MAX_MULTI_DESTINATIONS` (default `10`), `MAX_TRIP_DURATION_DAYS`, `MAX_TRAVELLERS`, `CORS_ALLOWED_ORIGINS`, `CHITRAGUPT_GUEST_SESSION_SECRET`, `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` |
| **Frontend (`frontend/.env.local`)** | `VITE_API_BASE_URL` (optional; Vite proxies `/api` in dev), `VITE_GOOGLE_MAPS_BROWSER_API_KEY` *(optional — leave empty to use the built-in SVG route map; **never** reuse backend `GOOGLE_MAPS_API_KEY`; use a separate HTTP-referrer-restricted Maps JavaScript API key only)* |

---

## Local Development (Windows PowerShell)

### 1. Prerequisites
- Python **3.12** · PostgreSQL **16 or 17** · Node.js LTS & npm

### 2. Backend Setup, Migrations & Run

```powershell
Set-Location D:\Travel-Genie
if (-not (Test-Path .\backend\.venv\Scripts\python.exe)) {
  py -3.12 -m venv .\backend\.venv
}
& .\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\backend\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

# One-time PostgreSQL database creation (adjust credentials as needed)
createdb -U postgres travel_genie

# Apply Alembic migrations (0001 -> 0016) and start FastAPI (Windows SelectorEventLoop)
Set-Location D:\Travel-Genie\backend
& .\.venv\Scripts\python.exe -m alembic upgrade head
& .\.venv\Scripts\python.exe run_dev.py
```

API runs at `http://127.0.0.1:8000` (`GET /health`, `GET /ready`, `GET /docs`).

### 3. Frontend Setup & Run

In a second PowerShell terminal:

```powershell
Set-Location D:\Travel-Genie\frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api`, `/health`, and `/ready` to port `8000`.

---

## Testing & Verification Status

### Commands

```powershell
# Targeted Platform Upgrade, Screen Awareness, P0/P1 Hardening & CHITRAGUPT suites
Set-Location D:\Travel-Genie\backend
& .\.venv\Scripts\python.exe -m pytest tests/test_production_hardening_p0_p1.py tests/test_chitragupt_screen_control.py tests/test_platform_upgrade.py tests/test_connected_os_and_brain.py tests/test_voice_checkpoints.py tests/test_thinking_level_selector.py tests/test_chitragupt.py tests/test_razorpay_payments.py -vv --tb=short

# Full backend suite (uses separate travel_genie_test DB)
& .\.venv\Scripts\python.exe -m pytest tests -q

# Frontend typecheck & production build
Set-Location D:\Travel-Genie\frontend
npm run typecheck; if ($LASTEXITCODE -eq 0) { npm run build }
```

**GitHub Actions CI** ([.github/workflows/ci.yml](.github/workflows/ci.yml)): Runs 3 jobs on `main`, `chore/**`, and pull requests — **Backend Tests & Migrations** (PostgreSQL 16 service, `alembic upgrade head`, production fail-fast secret validation, 8 offline pytest suites including `test_chitragupt_screen_control.py` and `test_production_hardening_p0_p1.py`), **Frontend Typecheck & Production Build**, and **Repository Hygiene, Links & Secret Scan**.

### Latest Verified Results

| Check | Result | Notes |
| :--- | :---: | :--- |
| `test_production_hardening_p0_p1.py` | **11/11 PASSED** | All 11 P0 & P1 fixes: two-user isolation, destination-aware replanning, `202` approval gate, `409` stale version, `visit_id` diffing, recursive PII redaction, atomic HITL token burn, 2-TX outbox leases, budget ledger, route provenance + `optimize_for`, per-destination `coverage_matrix`. |
| `test_booking_foundation.py` | **5/5 PASSED** | Booking proposals, authorization records, idempotency, state transitions. |
| `test_chitragupt_screen_control.py` | **6/6 PASSED** | PII-redacted `LiveScreenState`, all 7 universal screen-control tools, `ui_verified` ACK contract, HITL blocklist. |
| `test_optimization.py` | **21/21 PASSED** | OR-Tools CP-SAT scheduling, feasibility & `optimize_for` objective modes. |
| `test_api.py` | **19/19 PASSED** | Core FastAPI REST contracts, validation & error envelopes. |
| `test_platform_upgrade.py` | **5/5 PASSED** | 50-dest parity, Within-City zero legs, Multi-City `N-1 → N` edit/reorder, Live Replan + diff/restore, LangChain-Core & Chitragupt tools. |
| `test_chitragupt.py` | **7/7 PASSED** | Guest session, HITL gate, emotion analyzer, token-scoped memory CRUD & cosine recall, multi-step commands, autonomous Shimla→Amritsar & Jaipur→Udaipur SSE. |
| `test_connected_os_and_brain.py` | **6/6 PASSED** | Secret-free brain status, Gemini→Groq→Ollama failover, Ola HITL (`403`/`200`/`409` replay), route insights, day focus, world knowledge, caller-scoped habit learning. |
| `test_voice_checkpoints.py` | **4/4 PASSED** | MCP manifest, interactive Pune→Hyderabad checkpoints, Hinglish + emotion cues, 50-city expansion compatibility. |
| `test_thinking_level_selector.py` | **14/14 PASSED** | `minimal` / `low` / `medium` / `high` classification, session reuse, context preservation, HITL enforcement. |
| Alembic `0016` Migration | **VERIFIED** | Round-trip `0015 → 0016 → 0015 → 0016` on `travel_genie_test`; dev DB upgraded to `0016 (head)`. |
| Frontend `typecheck && build` | **0 Errors** | `2,148` modules (`20.73s`); verified **`dist_AIza_count: 0`** and **`dist_contains_backend_key: False`**. |
| Live `:8000` Checks | **Verified** | Unauth `/api/chitragupt/memory` → **`401`**, unauth `/brain/status` → `learned_habits: {}`, `tools_count: 61`, `/api/v1/destinations/parity` → `50` destinations (`attractions_live: 30 / curated: 20`, `hotels_catalog: 50`, `routing_live: 41 / estimated: 9`, `transport_catalog: 35 / estimated: 15`). |
| Live Chrome E2E | **PASS** | `http://127.0.0.1:5173/` → **0 console errors, 0 React errors, 0 warnings, 70/70 requests OK**; Chitragupt dock expanded and replied cleanly via `POST /api/chitragupt/command/stream` (`200`, `engine: "gemini_agentic"`). |

---

## Deployment (Railway + Vercel)

- **Backend (Railway)**: Configured via [backend/railway.toml](backend/railway.toml) and [backend/Procfile](backend/Procfile). Provision PostgreSQL (and catalog DB if desired), set backend env vars from the table above, run `alembic upgrade head` on release, and verify `CORS_ALLOWED_ORIGINS` includes your Vercel domain.
- **Frontend (Vercel)**: Configured via [frontend/vercel.json](frontend/vercel.json) (SPA fallback routing). Set `VITE_API_BASE_URL` to your Railway backend URL and optionally `VITE_GOOGLE_MAPS_BROWSER_API_KEY` (origin-restricted).

---

## Known Limitations & Documentation Index

### Current Limitations
- **Google Maps Billing & Browser Key**: Leaving `VITE_GOOGLE_MAPS_BROWSER_API_KEY` empty automatically renders the built-in interactive SVG route map with zero exposed browser keys or billing popups. Enabling live browser Google Maps tiles requires billing enabled and a **separate** HTTP-referrer-restricted Maps JavaScript API key (never reuse backend `GOOGLE_MAPS_API_KEY`).
- **Local PostGIS**: Local PostgreSQL runs `plpgsql` only (no PostGIS extension installed). Geographic boundaries and proximity use canonical WGS84 coordinates, Haversine estimates, and live **ORS** routing.
- **External Discovery Rate Limits**: `hotels/discover` and `restaurants/discover` occasionally return HTTP `502 provider_rate_limited`; the curated catalog endpoints (`/api/v1/catalog/*`) continue serving `200 OK`.
- **Destination Visuals**: All **50 / 50** canonical destinations now have bundled local WebP hero photos (`frontend/src/assets/cities/*/hero.webp`) and image directories (`frontend/public/cities/*/`).
- **Non-Production Booking**: Razorpay runs in **test mode** and supplier integrations are not live commercial bookings.

### Further Documentation
- [Master documentation index](docs/README.md)
- [Backend setup, API contracts & operational recovery](backend/README.md)
- [Ola deep links integration reference](docs/integrations/ola-deep-links.md)
- [Architecture & design decisions](docs/ARCHITECTURE-DECISIONS.md)
- [Database design](docs/DATABASE-DESIGN.md)
- [Frontend architecture](docs/frontend-architecture.md)
- [Conversational orchestration](docs/conversational-orchestration.md)
- [Booking transaction architecture](docs/booking-transaction-architecture.md)
- [Booking provider readiness matrix](docs/booking-provider-readiness-matrix.md)
- [Real-LLM evaluation status & controls](docs/REAL-LLM-EVALUATION.md)
- [Framework comparison](docs/FRAMEWORK-EVALUATION.md)
- [Workspace invariants](.agents/rules/travel_genie_invariants.md)
