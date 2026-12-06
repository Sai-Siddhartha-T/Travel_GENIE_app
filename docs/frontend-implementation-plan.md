# Travel-Genie Frontend Implementation Plan

## 1. Integration Risks
1. **CORS / Dev Proxy:** Vite (`localhost:5173`) calling FastAPI (`localhost:8000`) will be blocked by CORS unless `vite.config.ts` proxies `/api`, `/health`, and `/ready` to `http://127.0.0.1:8000` (recommended for local dev without touching backend auth).
2. **Access Token Loss on Reload:** `POST /api/trips` returns `access_token` once. If not persisted immediately to `sessionStorage`, page reloads cannot fetch `/api/trips/{trip_id}`.
3. **Stale `content_hash` on HITL:** Submitting `approve`/`reject`/`modify` with an outdated `itinerary_version` or `content_hash` returns `409 Conflict`; the UI must refresh `ItineraryResponse` before re-enabling actions.
4. **Mock vs. Live Provenance:** The UI must not present `is_mock_data: true` or `opening_hours_status: "not_verified"` as verified live data.

## 2. Recommended Implementation Sequence
1. **Scaffold Vite + React + TypeScript + Tailwind CSS** in `frontend/` with `/api` proxy in `vite.config.ts`.
2. **Implement Typed API Client & Schemas** (`src/types/api.ts`, `src/api/client.ts`, `src/api/trips.ts`) with `X-Trip-Access-Token` handling and `ErrorBody` parsing.
3. **Build Trip Creation Flow (`TripForm.tsx`, `HomePage.tsx`):** India-only destination/origin, dates, travellers, budget, interests, travel mode, and optional `HotelOrigin` coordinates.
4. **Build Trip Workspace (`TripPage.tsx`, `WorkflowStatus.tsx`, `ItineraryView.tsx`, `BudgetPanel.tsx`):** Render day-by-day visits, travel legs, provenance badges, optimization warnings, and budget confidence.
5. **Build HITL Review Controls (`HitlReviewBar.tsx`):** Bind `approve`, `reject`, and `modify` (with required feedback) to `itinerary_version` and `content_hash`, displaying version history.
6. **Verify End-to-End:** Run `npm run build` / `tsc --noEmit` and verify against the running FastAPI backend.
