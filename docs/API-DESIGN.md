# Travel-Genie — API Design

**Version:** 1.0 (proposal)
**Status:** Design deliverable — pending approval
**Base path:** `/api/v1` (versioned; final host/domain to be decided with deployment phase)

## 1. Design principles

- REST over HTTPS, JSON, Pydantic v2 request/response models.
- Versioned paths (`/api/v1/...`).
- Domain-oriented resources with consistent error envelope.
- Async workflow creation returns `202 Accepted`; authoritative state via `GET`.
- Human decisions are idempotent-safe via content-hash binding and version checks.

## 2. Error envelope

```json
{
  "error": {
    "code": "stale_itinerary_version",
    "message": "Decision does not match the pending itinerary version and content hash.",
    "details": { }
  }
}
```

Common codes: `bad_request`, `not_found`, `conflict`, `unprocessable_entity`, `rate_limited`,
`internal_error`.

## 3. Endpoint contract

### 3.1 Start trip planning workflow

```
POST /api/v1/trips
```

- **Purpose:** Validate a structured travel request and start the planning workflow.
- **Request body:** `TravelRequest` (existing Pydantic schema: `origin`, `destination`, `departure_date`, `return_date`, `travellers`, `interests`, `budget`, `currency`; validated dates and ISO 4217 `INR` currency), plus optional additive Milestone 3 fields:
  - `hotel`: optional `HotelOrigin` (`name`, `hotel_ref`, `latitude`, `longitude`, `address`, `check_in_date`, `check_out_date`, `provenance`, `user_provided_location`, `estimated_nightly_cost_paise`, `cost_provenance`) or legacy `Point`. Coordinates are never invented if omitted.
  - `travel_mode`: `"DRIVE"` (default), `"WALK"`, `"BICYCLE"`, `"TRANSIT"`, or `"TWO_WHEELER"`.
  - `cost_inputs`: optional `TripCostInputs` (`transport_paise`, `hotel_paise`, `meals_paise`, `other_paise`, each paired with `*_provenance` in `"confirmed" | "quoted" | "estimated" | "unknown"`).
- **Response `202 Accepted`:**

```json
{
  "trip_id": "uuid",
  "workflow_id": "uuid",
  "status": "proposal_pending",
  "workflow_status": "awaiting_review",
  "itinerary_version": 1,
  "content_hash": "64-hex",
  "proposal": {
    "visits": [
      { "place_id": "hyd_001", "name": "Charminar", "day": 1 }
    ],
    "estimated_total_cost": null,
    "budget_fit": "unknown",
    "budget_confidence": "unknown",
    "budget_breakdown": {
      "total_budget_paise": 3000000,
      "currency": "INR",
      "items": [],
      "known_subtotal_paise": 0,
      "estimated_subtotal_paise": 0,
      "total_accounted_paise": 0,
      "unknown_categories": ["admission", "transport", "hotel", "meals", "other"],
      "budget_remaining_paise": null,
      "remaining_after_known_paise": 3000000,
      "budget_confidence": "unknown",
      "budget_fit": "unknown",
      "warnings": []
    },
    "hotel_origin": null,
    "solver_status": "conditional",
    "solver_optimality": "optimal",
    "schedule_status": "conditional",
    "clarifying_questions": []
  }
}
```

- Additive `ItineraryProposal` fields implemented in Milestone 3:
  - `budget_breakdown`: structured `BudgetBreakdown` (or `null` for legacy proposals).
  - `budget_confidence`: `"verified" | "conditional" | "unknown"`.
  - `hotel_origin`: resolved `HotelOrigin` (or `null` when omitted).
  - `solver_optimality`: `"optimal" | "feasible" | "infeasible" | "incomplete" | "not_run"`.
  - `schedule_status`: `"verified" | "conditional"`.

- `workflow_status` may also be `no_attractions` when discovery returns no usable evidence.
- **Errors:** `422` for invalid `TravelRequest`.

### 3.2 Get trip / workflow state

```
GET /api/v1/trips/{trip_id}
GET /api/v1/trips/{trip_id}/workflow
```

- `GET /api/v1/trips/{trip_id}` returns trip requirements, workflow summary, final itinerary
  when approved, budget summary, comparisons.
- `GET /api/v1/trips/{trip_id}/workflow` returns workflow state: `workflow_id`,
  `itinerary_version`, `content_hash`, `approval_status`, `workflow_status`, `proposal`,
  `final_itinerary`, `human_feedback`.

### 3.3 Submit human decision

```
POST /api/v1/trips/{trip_id}/workflow/decisions
```

- **Request body:**

```json
{
  "decision": "approve | reject | modify",
  "feedback": "string",
  "revision": {
    "visits": [
      { "place_id": "hyd_003", "name": "Salar Jung Museum", "day": 1, "start_time": "10:00", "duration_minutes": 90, "estimated_cost": 200 }
    ],
    "estimated_total_cost": 200,
    "clarifying_questions": []
  }
}
```

- `decision == "modify"` requires `revision` and non-blank `feedback`; creates version+1.
- `decision == "reject"` requires non-blank `feedback`; closes workflow.
- `decision == "approve"` requires no revision; commits final itinerary.

- **Binding checks (server-side):** workflow must exist and be `awaiting_review`; submitted
  version must equal pending version; submitted content hash must equal pending content hash.
- **Responses:** `200` with updated workflow state; `404` unknown trip/workflow; `409` stale
  version/hash or duplicate decision; `422` invalid payload.

### 3.4 Get itinerary

```
GET /api/v1/trips/{trip_id}/itineraries/{version}
```

- Returns the proposal/final itinerary for the given version; approved final itinerary is the
  authoritative version after approval.

### 3.5 Trigger deterministic itinerary optimization (planned)

```
POST /api/v1/trips/{trip_id}/itineraries/optimize
```

- Body: `{ "version": integer }` referencing a validated proposal version.
- Runs deterministic optimization and validates constraints; returns new version/plan.
- Not implemented in current phase; reserved contract.

### 3.6 Budget estimate

```
GET /api/v1/trips/{trip_id}/budget
```

- Returns current budget estimate: total, currency, breakdown (flights, hotel, local transport,
  food, attractions, contingency), feasibility (`feasible | infeasible`), and alternatives when
  infeasible.

### 3.7 Create comparison

```
POST /api/v1/trips/{trip_id}/comparisons
```

- Body: category (`flight | hotel | transport`), provider parameters.
- Returns comparison result with provider reference and computed total cost.

### 3.8 Discovery query (planned for frontend/agent use)

```
GET /api/v1/attractions?destination={city}&interests={categories}
```

- Delegates to MCP travel-data tool path; validates provenance.

### 3.9 Booking actions (reserved)

```
POST /api/v1/trips/{trip_id}/booking-actions
```

- Reserved for the future controlled execution gateway; requires approval binding; no
  implementation in current phase.

## 4. API dependency summary

- Google Places / Routes / Geocoding / Route Matrix (discovery, routing).
- Amadeus (flights), Booking.com Demand (hotels), Uber (rides), OpenWeather (weather), Razorpay
  (payments), Google Cloud Translation (i18n), FCM (notifications).
- Not assumed available; design treats provider access as pending verification.

## 5. Frontend integration contract (design)

- Conversational stream / message endpoints implied for chat; itinerary review endpoints above.
- Approval UI binds to workflow state returned by `GET /api/v1/trips/{trip_id}/workflow`.

---

*Companion documents: `PRODUCTION-ARCHITECTURE.md`, `DATABASE-DESIGN.md`, `IMPLEMENTATION-ROADMAP.md`.*
