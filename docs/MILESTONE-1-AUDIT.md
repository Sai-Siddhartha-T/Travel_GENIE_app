# Milestone 1 post-implementation audit

**Date:** 2026-12-05

**Scope:** LangGraph checkpointing, bounded AutoGen execution, HITL
security/consistency, API/database integrity, India-only constraints and
operational reliability.

**Verdict:** Milestone 1 is ready to serve as the Milestone 2 foundation. No
Critical defects remain. The High defects found in recovery, authorization and
outbox handling were fixed and covered by regression tests. Remaining items are
documented limitations, not blockers for Milestone 2.

## Method

- Static review of the workflow runtime, graph/nodes/state, agents, decision and
  itinerary services, API routes, models, migrations, configuration, logging and
  tests.
- Targeted reproduction scripts against real PostgreSQL before changing code,
  including the crash window between a graph resume and the outbox mark.
- Full backend suite against the real `travel_genie_test` database, with schema
  recreation and every Alembic migration applied.
- Migration downgrade/upgrade and `alembic check` verification.
- Real uvicorn server smoke test through the access-token flow.

## Findings

### Critical

None.

### High

#### H1 - Resume/recovery could inject a resume value into a non-interrupted graph

**Files:** `backend/app/workflows/runtime.py`

**Explanation:** `WorkflowRuntime.resume` treated any non-empty `state.next` as a
resumable review interrupt. After a crash, `state.next` can be non-empty while
no interrupt is pending (for example `next=('finalize',)` after the review
checkpoint was written, or a review node re-run after the resume value was
consumed). Passing `Command(resume=...)` in that state has undefined semantics,
and the old code then marked the outbox row resumed without proving the decision
was applied. That could leave a decision marked `resumed` while the graph was
still paused, or lose the resume.

**Evidence:** A checkpoint written with `aupdate_state(..., as_node="review")`
produced `next=('finalize',)` and `interrupts=False`. The old path still called
`Command(resume=...)`. A simulated review re-run without an interrupt also
paused again, but the old code marked the decision resumed unconditionally.

**Fix:** Distinguish `state.interrupts` from `state.next`:

- pending interrupt -> `Command(resume=decision_payload)`;
- non-empty `next` without an interrupt -> continue with `astream(None)`;
- empty `next` -> graph already advanced; mark the outbox row resumed;
- after any stream, verify `_decision_applied` (matching `last_decision`, or a
  later itinerary version for a modification). If not applied, raise and leave
  the row pending for recovery.

**Regression tests:** `test_recovery_after_review_checkpoint_before_finalize`,
`test_recovery_is_idempotent_after_graph_completed`,
`test_recovery_applies_modification_and_pauses_for_new_version`,
`test_recovery_retries_when_review_did_not_apply_decision`.

#### H2 - One failed pending decision aborted startup recovery

**Files:** `backend/app/workflows/runtime.py`

**Explanation:** `recover_pending_decisions` iterated pending outbox rows without
per-row error isolation. A corrupt or checkpoint-less row raised out of the
method, preventing later decisions from being recovered and aborting the
lifespan startup path.

**Fix:** Each row is resumed inside `try/except`, failures are logged with
`workflow_id` and `itinerary_version`, the loop continues, and the method
returns the number successfully resumed. A warning is emitted when rows remain.

**Regression test:** `test_recovery_isolates_checkpointless_decision` creates two
pending decisions, deletes all checkpoints for one workflow, and verifies the
healthy decision resumes while the broken row remains pending.

#### H3 - Trip/workflow endpoints had no resource-level authorization

**Files:** `backend/app/api/routes.py`, `backend/app/services/decisions.py`,
`backend/app/db/models/trip.py`, `backend/app/workflows/runtime.py`,
`backend/app/workflows/nodes.py`, `backend/app/workflows/state.py`,
`backend/alembic/versions/20261205_0005_trip_access_token.py`,
`backend/app/schemas/workflow.py`

**Explanation:** Trip, workflow, itinerary and decision endpoints accepted UUIDs
directly. Anyone who obtained or guessed a UUID could read trip data or submit an
approval. The decision route was not bound to the trip that owned the workflow.

**Fix:** `POST /api/trips` now generates a 256-bit guest access token, persists
only its SHA-256 hash on `trips.access_token_hash`, and returns the raw token
exactly once. Every trip/workflow/itinerary read and every decision submission
requires `X-Trip-Access-Token`; comparison uses `hmac.compare_digest`. The
decision route resolves `workflow -> trip` before accepting a decision, and
`record_decision` independently verifies `trip.workflow_id == workflow_id`.
Missing tokens return `401`; invalid tokens return `403`.

**Regression tests:** `test_trip_and_decision_endpoints_require_access_token`
(including verifying that unauthorized attempts do not consume the pending
review), plus the updated API integration tests.

**Remaining boundary:** this is a guest capability token, not full user
authentication. There are no accounts, roles, token rotation/revocation, or rate
limiting on trip creation. Milestone 2 should replace this with the product auth
model.

### Medium

| ID | Finding | Fix | Regression test |
|---|---|---|---|
| M1 | `validate_trip_request` did not enforce INR; only the API layer did, so internal workflow validation accepted non-INR until later. | Added the INR check to `backend/app/services/itinerary.py`. | `test_validate_trip_request_enforces_inr`, `test_workflow_rejects_non_inr_request` |
| M2 | `validate_proposal` did not enforce non-empty visits, mock provenance, fixture source, or unverified opening hours. | Enforced all four in `backend/app/services/itinerary.py`; added `min_length=1` to `ItineraryProposal.visits`. | `test_validate_proposal_*` in `tests/test_itinerary.py` |
| M3 | `/ready` and `check_database` only ran `SELECT 1`; the checkpointer check did not verify checkpoint tables. | Readiness now checks `trips`, `workflow_runs` and `alembic_version`; the runtime checks `checkpoints`, `checkpoint_writes` and `checkpoint_blobs`. | `test_database_health_fails_without_application_schema`, `test_ready_returns_503_when_dependency_check_fails` |
| M4 | SQLAlchemy `echo` was enabled whenever `ENVIRONMENT=development`, logging SQL parameters (destinations, dates, budgets). | Added `SQL_ECHO` (default `false`) and wired the engine to it. Verified `settings.sql_echo=False` and `engine.echo=False`. | Configuration check in the audit run |
| M5 | Concurrent first-time `agent_executions` inserts could race on `execution_key` and raise `IntegrityError`. | Replaced the read-then-insert with `INSERT ... ON CONFLICT (execution_key) DO NOTHING` followed by `SELECT ... FOR UPDATE`. | `test_concurrent_agent_execution_creation_is_race_safe` |
| M6 | A resume failure returned a 500 even though the decision was durably committed. | The decision route now returns `202` with `resume_status="pending"` and relies on startup recovery. | `test_decision_returns_202_and_recovers_when_resume_fails` |
| M7 | Client-supplied `X-Request-ID` values were accepted without validation, allowing control characters into logs. | Accepted values are limited to 128 characters from `[A-Za-z0-9-_.:]`; otherwise a UUID is generated. | `test_invalid_request_id_is_replaced` |
| M8 | Request fields had no upper length bounds. | Added 255-character city bounds, 50-interest cap and 4000-character decision feedback cap. | Schema/API validation tests |

### Low

| ID | Finding | Status |
|---|---|---|
| L1 | `snapshot["interrupted"]` used `bool(state.next)` rather than the actual interrupt list. | Fixed to `bool(state.interrupts)`. |
| L2 | SQLAlchemy engines were not explicitly disposed during shutdown. | Fixed in the lifespan shutdown path. |
| L3 | `human_decisions`, `itinerary_versions` and `trip_attractions` have explicit indexes that duplicate the leading columns of their primary/unique indexes. | Documented only; no correctness impact. |
| L4 | The existing local venv has a protobuf version conflict between `autogen-core` and `mem0ai`. | Environment-only; imports/tests work, and a fresh install from `requirements.txt` resolves it. |

## Verification

### Test suite

Command (from `backend`):

```powershell
.venv/Scripts/python.exe -m pytest -q
```

Result:

```text
78 passed in 146.59s (0:02:26)
```

Breakdown: 13 API, 27 workflow/recovery/AutoGen, 6 itinerary validation, 4
database, 22 schema, 5 attraction fixture, 1 MCP stdio.

### Migrations

- Development database upgraded `0004 -> 0005`; `alembic current` reports
  `0005 (head)`.
- Test database downgraded `0005 -> 0004` and upgraded back to `0005`.
- `alembic check`: `No new upgrade operations detected.`

### Real-server smoke test

Uvicorn with the selector loop, against the development database:

```text
/ready            -> 200 {"status":"ready","database":"ok","checkpointer":"ok"}
POST /api/trips   -> 202 awaiting_review
GET trip (no token) -> 401
POST decision     -> 200 completed / approved / resumed
GET trip (token)  -> approved
```

### Constraint and provenance checks

- Non-INR requests fail both the API constraint layer and the internal workflow
  validation.
- Itineraries with empty visits, non-mock provenance, non-fixture sources or
  verified opening hours are rejected.
- AutoGen execution remains bounded, mock-only, and makes no external HTTP or
  paid LLM calls.

## Remaining limitations

- Guest capability tokens are not full authentication; add user accounts,
  authorization roles, rotation/revocation and rate limiting in Milestone 2.
- Trips created before migration `0005` have no token hash and are inaccessible
  through the API until a token is provisioned.
- Concurrent replays of an in-flight AutoGen node may duplicate bounded research
  work. The execution row is created race-safely and only one completed result is
  persisted and reused.
- Attraction data remains mock fixture data; there is no live provider
  integration, booking, payment or optimization endpoint.
- Redundant low-severity indexes remain in place.
- The local venv's protobuf conflict is an environment issue, not an application
  issue.

## Readiness verdict

**Ready for Milestone 2.** The LangGraph-authoritative lifecycle, PostgreSQL
checkpointing, bounded AutoGen boundary, HITL outbox and API persistence are
internally consistent and covered by regression tests. The remaining work is
product-level hardening (real authentication, rate limiting, real attraction
providers) rather than repairs to the orchestration spine.
