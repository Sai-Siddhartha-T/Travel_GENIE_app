# Travel-Genie

Travel-Genie is a full-stack India-focused trip-planning application. It combines a React travel workspace with a PostgreSQL-backed FastAPI service. The backend builds and validates itineraries, persists workflow and approval state, and exposes travel discovery, conversation, transport, hospitality, and booking-foundation APIs.

The primary runtime architecture is **LangGraph with a bounded AutoGen AgentChat research subsystem**. Microsoft Agent Framework and CrewAI are also present as independent proof-of-concept implementations and as adapters in an optional evaluation harness; they are not all part of the production API runtime.

## What is implemented

### Trip planning and durable workflow

- Validates domestic India trip requirements and INR budgets.
- Runs an authoritative LangGraph workflow through requirements validation, attraction research, route retrieval, itinerary planning, feasibility validation, human review, and finalization.
- Uses PostgreSQL both as the application database and as the LangGraph checkpoint backend. A workflow registry, decision outbox/reconciliation, immutable itinerary versions, and content hashes support restart recovery and safe human review.
- Uses OR-Tools CP-SAT for itinerary scheduling and optimization, including visit duration, route time, opening windows, and budget/provenance constraints.
- Exposes workflow, itinerary, review, conversation, transport, hospitality, booking, and readiness APIs. See [backend/README.md](backend/README.md) for the API overview and request contracts.

### Travel data and conversation

- Uses a shared MCP attraction tool contract and Pydantic schemas. AutoGen runs as a bounded subsystem for attraction research; LangGraph retains ownership of workflow state, scheduling, and approvals.
- Includes provider adapters for mock data, Google Places/Geocoding/Routes, OpenRouteService, SerpAPI, and transport discovery. Provider availability depends on configuration and credentials.
- Tracks provenance and uncertainty for attraction details, opening hours, and costs. Mock and estimated information is not treated as verified provider data.
- Persists trip conversations and supports structured itinerary changes, proposal review, confirmation, and cancellation.
- Provides hotel and restaurant candidate discovery and transport/flight search. These features are discovery/planning flows; check provider readiness before treating results as live inventory.

### Booking and payments

- Implements booking proposals, explicit authorizations, state transitions, idempotency, audit/outbox records, webhook ingestion, and reconciliation boundaries.
- Includes Razorpay checkout/payment/refund flows configured for test mode by default.
- **This is not a production travel-booking integration.** Live supplier access, commercial partner onboarding, and production payment configuration are separate requirements. See [booking-provider-readiness-matrix.md](docs/booking-provider-readiness-matrix.md).

### Web interface and city library

- React, TypeScript, Tailwind CSS, React Router, and TanStack Query power the trip-planning and review workspace.
- Pages include city discovery, trip planning, the trip command centre, and approvals.
- A data-driven registry describes **20 cities** (the original requested list contains 20, not 18), including city/state, hero image, landmarks, theme, categories, language options, and landmark scene style.
- Framer Motion handles interface transitions. React Three Fiber/Three.js renders procedural landmark scenes, and GSAP coordinates scene and card transitions. City scenes combine both selected cities and adapt the camera, skyline, lighting, and atmosphere to the city configuration.
- The command centre can cycle through four famous-place image cards per city. The itinerary map uses Google Maps when a browser key is configured and falls back to an SVG coordinate map; device GPS is optional.
- UI translations are provided for English, Hindi, Telugu, Tamil, Odia, Kannada, Marathi, Malayalam, Bengali, Urdu, Bhojpuri, and Konkani.

#### City image and 3D asset notes

- City hero photographs are stored under `frontend/src/assets/cities/`; source, artist, and license details are recorded in [provenance.json](frontend/src/assets/cities/provenance.json).
- The four place-card photographs per city are under `frontend/public/cities/`. Their individual provenance is not recorded alongside those files; verify image rights and attribution before redistributing them.
- Landmark meshes are original procedural interpretations, not photogrammetric or surveyed replicas. They are intended as visual scenes, not as architectural models for measurement.

## Technology stack

| Area | Technologies |
|---|---|
| Backend runtime | Python 3.12, FastAPI 0.162, Uvicorn 0.55 |
| API schemas/configuration | Pydantic 2.14, pydantic-settings |
| Persistence/migrations | PostgreSQL 16/17, SQLAlchemy 2.1, Psycopg 3, Alembic 1.20 |
| Workflow orchestration | LangGraph 1.2, `langgraph-checkpoint-postgres` 3.2, LangChain Core 1.9 |
| Bounded agent subsystem | AutoGen AgentChat/Core/Extensions 0.7.5 |
| Tool protocol | MCP 2.3 |
| Scheduling | OR-Tools CP-SAT 9.12 |
| Backend testing | pytest 9.2, httpx |
| Frontend | React 19, TypeScript 5.7, Vite 6, Tailwind CSS 3 |
| Frontend data/routing | TanStack Query 5, React Router 7 |
| Frontend motion/3D | Framer Motion 12, Three.js 0.187, React Three Fiber 9, Drei 10, GSAP 3 |
| Mapping | Google Maps JavaScript API (optional); SVG coordinate fallback |

Dependency versions are declared in [requirements.txt](requirements.txt) and [frontend/package.json](frontend/package.json). The frontend lockfile is [frontend/package-lock.json](frontend/package-lock.json).

## Repository layout

```text
backend/
  app/
    api/                 FastAPI routes, request middleware, error contracts
    agents/              Discovery and specialist agent interfaces
    core/                Settings, logging, observability, Windows event loop
    db/                  SQLAlchemy models, engines, health, locks
    llm/                 Mock, Gemini, Groq, and Ollama provider adapters
    schemas/              Shared Pydantic API/domain contracts
    services/             Itinerary, optimization, budget, conversation,
                         hospitality, transport, booking, and HITL logic
    tools/                MCP server and external/mock provider adapters
    workflows/            LangGraph trip and conversation workflows
  alembic/versions/       Database migrations (0001–0011)
  tests/                  PostgreSQL-backed backend tests
  framework_pocs/         Isolated Microsoft Agent Framework, CrewAI,
                         and AutoGen deterministic POCs
  framework_evaluation/   Cross-framework/provider evaluation harness
frontend/
  src/api/                Typed API client
  src/features/           Destination, trip, itinerary, and assistant features
  src/pages/              Landing, planning, command-centre, approvals pages
  src/assets/cities/      Hero photography and provenance metadata
  public/cities/          Per-city famous-place images
docs/                     API, architecture, evaluation, and readiness documents
```

## Local development (Windows PowerShell)

### Prerequisites

- Python 3.12
- PostgreSQL 16 or 17
- Node.js LTS and npm

### Install Python dependencies

From the repository root. The conditional avoids recreating an existing virtual environment:

```powershell
Set-Location D:\Travel-Genie
if (-not (Test-Path .\backend\.venv\Scripts\python.exe)) {
  py -3.12 -m venv .\backend\.venv
}
& .\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\backend\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Keep `.env` private and do not overwrite an existing one. The application reads configuration from environment variables and the root `.env`. For a fully local run, set `ROUTES_PROVIDER=mock` in `.env`; the Python settings otherwise default routes to OpenRouteService. Keep `ATTRACTION_PROVIDER=mock` and `LLM_PROVIDER=mock` unless you intentionally configure external providers. The copied example contains a later `ROUTES_PROVIDER=ors` entry, so remove or change that entry as well.

Create the development database once, using credentials matching your local PostgreSQL setup:

```powershell
createdb -U postgres travel_genie
```

The test suite uses a **separate** `travel_genie_test` database and recreates its `public` schema. Never point the test database setting at a database containing data you need.

Apply migrations and run the backend:

```powershell
Set-Location D:\Travel-Genie\backend
& .\.venv\Scripts\python.exe -m alembic upgrade head
& .\.venv\Scripts\python.exe run_dev.py
```

`run_dev.py` selects the Windows event loop required by Psycopg's async driver. The API is available at `http://127.0.0.1:8000`; interactive API documentation is at `/docs`, liveness at `/health`, and dependency readiness at `/ready`.

### Install and run the frontend

In a second PowerShell terminal:

```powershell
Set-Location D:\Travel-Genie\frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api`, `/health`, and `/ready` to the backend on port 8000.

Google Maps is optional. The map uses an SVG fallback if there is no browser key. To enable the Google map, configure `VITE_GOOGLE_MAPS_BROWSER_API_KEY` in the ignored `frontend/.env.local` file and restrict the key to the intended browser origins and API. Google Maps usage may have billing implications.

## Tests and checks

Backend tests use PostgreSQL and deterministic mock providers. From `backend`:

```powershell
& .\.venv\Scripts\python.exe -m pytest tests -q
```

The test fixture recreates the test database schema and applies the Alembic migrations. Tests are designed not to call live LLM, booking, or payment services. Frontend checks:

```powershell
Set-Location D:\Travel-Genie\frontend
npm run typecheck
npm run build
```

Framework POCs have separate environments and test suites; follow the README in each `backend/framework_pocs/<framework>/` directory. Do not install their dependencies into the backend virtual environment.

## Framework POCs and LLM evaluation

- The deterministic POCs demonstrate Microsoft Agent Framework, CrewAI, and AutoGen workflows with local MCP attraction discovery and explicit human review. They are kept independent of the main LangGraph service.
- `backend/framework_evaluation/` compares the three adapters against one selected provider at a time. It supports Ollama locally and guarded Gemini/Groq configurations, with request limits, dry-run mode, durable results, fallback tracking, and review-boundary recovery.
- The evaluation harness requires explicit free-tier confirmation before cloud inference. It does not infer that an account is free merely because an API key works.
- The latest evaluation documentation reports **no live model inference recorded**. Mocked tests and deterministic POC results are not live-model results. Read [framework evaluation instructions](backend/framework_evaluation/README.md) and [evaluation status/limitations](docs/REAL-LLM-EVALUATION.md) before running it.

## Configuration and security notes

- `.env`, `.env.local`, and `frontend/.env.local` are Git-ignored. Never commit API keys, access tokens, or payment secrets.
- The main app defaults LLM inference and most discovery providers to mock, but routing defaults to ORS in `Settings`; select `ROUTES_PROVIDER=mock` for no-key local operation.
- Live Google, SerpAPI, ORS, Gemini, Groq, Ollama, transport, and Razorpay behavior must be configured and verified separately. Automated mock/provider tests do not establish live-provider readiness.
- Guest trip access tokens are returned once and hashed in PostgreSQL. This is not a user-account/OAuth system.
- LangSmith tracing is optional and disabled by default; enabling it can transmit trip and itinerary data to the configured tracing project.

## Further documentation

- [Backend setup, API contracts, and operational recovery](backend/README.md)
- [Architecture and design decisions](docs/ARCHITECTURE-DECISIONS.md)
- [Frontend architecture](docs/frontend-architecture.md)
- [Framework comparison](docs/FRAMEWORK-EVALUATION.md)
- [Real-LLM evaluation status and controls](docs/REAL-LLM-EVALUATION.md)
- [Booking provider readiness](docs/booking-provider-readiness-matrix.md)
