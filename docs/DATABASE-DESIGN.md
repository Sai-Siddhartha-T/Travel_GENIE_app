# Travel-Genie — Database Design

**Version:** 1.0 (proposal)
**Status:** Design deliverable — pending approval
**Engine:** PostgreSQL (+ PostGIS) for production; SQLite reserved for evaluation artifacts

## 1. Design principles

1. **Single source of truth:** One canonical trip record per user journey; workflow state and
   itinerary versions are append-only where appropriate.
2. **Versioned proposals:** Itineraries are versioned; decisions reference exact versions.
3. **Hash-bound immutability:** Proposal content hash (`sha256` over canonical JSON) identifies
   the exact proposal under review.
4. **JSONB for flexible structured payloads:** Requirements, discoveries, proposals, final
   itineraries and feedback are structured-but-flexible; domain rows stay typed.
5. **Append-only decision ledger:** Decisions are recorded; workflow current-state rows are
   mutable pointers.
6. **Geospatial typing:** lat/lon columns typed for PostGIS spatial use.

## 2. Entity overview

| Entity | Purpose |
|---|---|
| `users` | Application users and long-term travel memory preferences |
| `trips` | Canonical trip requirements and final state |
| `workflow_runs` | Orchestration run state (current proposal/version/hash/status) |
| `itinerary_versions` | Append-only proposal versions per workflow |
| `human_decisions` | Append-only approval/rejection/modification ledger |
| `trip_attractions` | Discovered attraction evidence per workflow |
| `itinerary_visits` | Committed visit schedule for an itinerary version |
| `budget_estimates` | Budget breakdown, feasibility and alternatives |
| `comparisons` | Flight / hotel / transport comparison results |
| `documents` / `knowledge_chunks` | Future RAG source material (object storage + pgvector) |

## 3. Core workflow state model

```
                    ┌────────────┐
        start        │ discovering│
  ────────────────► │            │
  requirements     └─────┬──────┘
  ready                     │ discovery succeeds
                    ┌─────▼──────┐
                    │ proposal_  │── approve ──► approved (final)
                    │ pending    │── reject ──► rejected
                    │            │── modify ──► itinerary_versions v+1
                    └────────────┘            │
                                             ▼
                                   awaiting_review (v+1)
```

- `workflow_runs.status`: `draft | collecting_requirements | requirements_ready | discovering | no_attractions | proposal_pending | approved | rejected | completed | failed`.
- `workflow_runs.approval_status`: `pending | approved | rejected`.
- `workflow_runs.itinerary_version`: current proposal version (starts at 1; increments on modify).
- `workflow_runs.content_hash`: sha256 of canonical proposal JSON currently under review.
- `workflow_runs.proposal`: JSONB of current `ModelProposal` (`visits`, `estimated_total_cost`, `clarifying_questions`).
- `workflow_runs.final_itinerary`: JSONB of approved final itinerary.
- `workflow_runs.human_feedback`: JSONB array of feedback entries.

## 4. Tables and columns (PostgreSQL DDL sketch)

```sql
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           TEXT NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE trips (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES users(id),
    workflow_id      UUID NOT NULL UNIQUE,
    origin           TEXT NOT NULL,
    destination      TEXT NOT NULL,
    departure_date  DATE NOT NULL,
    return_date     DATE NOT NULL,
    travellers       INTEGER NOT NULL CHECK (travellers >= 1),
    interests        JSONB NOT NULL DEFAULT '[]'::jsonb,
    budget           NUMERIC(14,2) NOT NULL,
    currency         CHAR(3) NOT NULL,
    status           TEXT NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE workflow_runs (
    workflow_id      UUID PRIMARY KEY,
    trip_id          UUID NOT NULL UNIQUE REFERENCES trips(id),
    status           TEXT NOT NULL,
    itinerary_version INTEGER NOT NULL DEFAULT 0,
    content_hash     TEXT,
    proposal         JSONB,
    final_itinerary JSONB,
    approval_status TEXT NOT NULL DEFAULT 'pending',
    human_feedback  JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE itinerary_versions (
    workflow_id      UUID NOT NULL REFERENCES workflow_runs(workflow_id),
    version          INTEGER NOT NULL,
    content_hash     TEXT NOT NULL,
    proposal         JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (workflow_id, version)
);

CREATE TABLE human_decisions (
    workflow_id      UUID NOT NULL,
    itinerary_version INTEGER NOT NULL,
    decision         JSONB NOT NULL,
    decided_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (workflow_id, itinerary_version)
);

CREATE TABLE trip_attractions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id     UUID NOT NULL REFERENCES workflow_runs(workflow_id),
    destination     TEXT NOT NULL,
    place_id        TEXT NOT NULL,
    name            TEXT NOT NULL,
    latitude        DOUBLE PRECISION NOT NULL,
    longitude       DOUBLE PRECISION NOT NULL,
    category        TEXT NOT NULL,
    opening_status  TEXT NOT NULL,
    source          TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE itinerary_visits (
    workflow_id      UUID NOT NULL REFERENCES workflow_runs(workflow_id),
    version          INTEGER NOT NULL,
    day              INTEGER NOT NULL,
    place_id         TEXT NOT NULL,
    start_time       TIME,
    duration_minutes INTEGER,
    estimated_cost  NUMERIC(14,2),
    PRIMARY KEY (workflow_id, version, day, place_id)
);

CREATE TABLE budget_estimates (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id         UUID NOT NULL REFERENCES trips(id),
    version         INTEGER NOT NULL,
    total           NUMERIC(14,2) NOT NULL,
    currency        CHAR(3) NOT NULL,
    breakdown       JSONB NOT NULL,
    feasibility     TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE comparisons (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id         UUID NOT NULL REFERENCES trips(id),
    category        TEXT NOT NULL,
    provider        TEXT NOT NULL,
    provider_ref    TEXT,
    payload         JSONB NOT NULL,
    total_cost      NUMERIC(14,2),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE documents (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id         UUID REFERENCES trips(id),
    storage_uri     TEXT NOT NULL,
    mime_type       TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE knowledge_chunks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id     UUID NOT NULL REFERENCES documents(id),
    embedding       VECTOR(1536),
    content         TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## 5. Workflow / decision semantics

- `itinerary_versions` is append-only; the current version under review is the highest version
  for the workflow.
- `human_decisions` primary key `(workflow_id, itinerary_version)` enforces one decision per
  reviewed version.
- Content hash is recomputed over the persisted proposal and compared before applying any
  decision (tamper detection).
- Modification creates version `current + 1` with a new content hash; approval commits the
  reviewed proposal as `final_itinerary`.

## 6. Indexes (initial set)

```sql
CREATE INDEX idx_trips_user_created ON trips(user_id, created_at DESC);
CREATE INDEX idx_workflow_trip ON workflow_runs(trip_id);
CREATE INDEX idx_versions_workflow ON itinerary_versions(workflow_id, version);
CREATE INDEX idx_decisions_workflow ON human_decisions(workflow_id, itinerary_version);
CREATE INDEX idx_trip_attractions_workflow ON trip_attractions(workflow_id);
CREATE INDEX idx_comparisons_trip ON comparisons(trip_id, category);
```

## 7. Evolution from POC stores

- POC: per-workflow SQLite (`review.db`) with `review` and `decisions` tables, plus native
  framework snapshots/checkpoints under `.travel-genie/`.
- Production: PostgreSQL tables above; SQLite remains only for local evaluation artifacts and
  must not be treated as the production store.

## 8. Out of scope for this phase

- Booking records, payment records, flight/hotel bookings: future phase (ADR-0010).
- Full RAG chunking strategy: future phase.

---

*Companion documents: `PRODUCTION-ARCHITECTURE.md`, `API-DESIGN.md`, `IMPLEMENTATION-ROADMAP.md`.*
