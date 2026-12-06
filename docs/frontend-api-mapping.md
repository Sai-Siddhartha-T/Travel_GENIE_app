# Travel-Genie Frontend-to-Backend API Mapping

All trip-scoped endpoints require `X-Trip-Access-Token: <access_token>` (or `Authorization: Bearer <access_token>`). Errors return `ErrorBody` (`{ code, message, details, request_id }`).

## 1. Existing Endpoints

| Endpoint | Method | Request Schema | Response Schema | Auth | Error Responses | Frontend Consumer | Backing Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `/api/trips` | `POST` | `TripCreateRequest` (`origin`, `destination`, `departure_date`, `return_date`, `travellers`, `interests`, `budget`, `currency`, optional `hotel`, `travel_mode`, `cost_inputs`) | `TripCreateResponse` (`202 Accepted`, includes one-time `access_token`, `trip_id`, `workflow_id`, `proposal`) | None | `422` validation, `400` India-only/constraints | `TripForm.tsx` | **Mock-backed** by default (`ATTRACTION_PROVIDER=mock`, `ROUTES_PROVIDER=mock` in tests; **Live-capable** when configured) |
| `/api/trips/{trip_id}` | `GET` | Path: `trip_id: UUID` | `TripResponse` (trip metadata + embedded `WorkflowSummary`) | `X-Trip-Access-Token` | `401`/`403` invalid/missing token, `404` not found | `TripPage.tsx` | **Live** (PostgreSQL + LangGraph checkpoint) |
| `/api/trips/{trip_id}/workflow` | `GET` | Path: `trip_id: UUID` | `WorkflowSummary` (`workflow_status`, `approval_status`, `itinerary_version`, `content_hash`, `proposal`, `interrupted`, `next_nodes`) | `X-Trip-Access-Token` | `401`/`403`, `404` | `WorkflowStatus.tsx` | **Live** (PostgreSQL + LangGraph checkpoint) |
| `/api/trips/{trip_id}/itinerary` | `GET` | Path: `trip_id: UUID` | `ItineraryResponse` (`current_version`, `content_hash`, `proposal`, `versions[]`) | `X-Trip-Access-Token` | `401`/`403`, `404` | `ItineraryView.tsx`, `BudgetPanel.tsx` | **Live** (PostgreSQL `itinerary_versions`) |
| `/api/trips/{trip_id}/decision` | `POST` | `DecisionRequest` (`itinerary_version`, `content_hash`, `decision`: `approve\|reject\|modify`, `feedback`) | `DecisionResponse` (`workflow_status`, `approval_status`, `itinerary_version`, `resume_status`) | `X-Trip-Access-Token` | `401`/`403`, `404`, `409` stale version/hash, `422` missing feedback | `HitlReviewBar.tsx` | **Live** (PostgreSQL + LangGraph HITL resume) |
| `/health` | `GET` | None | `HealthResponse` (`{ status: "ok" }`) | None | `500` | App startup / status | **Live** |
| `/ready` | `GET` | None | `ReadyResponse` (`{ status: "ready", database, checkpointer }`) | None | `503` DB/checkpointer down | App startup / status | **Live** |

## 2. Missing Backend Contracts (Unavailable for Direct Frontend Calls)
- **Attraction Search / Details REST API:** `search_attractions` and `get_attraction_details` are currently exposed only via MCP (`attraction_server.py`), not as FastAPI HTTP endpoints.
- **Standalone Route / Optimization REST API:** `compute_route_matrix` and `optimize_itinerary` are invoked inside LangGraph, not via standalone REST endpoints.
- **Provider Readiness Endpoint:** `provider_readiness()` exists in `backend/app/core/config.py` but is not exposed over HTTP.
- **Trip Listing / Deletion:** No `GET /api/trips` or `DELETE /api/trips/{trip_id}` endpoint exists.
- **CORS Middleware:** Must be verified/configured in `backend/app/main.py` for local Vite dev server (`http://localhost:5173`) or proxied via `vite.config.ts`.
