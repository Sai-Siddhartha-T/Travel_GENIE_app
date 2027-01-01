# Feature Verification Matrix (`reports/FEATURE-VERIFICATION-MATRIX.md`)

**Baseline:** `main` @ `edaa387d` + 3 POC test files · **Audited:** `2027-01-01`
Statuses: `PASS` · `PARTIAL` · `FAIL` · `BLOCKED` · `NOT RUN` · `NOT IMPLEMENTED`

| # | Feature | UI | Backend | Database | AI / Tool Dependency | Tests / Real E2E Evidence | Status |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| 1 | **50 Indian Destinations Registry** | `LandingPage`, `cities.ts` | `GET /api/v1/destinations` | In-code registry | — | Live `:8000` (`200`, `50` items) + Chrome drawer `50` | **PASS** |
| 2 | **Per-Destination Parity Matrix** | Diagnostics API | `GET /api/v1/destinations/parity` | Registry + env flags | — | Live `:8000` (`200`, `12.86 ms`) | **PASS** |
| 3 | **Explore One City (Within-City Mode)** | `LandingPage`, `PlanningModesPanel` | `POST /api/v1/trips/within-city` | `trips`, `trip_destinations`, `*_progress` | OR-Tools | Pytest (`420/421`) + Chrome toggle | **PASS** |
| 4 | **Multi-City Trip (`N-1 → N`)** | `LandingPage`, `PlanningModesPanel` | `POST /trips/multi-destination`, `PUT /destinations` | `trip_destinations`, `itinerary_versions` | OR-Tools | Pytest + Chrome add/remove; reorder added `edaa387d` (awaiting Chrome re-capture) | **PARTIAL** |
| 5 | **City-to-City Planning (6-Step Wizard)** | `LandingPage` → `/plan` | `POST /api/trips`, LangGraph | `trips`, `workflow_registry`, checkpoints | LangGraph + AutoGen | Chrome Steps 1–6 (0 refresh, AI Auto-Fill 12 stops) | **PASS** |
| 6 | **Browse 50 Cities Drawer + Filters** | `LandingPage` drawer | Client filter | — | — | Chrome search (`Jaipur`) & tag (`Beaches`→11); scroll/contrast fixed `edaa387d` (awaiting re-capture) | **PARTIAL** |
| 7 | **OR-Tools CP-SAT Optimizer** | `PlanTripPage`, `DailyItineraryPanel` | `optimization.py` | `planned_visits` | `ortools 9.12.4544` | `test_optimization.py` + 12 independent checks (`"fastest"` no-op noted) | **PASS** |
| 8 | **Live Trip Progress & Replanning (Mode C)** | `ActiveTripReplanPanel` | `/progress`, `/replan/preview`, `/approve` (`409`), `/diff` | `trip_progress`, `activity_progress` (`visit_id`) | OR-Tools | Pytest (`420/421`) | **PASS** |
| 9 | **SSE Real-Time Trip Events** | `CommandCentrePage` | `GET /api/trips/{id}/events` | In-memory queues | — | Pytest (`420/421`) | **PASS** |
| 10 | **Catalog Travel Modes, Hotels & Food** | `TripWizard`, `MobilityAndBookingDock` | `/api/v1/catalog/*` | `travel_genie_catalog` | — | Live `:8000` (`200`); Hyderabad hotels **`8/8` unique** post-`edaa387d` | **PASS** |
| 11 | **Built-In SVG Route Map (Zero-Key)** | `ItineraryMap.tsx` | Local polylines | — | — | Build `dist_AIza_count: 0`, renders without Google key | **PASS** |
| 12 | **Google Maps JS / Geocoding** | `ItineraryMap.tsx` (opt.) | `google_geocoding.py` (`P1-7` fixed) | — | Google Cloud | **`REQUEST_DENIED` (GCP billing disabled)** | **BLOCKED** |
| 13 | **OpenRouteService Live Routing** | `Route Planner` | `openrouteservice.py` | — | ORS API | Live **`200 OK` (`9279 m`, `515.4 s`, `1,778 ms`)** | **PASS** |
| 14 | **SerpApi Live Discovery / World Search** | `MobilityAndBookingDock`, brain | `serpapi_places.py` | — | SerpApi | **`0 / 250` Free Plan exhausted** (`429` fallback OK; key leak fixed) | **BLOCKED** |
| 15 | **Hotelbeds Sandbox Integration** | `ApprovalsPage` / API | `hotelbeds.py`, `hotelbeds_checkout.py` | `booking_*` | Hotelbeds API | Status `200 OK {"status":"OK"}`; live checkout not run | **PARTIAL** |
| 16 | **Razorpay Test-Mode Payments** | `BookingExecutionSection.tsx` | `razorpay_payments.py` | `payment_attempts`, `refund_records` | Razorpay | **`HTTP 400 Access Denied`** | **BLOCKED** |
| 17 | **Booking Foundation & 2-TX Outbox** | `ApprovalsPage` | `booking_foundation.py`, `booking_outbox.py` | `booking_*` (`lease_*`) | — | Pytest (`420/421`) | **PASS** |
| 18 | **CHITRAGUPT Dock & Text/SSE** | `ChitraguptDock.tsx` | `POST /api/chitragupt/command/stream` | `chitragupt_sessions` | Gemini/Groq/Ollama | Live Chrome SSE (`200`, `11,711 ms`) | **PASS** |
| 19 | **CHITRAGUPT Screen Awareness (61 Tools)** | `screenState.ts` | `chitragupt_screen_tools.py` | `chitragupt_sessions` | 61 tools | Live Chrome Step 6 readout + pytest | **PASS** |
| 20 | **CHITRAGUPT Voice (`gemini-live-1`)** | `ChitraguptDock` | `chitragupt_live.py` | `chitragupt_sessions` | `gemini-live-1` | Model listed `True`; live browser mic audio **NOT RUN** | **PARTIAL** |
| 21 | **CHITRAGUPT Memory & Tenant Isolation** | `ChitraguptDock`, `Assistant` | `/api/chitragupt/memory` | `chitragupt_user_memories` | 24-dim hash | Live unauth `401` + 2-user isolation pytest | **PASS** |
| 22 | **HITL Single-Use Confirmation Gate** | Confirmation card | `POST /api/chitragupt/confirm` | `chitragupt_tool_audit_logs` | 4 confirm tools | Pytest + `P1-2` fixed; local `.env` lacks dedicated secret | **PARTIAL** |
| 23 | **Unified Multi-LLM Brain Failover** | `ChitraguptDock` | `llm/registry.py`, `chitragupt_brain.py` | — | Gemini/Groq/Ollama | **`edaa387d` fixed!** Live `resolve('groq')` → `'Mumbai'` | **PASS** |
| 24 | **Automatic Thinking-Level Orchestration** | Compact badge | `thinking_level_selector.py` | `chitragupt_sessions` | — | Pytest + live Chrome SSE (`medium`) | **PASS** |
| 25 | **Ola Cab Deep-Link Booking (HITL)** | `MobilityAndBookingDock` | `prepare_ola_ride` | Audit log | Deep link | Pytest HITL gate PASS | **PASS** |
| 26 | **Standalone MCP App (`mcp_app/`)** | `ui://travel-genie/companion.html` | `mcp_app/server.py` | Registry | `3` tools | Direct check PASS (`238,060 B` HTML) | **PASS** |
| 27 | **Cross-Framework Eval Harness** | CLI | `framework_evaluation/` | SQLite | 3 frameworks | **`34/34` offline pass** (`edaa387d`); live benchmark **NOT RUN** | **PARTIAL** |
| 28 | **Framework POCs (MAF/CrewAI/AutoGen)** | CLI | `framework_pocs/*` | Local DB/JSON | Offline MCP | **`6/6`, `9/9`, `10/10` pass** post-fix (39 CrewAI depr. warnings) | **PARTIAL** |
| 29 | **12-Language Localization + Urdu RTL** | Header select | `translations.tsx` | `localStorage` | — | Dropdown works; full 12-lang parity untested | **PARTIAL** |
| 30 | **Responsive Mobile Layout (`390×844`)** | All pages | Tailwind | — | — | Padding patched `edaa387d`; awaiting Chrome re-capture | **PARTIAL** |
| 31 | **Dual PG + Alembic `0016` Migrations** | — | `alembic/versions/*` | PG `17.3` | — | `0016 (head)`; **`pgvector` & `postgis` absent** | **PARTIAL** |
| 32 | **User Auth / Login / RBAC** | None | Guest tokens only | `users` | — | Guest isolation works; no login/RBAC | **NOT IMPLEMENTED** |
| 33 | **Admin Dashboard / Notifications / Redis** | None | None | None | None | Absent in repo | **NOT IMPLEMENTED** |
| 34 | **Docker / Compose** | — | — | — | — | Zero `Dockerfile` / `docker-compose.yml` | **NOT IMPLEMENTED** |
| 35 | **Frontend Unit Tests / ESLint** | — | `frontend/package.json` | — | — | No `test`/`lint` scripts | **NOT IMPLEMENTED** |
| 36 | **Pending Modification Recovery** | `Assistant` / `Approvals` | `pending_modifications.py`, `routes.py` | `pending_modifications` | — | **`P1-8` fixed (`edaa387d`)**: `13/13` passing | **PASS** |

## Summary Rollup (`36` Discovered Features / Capabilities = `32` Implemented + `4` Absent)
- **`PASS`:** **`19`** (`52.8%` of 36 · **`59.4%` of 32 implemented**)
- **`PARTIAL`:** **`10`** (`27.8%` of 36)
- **`FAIL`:** **`0`** runtime feature failures *(note: `1` stale test assertion `tests/test_ollama_provider.py:317`)*
- **`BLOCKED`:** **`3`** (`8.3%` of 36 — rows #12, #14, #16)
- **`NOT IMPLEMENTED`:** **`4`** (`11.1%` of 36 — rows #32–#35)
- **Verified (PASS or PARTIAL) of 32 implemented:** **`29 / 32` (`90.6%`)** · **Total rows:** `19 + 10 + 0 + 3 + 4 = 36`.
