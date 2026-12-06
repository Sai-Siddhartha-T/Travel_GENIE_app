# Travel-Genie backend

**LangGraph-authoritative** India-only (`INR`) trip planning workflow with a
**bounded AutoGen AgentChat** attraction-research subsystem, PostgreSQL
persistence, durable checkpoints, OR-Tools CP-SAT itinerary optimization, and
human-in-the-loop (HITL) approval.

- LangGraph owns workflow state, checkpointing, recovery, retries and approvals.
- AutoGen runs only inside the bounded `research` node via MCP tools and returns
  a validated Pydantic result. It never owns lifecycle, scheduling, budget, or
  approval state.
- Automated tests run completely offline using deterministic mock fixtures
  (`ATTRACTION_PROVIDER=mock`, `ROUTES_PROVIDER=mock`) and `httpx.MockTransport`.
  No live LLM, booking, or payment calls are made.

## Prerequisites

- Python 3.12+
- PostgreSQL 16/17 running locally
- The separate test database `travel_genie_test` (the test suite recreates its
  `public` schema, so never point it at a database you care about)

Create the databases once:

```powershell
createdb -U postgres travel_genie
createdb -U postgres travel_genie_test
```

## Install and configure

From the repository root:

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Configuration is environment-based. Relevant variables (see `.env.example`):

| Variable | Purpose |
|---|---|
| `ENVIRONMENT` | `development`, `test` or `production` |
| `DATABASE_URL` | Async SQLAlchemy URL (`postgresql+psycopg://...`) |
| `DATABASE_SYNC_URL` | Sync SQLAlchemy URL used by Alembic |
| `DATABASE_TEST_URL`, `DATABASE_TEST_SYNC_URL` | Separate test database |
| `CHECKPOINT_DATABASE_URL` | psycopg URL used by `langgraph-checkpoint-postgres` |
| `ATTRACTION_PROVIDER` | `mock` (default) or `google` (Google Places API New) |
| `ROUTES_PROVIDER` | `ors` (OpenRouteService, default in app), `google`, or `mock` |
| `GOOGLE_MAPS_API_KEY` | Required when `ATTRACTION_PROVIDER=google` or `ROUTES_PROVIDER=google` |
| `ORS_API_KEY`, `ORS_TIMEOUT_SECONDS` | Required when `ROUTES_PROVIDER=ors` (timeout `0 < t <= 30`s) |
| `ROUTES_TIMEOUT_SECONDS` | Google Routes timeout (`0 < t <= 30`s, default `6.0`) |
| `PLACES_CACHE_TTL_SECONDS` | Process-local Google Place-ID cache TTL (`0..86400`, default `0`) |
| `AUTOGEN_TIMEOUT_SECONDS`, `AUTOGEN_MAX_ATTEMPTS` | Bounded AutoGen limits |
| `MCP_TIMEOUT_SECONDS` | Attraction MCP tool timeout |
| `MAX_TRIP_DURATION_DAYS`, `MAX_TRAVELLERS` | Deterministic product limits |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | Optional tracing |
| `SQL_ECHO` | Opt-in SQLAlchemy statement logging (off by default; parameters contain trip data) |
| `LOG_LEVEL` | Structured JSON log level |

Secrets belong only in the untracked `.env`; the application works with tracing
disabled and without any cloud credentials.

LangSmith tracing is disabled by default. Enabling it can transmit graph inputs
and outputs—including travel requests, proposed itineraries and reviewer
feedback—to the configured LangSmith project. Confirm data-processing and
retention requirements before enabling it for real traveler data.

## Migrations

Run from `backend`:

```powershell
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m alembic current
```

The migrations create the application schema, including the durable workflow
registry. Migration `0006` verifies existing trip/workflow pairs before adding
the deferred `trips.workflow_id` foreign key, preserving the insertion order
used by the application. The LangGraph checkpointer creates and manages its
own checkpoint tables in PostgreSQL on application startup. PostgreSQL is
authoritative; there is no SQLite or in-memory fallback.

## Run the API

```powershell
cd backend
.venv/Scripts/python run_dev.py
```

`run_dev.py` supplies the selector event-loop factory required by psycopg async
on Windows. For a direct uvicorn invocation use:

```powershell
uvicorn app.main:app --loop app.core.loop:selector_loop_factory
```

Endpoints:

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/trips` | Validate a domestic-India request, run the workflow to review, return `202` with the proposal |
| `GET` | `/api/trips/{trip_id}` | Trip requirements + workflow summary |
| `GET` | `/api/trips/{trip_id}/workflow` | Authoritative workflow state and interruption status |
| `GET` | `/api/trips/{trip_id}/itinerary` | Current proposal and all immutable versions |
| `POST` | `/api/workflows/{workflow_id}/decisions` | Approve, reject or modify a specific version |
| `GET` | `/health` | Liveness |
| `GET` | `/ready` | PostgreSQL schema, checkpoint tables and checkpointer readiness |

### Guest access token

`POST /api/trips` returns an `access_token` exactly once. Every subsequent read
of the trip, its workflow or its itinerary, and every decision submission, must
send it in the `X-Trip-Access-Token` header:

```http
X-Trip-Access-Token: <token from the create response>
```

Only the SHA-256 hash of the token is persisted on the trip. Missing tokens
return `401`; invalid tokens return `403`. This is a guest capability boundary,
not a replacement for user accounts or OAuth. Trips created before migration
`0005` have no token hash and are therefore inaccessible through the API until
a token is provisioned.

All responses use a stable error envelope with a correlation ID:

```json
{
  "error": {
    "code": "content_hash_mismatch",
    "message": "Decision content hash does not match the pending itinerary",
    "details": null,
    "request_id": "..."
  }
}
```

### HITL contract

A decision is bound to the workflow, the pending `itinerary_version` and the
pending `content_hash`:

```json
{
  "itinerary_version": 1,
  "content_hash": "<64 hex characters>",
  "decision": "approve | reject | modify",
  "feedback": ""
}
```

- `approve` commits the current proposal as the final itinerary.
- `reject` requires non-blank feedback and closes the workflow.
- `modify` requires non-blank feedback containing a comma-separated list of
  discovered attraction `place_id` values (for example
  `"hyd_003, hyd_001"`). It creates an immutable version `+1` and pauses for
  review again.
- Duplicate decisions, stale versions, content-hash mismatches and decisions on
  non-reviewing workflows are rejected (`409`). Decisions are transactional and
  append-only. The decision endpoint also requires the trip access token.

The registry, trip ID, initial graph state and checkpoint thread ID are
committed before LangGraph execution. The registry remains available even when
the graph has not yet created its `WorkflowRun`. Startup reconciles registry
entries and pending HITL decisions. An approval or rejection is not marked
`completed` or `rejected` until the checkpoint confirms that the graph applied
it. Pending resumes record attempts and age; a missing or inconsistent
checkpoint produces the queryable `recovery_error` state and a structured error
log rather than a false success. Retries are idempotent and bounded.

To inspect/reconcile all workflows, or restrict the operation to one workflow,
run from `backend`:

```powershell
& ".venv\Scripts\python.exe" -m app.reconcile --dry-run
& ".venv\Scripts\python.exe" -m app.reconcile
& ".venv\Scripts\python.exe" -m app.reconcile --workflow-id "<workflow-uuid>"
```

Errored rows are not retried automatically. An operator may request a retry;
the command retries only when a checkpoint is available, and leaves
checkpointless workflows in the visible error state:

```powershell
& ".venv\Scripts\python.exe" -m app.reconcile --workflow-id "<workflow-uuid>" --retry-errors
```

The JSON report includes pending decision ages and recovery errors without
including request payloads or access tokens. The same status is queryable from
`workflow_registry` and `human_decisions`. PostgreSQL advisory locks serialize
starts, resumes and research replays for the same workflow across app processes.

## Tests

From `backend`:

```powershell
.venv/Scripts/python -m pytest -q
```

`backend/tests/conftest.py` forces `ATTRACTION_PROVIDER=mock`, `ROUTES_PROVIDER=mock`,
`ENVIRONMENT=test`, and `LANGSMITH_TRACING=false` before `Settings()` is imported so
local `.env` settings never trigger live external API calls during tests.

The suite uses the real `travel_genie_test` PostgreSQL database, recreates its
`public` schema and applies every Alembic migration (`0001`–`0006`). You can also
verify schema alignment with:

```powershell
.venv/Scripts/python -m alembic current
.venv/Scripts/python -m alembic check
```

It covers PostgreSQL persistence and rollback, `PlannedVisit.start_time` /
`duration_minutes` persistence, LangGraph checkpoint restart/recovery, the
LangGraph-to-AutoGen structured boundary, MCP discovery and provider config
forwarding, Google Places API (New) normalization (`httpx.MockTransport`),
field-level provenance & overwrite protection, IST opening-hours edge cases,
`HotelOrigin` routing, all nine 3-attraction optimization regression scenarios,
`BudgetBreakdown` uncertainty classification, India/INR and group/duration
validation, HITL approve/reject/modify semantics, guest access-token
enforcement, API contracts, and zero external HTTP/LLM calls.

## MCP attraction server

The existing MCP stdio server remains reusable on its own:

```powershell
cd backend
.venv/Scripts/python -m app.tools.attraction_server
```

The server waits for MCP messages on standard input. A stdio client normally
starts its own subprocess. Configure its command as the absolute path to the
backend environment's Python executable, its arguments as
`["-m", "app.tools.attraction_server"]`, and its working directory as the
absolute path to `backend`.

Example client (run from `backend` with the same interpreter):

```python
import asyncio
import sys

from mcp import Client
from mcp.client.stdio import StdioServerParameters


async def main() -> None:
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "app.tools.attraction_server"]
    )
    async with Client(server) as client:
        print([tool.name for tool in (await client.list_tools()).tools])
        reply = await client.call_tool(
            "search_attractions", {"destination": "Hyderabad", "interests": ["Museum"]}
        )
        print(reply.structured_content)


asyncio.run(main())
```

Mock search accepts `Historical` and `Museum` as exact category names, ignoring case
and surrounding spaces. Matches retain fixture order. Empty or entirely
unmatched interests return all fixtures for the destination. Unknown
destinations return an empty attraction list. Every mock search response includes
`is_mock: true`. Coordinates are fixture values, opening hours are unverified,
and entry fees are unavailable.

## Google Places API (New) discovery

The MCP server defaults to the deterministic mock provider even when a Google key
exists. To use Google, enable Places API (New) and billing in the Google Cloud
project, restrict the backend key to that API and, where practical, the server
egress IP. Put the secret in the local ignored root .env or a backend process
secret. The setting is GOOGLE_MAPS_API_KEY. Set ATTRACTION_PROVIDER=google in
the server environment or local .env, then start the backend MCP server.
The local Python MCP client may filter inherited environment variables when
launching a subprocess. Use the backend working directory for dotenv resolution.
[Google setup and key restrictions](https://developers.google.com/maps/documentation/places/web-service/get-api-key)

| MCP tool | Inputs and behavior |
| --- | --- |
| search_attractions | City and interests, optional Google place type, rectangle (low/high latitude and longitude), and page_token. Pass the same search arguments on the next page. |
| get_attraction_details | Stable place_id. Returns normalized metadata and photo resource names with author attribution. |
| get_attractions_nearby | Center coordinates, radius in metres (up to 50,000), optional type. Google returns up to ten records for this tool. |
| get_attraction_opening_hours | Stable place_id. Returns available regular/current schedules, reported open-now state and retrieval time. |

Google results carry source google_places and search results carry is_mock=false.
Unknown fields remain absent or null. Search omits records missing a valid ID,
name or coordinates and counts omissions. An incomplete details record fails
validation. Reported opening hours can change. last_verified_at remains null
without independent verification. Photo references need fresh lookup for use.

PLACES_CACHE_TTL_SECONDS defaults to zero. A positive value enables a bounded,
process-local cache of place IDs for single-page searches. Each hit rehydrates
current details and may incur Details charges. Expired entries trigger a new
search. Transient failures get at most one retry. Errors return classified MCP
tool failures; unavailable Google service never substitutes fixture data.

The tests use httpx.MockTransport and mock-mode stdio. No Google key is needed.
See Google's [Text Search](https://developers.google.com/maps/documentation/places/web-service/text-search),
[Nearby Search](https://developers.google.com/maps/documentation/places/web-service/nearby-search),
[Details](https://developers.google.com/maps/documentation/places/web-service/place-details),
[photos](https://developers.google.com/maps/documentation/places/web-service/place-photos)
and [storage policies](https://developers.google.com/maps/documentation/places/web-service/policies).

## Current limitations

- No live LLM calls; the AutoGen team uses deterministic AgentChat participants
  and `ReplayChatCompletionClient`.
- Google Places API (New) does not return exact INR admission prices or visit
  durations; unless supplied by the caller (`visit_duration_minutes`,
  `admission_price_paise`, `TripCostInputs`), visit durations fall back to an
  explicitly flagged 90-minute estimate and admission/trip categories remain
  `unknown` (never silently treated as free).
- Booking, payments, and comparison endpoints are out of scope.
- `GooglePlaces` caches only place IDs in process-local memory (`OrderedDict`,
  max 128 entries) when `PLACES_CACHE_TTL_SECONDS > 0`; full place content is
  rehydrated per hit to respect Google Places storage policies.
- The guest access token is a capability boundary, not full authentication:
  there are no user accounts, roles, token rotation or revocation, and
  `POST /api/trips` is not rate limited.
- Failed AutoGen executions remain terminal after their bounded persisted
  attempt budget is exhausted. An operator recovery/reset interface is not yet
  exposed.
- `human_decisions` and `itinerary_versions` carry explicit indexes that duplicate
  their composite primary-key indexes. This is a low-severity storage/write
  overhead and has no correctness impact.
- LangSmith is optional and requires installing the `langsmith` package in
  addition to setting the environment variables.
- The OR-Tools CP-SAT solver runs single-threaded (`num_search_workers=1`) with
  a 5-second deterministic time budget; complex instances may return
  `solver_optimality="feasible"` rather than proven `"optimal"`.


## Google Routes API (Milestone 2, Phase 2)

The backend MCP server exposes two coordinate-based routing tools. They can be
used for hotel-to-attraction or attraction-to-attraction travel. Each result
includes its endpoints, travel mode, metres, seconds (including fractional
seconds), status, source and a UTC retrieval timestamp.

| Tool | Arguments | Result |
| --- | --- | --- |
| compute_route | origin, destination, optional travel_mode | One directional route |
| compute_route_matrix | request containing origins, destinations and optional travel_mode | rows aligned to the origin list, with columns aligned to the destination list |

Points use latitude and longitude. Example matrix arguments:

```json
{"request":{"origins":[{"latitude":17.3616,"longitude":78.4747}],"destinations":[{"latitude":17.3713,"longitude":78.4804}],"travel_mode":"WALK"}}
```

`ROUTES_PROVIDER` defaults to `"ors"` (OpenRouteService) independently of
`ATTRACTION_PROVIDER`; set `ROUTES_PROVIDER=mock` for offline tests or local
mock runs. `MockRoutes` provides deterministic directional `"DRIVE"` fixtures
between the Hyderabad mock attractions and a test hotel alongside the `"WALK"`
fixture above, while other fixture pairs return `unavailable`. For Google, enable
the Routes API in the billing-enabled Google Cloud project and allow Routes API
in the backend key's API restrictions. Use the existing `GOOGLE_MAPS_API_KEY` in
the ignored root `.env`, set `ROUTES_PROVIDER=google`, and restart the MCP
server. `ROUTES_TIMEOUT_SECONDS` defaults to 6 seconds and accepts values greater
than zero up to 30 seconds.

Modes are `DRIVE` (default), `WALK`, `BICYCLE`, `TWO_WHEELER`, and `TRANSIT`.
Availability depends on local provider coverage. A matrix accepts up to 100
input pairs across all modes (Google) or deduplicated coordinates (ORS/Google).
Providers deduplicate coordinates within each axis, request only the required
fields, and restore the caller's input order without retrying billed requests
automatically. Unavailable pairs return null metrics, element-level errors
carry an `error_code`, and request-wide failures return a classified tool error
without the provider error body. The Milestone 3 workflow and OR-Tools optimizer
consume these directional route matrices during itinerary planning.

[Compute Routes](https://developers.google.com/maps/documentation/routes/compute_route_directions)
and [Compute Route Matrix](https://developers.google.com/maps/documentation/routes/compute_route_matrix)
describe the upstream contracts. Google's [mode reference](https://developers.google.com/maps/documentation/routes/reference/rest/v2/RouteTravelMode)
documents coverage caveats and the warning required when displaying walking,
bicycling and two-wheeler directions.

## Phase 3 itinerary optimizer

Call the independent Python service from the backend environment:

```python
from app.schemas.optimization import OptimizationRequest
from app.services.optimization import optimize_itinerary

request = OptimizationRequest.model_validate(payload)
result = optimize_itinerary(request)
```

### Input

| Field | Caller contract |
| --- | --- |
| trip, days | Supply the domestic INR TravelRequest and the ordered available dates within its inclusive range. Each day has start and end minutes from local midnight (540 is 09:00). Only the supplied dates can receive visits. |
| selected | Supply unique normalized attractions. Include visit_minutes, optional priority (0–10), preferred_start and optional verified_windows keyed by date. An empty window list for a date means confirmed closed. Confirm India explicitly with confirmed_country="IN" if the provider omitted country. |
| routes, travel_mode | Supply directional Route records using the attraction/hotel coordinates. A matrix can be flattened with `[leg for row in matrix.rows for leg in row]`. The newest record for a coordinate pair and chosen mode wins. Unavailable edges are forbidden; missing measurements leave that edge unusable. |
| hotel, max_daily_travel_minutes | Supply accommodation coordinates for daily round trips. Without a hotel the day starts at its first visit and ends at its last visit; transfers outside that open itinerary are unknown. |
| default_visit_minutes | Optional caller-authorized estimate for missing visit lengths. A scheduled estimate is reported on its visit and day. |
| admission_paise, other_trip_cost_paise | Admission per person belongs on each selection. The separate trip-level amount must cover all other group costs for the budget to be verified. Zero explicitly means known zero. Missing costs leave the budget unverified; a known subtotal over budget already rules out that selection. Price level is never converted to an admission fee. |
| allow_exclusions | Defaults to false. If enabled, the solver first maximizes the number retained and returns the excluded IDs. It never substitutes an unselected place. |

### Scheduling and results

One OR-Tools CP-SAT circuit per available day chooses the visit sequence. Skipped
vertices have self-loops. Taken edges impose visit completion plus travel before
the next visit. Hotel legs, full visit containment in opening windows, daily
end times, daily travel caps and reliable group costs constrain feasibility.
Positive route seconds are rounded **up** to whole minutes for scheduling; leg
output and totals retain the provider measurements. A day can include waiting.

The secondary score weights distance in metres, travel minutes (100 per minute),
peak daily workload in minutes (50 per minute), and preference penalties. Priority
and preferred categories encourage earlier visits and retention when exclusions
are allowed. A preferred start incurs a penalty per minute of deviation.
Geographic grouping follows the directional route costs. Workload includes
visiting and travelling; the daily windows also constrain waiting.

Provider weekly periods support overnight spans and multiple windows. Current
dated periods take precedence in their seven-day reporting horizon, and
caller-supplied verified windows intersect machine-readable provider hours.
Display text or an open-now flag alone cannot establish future verified hours.
For unverified hours, a candidate schedule carries an explicit day warning.
The service uses India-local time throughout.

Each result includes solver status, day feasibility and assumptions, ordered
visits with offset-aware arrival and departure, the actual route legs, daily
totals, known costs and objective values. A conditional result requires review
of the listed assumptions. Missing mandatory evidence can produce an incomplete
result with no schedule. Proven conflicts return infeasible with alternatives.
The search uses one worker, a fixed seed and a deterministic search budget per
solve. A feasible incumbent may be returned before optimality is proven.
Requests accept up to 30 selected attractions and 30 available days.

Install the pinned backend requirements before calling the service. OR-Tools
9.12.4544 uses the protobuf 5.29 series also required by the pinned AutoGen
core. Run optimizer tests from backend with
`.venv/Scripts/python -m pytest tests/test_optimization.py -q`.
Phase 3 adds no database tables or environment settings. The service returns a
proposal for a future workflow caller; versioning, approval and persistence
remain with the existing workflow.

## Milestone 3 Intelligence & Scheduling Architecture

### Provider Configuration & MCP Discovery

- `app/agents/discovery.py` respects `settings.attraction_provider` (`mock` or `google`),
  forwards `ATTRACTION_PROVIDER`, `PLACES_CACHE_TTL_SECONDS`, and `GOOGLE_MAPS_API_KEY`
  (only when configured, never logged) to the MCP stdio subprocess while preserving
  `PYTHONPATH` if set, and supports optional canonical category filtering.
- `app/tools/attraction_server.py` routes attraction tools to `GooglePlaces` or
  `MockProvider` and route tools (`compute_route`, `compute_route_matrix`) to
  `OpenRouteService`, `GoogleRoutes`, or `MockRoutes`.
- `retrieve_routes` partitions matrices larger than 10 points into `<= 10`-point
  tiles to stay within the 100-pair `MatrixInput` cap and merges results cleanly.

### Attraction Data Provenance & Overwrite Protection

- Every `Attraction` tracks field-level `FieldProvenance` across 9 fields
  (`place_identity`, `coordinates`, `opening_hours`, `visit_duration`,
  `admission_price`, `accessibility`, `categories`, `rating`, `business_status`)
  with authority rank `verified_provider (4) > user_provided (3) > estimated (2) > mock_fixture (1) > unknown (0)`.
- `merge_attraction_record()` prevents lower-ranked sources (such as `mock_fixture`,
  `estimated`, or `unknown`) from overwriting higher-ranked `verified_provider` fields.
- Missing opening hours remain `unavailable`/`not_verified` (never 24h), missing
  admission prices (including `PRICE_LEVEL_FREE`) remain `None` (never `0` INR),
  and missing ratings/review counts remain `None`.
- `GooglePlaces` supports all 8 canonical attraction categories (`historical landmarks`,
  `museums`, `religious sites`, `parks and gardens`, `nature and viewpoints`,
  `entertainment`, `shopping areas`, `cultural attractions`) without assuming every
  city has every category, and records per-ID `place_not_found` cache errors in
  `provider_errors`.

### Opening-Hours Handling (IST)

- `app/services/opening_windows.py` evaluates windows in `Asia/Kolkata` (UTC+05:30)
  with naive timestamps normalized from UTC and `utc_offset_minutes != 330` flagged.
- Handles multiple disjoint periods per day, after-midnight closures across weekly
  and dated periods, weekday closures, `specialDays` closures, `truncated` open-ended
  periods, and `business_status` (`closed_permanently`/`closed_temporarily`).
- Unverified or missing hours yield `schedule_status="conditional"` with an explicit
  warning; unparseable verified hours yield `"unparseable"` (`status="incomplete"`).

### Hotel-Aware Scheduling (`HotelOrigin`)

- `TravelRequest.hotel` accepts a structured `HotelOrigin` (name, `hotel_ref`,
  latitude/longitude, address, `check_in_date`, `check_out_date`, `provenance`,
  `estimated_nightly_cost_paise`, `cost_provenance`) or a legacy `Point`.
- When coordinates are present, active days include `hotel -> first_visit` and
  `last_visit -> hotel` measured legs (respecting `check_in_date` / `check_out_date`
  and `return_to_hotel_on_checkout`).
- When hotel coordinates are omitted, metadata is preserved without inventing
  coordinates and transfers are excluded with an explicit warning. When `hotel=None`,
  open-itinerary days exclude hotel transfers explicitly.

### Optimization Constraints & Solver Honesty

- `app/services/optimization.py` enforces hard CP-SAT constraints: verified opening
  windows, `business_status` closures, visit durations, daily `[start, end]` bounds,
  sequential route times plus `transition_buffer_minutes`, configured hotel legs,
  `mandated_place_ids` retention, `travel_mode` compatibility, and known group budget.
- Soft objectives minimize total distance, travel minutes, peak daily workload,
  preference/priority penalties, early/late comfort penalties, and empty days.
- Missing routes (`leg is None`, `provider_error`, or missing metrics) always return
  `status="incomplete"` with `missing_route_pairs` (never zero-travel fallbacks).
- `solver_optimality` reports `"optimal"` only when CP-SAT proves optimality;
  search-limit incumbents report `"feasible"` (`solver_optimality="feasible"`) with an
  explicit warning.

### Budget Confidence & Uncertainty

- `app/services/budget.py` computes `BudgetBreakdown` across `admission`, `transport`,
  `hotel`, `meals`, and `other`, distinguishing `confirmed`/`quoted` (`known_subtotal_paise`),
  `estimated` (`estimated_subtotal_paise`), and `unknown` (`unknown_categories`).
- `budget_confidence` is `"verified"` only when all categories are confirmed/quoted
  with zero estimates; `"conditional"` when partial/estimated costs exist; `"unknown"`
  when all categories are unknown.
- `budget_fit` never claims `"within_budget"` while `unknown_categories` is non-empty.

## Routing Providers (OpenRouteService & Google Routes)

- **Default (`ROUTES_PROVIDER=ors`)**: Uses OpenRouteService v2 (`/v2/directions/{profile}/json` and `/v2/matrix/{profile}`). Set `ORS_API_KEY` in `.env` (obtainable from https://openrouteservice.org/dev/#/signup).
  - Supported travel modes: `DRIVE` (`driving-car`), `WALK` (`foot-walking`), `BICYCLE` (`cycling-regular`). `TRANSIT` and `TWO_WHEELER` return `unsupported_travel_mode`.
  - Free-tier quota: ORS Basic keys have per-minute and daily request limits; matrix requests deduplicate identical coordinates.
- **Optional (`ROUTES_PROVIDER=google`)**: Uses Google Routes API (`GOOGLE_MAPS_API_KEY` required).
- **Offline tests (`ROUTES_PROVIDER=mock`)**: `backend/tests/conftest.py` sets `ROUTES_PROVIDER=mock` by default so automated tests run without external API calls.
