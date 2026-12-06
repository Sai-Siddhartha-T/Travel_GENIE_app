# Travel-Genie Frontend Architecture

## 1. Current Frontend Status
- `frontend/` is a React + TypeScript + Vite application with a live trip-planning UI.
- All trip planning, optimization, and HITL state is owned by the FastAPI + LangGraph + PostgreSQL backend.
- The destination registry contains 20 Indian cities and their licensed hero-photo provenance.
- Selected city pairs compose side-by-side photographic backgrounds and lazy-loaded procedural 3D landmark scenes.

## 2. Core Architectural Principles
1. **Single Source of Truth:** The frontend never duplicates LangGraph workflow state, OR-Tools scheduling logic, or PostgreSQL persistence. It renders backend `WorkflowSummary`, `ItineraryProposal`, `BudgetBreakdown`, and `OptimizationResult` payloads directly.
2. **Guest Access Token Security:** `POST /api/trips` returns a one-time `access_token` (only its SHA-256 hash is stored in PostgreSQL). The frontend stores `{ trip_id, access_token }` in `sessionStorage` (keyed by `trip_id`) and sends `X-Trip-Access-Token` on all trip-scoped requests.
3. **Explicit Provenance & Uncertainty:** UI components must visibly distinguish `verified_provider`, `user_provided`, `estimated`, `mock_fixture`, and `unknown` data (e.g., unverified opening hours, unknown admission costs, excluded hotel transfers).
4. **HITL Version & Hash Binding:** Approval, rejection, and modification actions must submit the exact `itinerary_version` and `content_hash` from the latest `WorkflowSummary` / `ItineraryResponse`.

## 3. Technology Stack
- **Framework:** React 19 with TypeScript (Vite)
- **Styling:** Tailwind CSS
- **Motion and scenes:** Framer Motion for UI transitions, React Three Fiber/Three.js for landmark scenes, and GSAP for scene entrance and idle motion.
- **City geography:** Google Maps is optionally rendered for itinerary visits when its browser key is configured; an SVG coordinate map remains the fallback.
- **Data Fetching:** Typed `fetch` API client with TanStack Query (or lightweight polling hook for `202 Accepted` / `workflow_status` transitions)
- **Routing:** React Router (`/` Trip Builder, `/trips/:tripId` Workspace & HITL Review)

## 4. City assets and 3D scenes
`frontend/src/features/destinations/data/cities.ts` is the city configuration registry. Each record defines its hero asset path, city and state, accent color, visual theme, landmark names and scene style, attraction categories, and regional languages. `cityScenes.ts` resolves image modules and attribution metadata from `frontend/src/assets/cities/provenance.json`.

The landing page renders both selected cities from that registry. Existing licensed photographs provide the photographic backdrop; landmark foregrounds are original procedural Three.js geometry selected by each city's landmark style. These are stylized 3D interpretations, not surveyed or photogrammetric replicas. Reduced-motion preferences and unavailable WebGL use the gradient fallback.

## 5. Proposed Frontend Folder Structure
```text
frontend/
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
├── tailwind.config.js
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── api/
    │   ├── client.ts          # Base fetch wrapper, X-Trip-Access-Token injection, ErrorBody parsing
    │   └── trips.ts           # Typed hooks/functions for /api/trips/*, /health, /ready
    ├── types/
    │   └── api.ts             # TypeScript interfaces mirroring backend Pydantic schemas
    ├── components/
    │   ├── TripForm.tsx       # Origin, destination, dates, travellers, budget, optional HotelOrigin
    │   ├── WorkflowStatus.tsx # Lifecycle stepper & polling indicator
    │   ├── ItineraryView.tsx  # Day-by-day schedule, travel legs, opening-hour & provenance badges
    │   ├── BudgetPanel.tsx    # Confirmed/estimated/unknown breakdown & warnings
    │   └── HitlReviewBar.tsx  # Approve / Reject / Modify controls bound to version + content_hash
    └── pages/
        ├── HomePage.tsx       # Trip creation & city transition hero
        └── TripPage.tsx       # Live trip workspace & HITL review
```
