# Authoritative Itinerary Optimization & Modification Architecture (Milestone 7.3)

## 1. Authoritative Optimization Pipeline
OR-Tools CP-SAT (`backend/app/services/optimization.py`) is the single authoritative scheduling and validation engine for both initial itinerary creation and every subsequent modification:
- **LangGraph creation path**: `plan_itinerary_node()` in `backend/app/workflows/nodes.py` builds an `OptimizationRequest` via `build_optimization_request()`, solves it with `optimize_itinerary()`, and constructs the proposal via `optimized_proposal()`.
- **Service creation path**: `plan_itinerary()` and `build_proposal()` in `backend/app/services/itinerary.py` delegate through `_run_authoritative_optimization()` (`optimize_itinerary()` + `validate_proposal()`), eliminating any naive day-distribution fallback.
- **Modification path**: `modify_proposal()` in `backend/app/services/itinerary.py` applies changes onto the authoritative `OptimizationRequest` and executes `_run_authoritative_optimization()`.

## 2. Unified Modification Handling
`backend/app/schemas/modification.py` defines `ItineraryModification` and `ItineraryModificationBatch`, accepted by `modify_proposal()` (and via `DecisionRequest.feedback` JSON on `POST /api/workflows/{workflow_id}/decisions`):
- `add`: Add an attraction (with optional `day`, `visit_minutes`, `preferred_start`, `priority`, `pin`).
- `remove`: Remove an attraction (rejected if the attraction is in `mandated_place_ids` unless `pin=False`).
- `replace`: Replace an existing attraction while preserving pin/day constraints unless overridden.
- `set_duration`: Update `visit_minutes` for an attraction.
- `move_day`: Pin an attraction to a specific 1-based trip day (`Selection.pinned_day`) and add it to `mandated_place_ids`.
- `update_preferences`: Update `preferred_start`, `priority`, `day`, or `pin`/`unpin`.
- `update_constraints`: Update `max_daily_travel_minutes`, `default_visit_minutes`, `transition_buffer_minutes`, `preferred_day_start`/`preferred_day_end`, or `AvailableDay` windows (`day_start`/`day_end`).
- Legacy comma-separated place-ID lists remain supported with `preserve_selection_order=True`.

## 3. Hard Constraints Enforced
CP-SAT and `validate_proposal()` enforce:
- **No duplicate visits**: Each `place_id` is unique in `OptimizationRequest.selected` and `ItineraryProposal.visits`.
- **Daily time limits & windows**: Every visit fits within `AvailableDay.start .. AvailableDay.end`.
- **Verified opening hours**: `opening_windows` intervals restrict arrival/departure; closed days or unparseable hours cannot be scheduled.
- **Travel durations & hotel origin**: Directed `Route` durations between stops and `HotelOrigin` (respecting check-in/check-out dates) are enforced; missing required routes yield `incomplete` rather than fabricating zero travel time.
- **Visit durations**: Explicit or verified `visit_minutes` (or authorized `default_visit_minutes`).
- **User-pinned activities**: `mandated_place_ids` cannot be dropped, and `Selection.pinned_day` restricts the visit to that exact day in CP-SAT.
- **Meal and rest breaks**: `transition_buffer_minutes` enforces mandatory buffer time between consecutive stops.

## 4. Versioning, HITL Approval & Concurrency
- `record_decision()` in `backend/app/services/decisions.py` acquires a PostgreSQL `FOR UPDATE` row lock on `WorkflowRun`.
- Decisions (`approve`, `reject`, `modify`) are bound to `(itinerary_version, content_hash)` and recorded in `human_decisions` keyed by `(workflow_id, itinerary_version)`.
- Stale or concurrent modifications/approvals targeting an outdated version or hash are rejected with `409` (`stale_itinerary_version`, `content_hash_mismatch`, or `duplicate_decision`).
- Accepted modifications persist a new immutable `ItineraryVersion` + normalized `PlannedVisit` rows via `store_itinerary_version()`, leaving all prior versions intact for auditability, and transition the workflow back to `awaiting_review` for explicit user approval.
- Specialist agents remain read-only/advisory and never commit authoritative itinerary state.

## 5. Infeasibility Handling & Rollback
- When CP-SAT returns `infeasible` or `incomplete`, `_run_authoritative_optimization()` raises `ModificationInfeasibleError` containing `status`, `warnings`, `alternatives`, and `missing_route_pairs`.
- `record_decision()` maps `ModificationInfeasibleError` to `DecisionError("infeasible_modification", ..., 422, details=...)`, surfacing structured `details` through `AppError` without mutating `WorkflowRun`, `Trip`, or `ItineraryVersion`.
