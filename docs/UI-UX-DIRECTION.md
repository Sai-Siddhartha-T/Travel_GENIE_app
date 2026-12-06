# Travel-Genie — UI/UX Direction

**Version:** 1.0 (revised — combined LangGraph + AutoGen architecture documentation)
**Status:** Direction document — pending approval
**Companion documents:** `PRODUCTION-ARCHITECTURE.md`, `ORCHESTRATION-DECISION.md`, `IMPLEMENTATION-ROADMAP.md`

## 1. Purpose

Document the Travel-Genie UI/UX direction while preserving the destination-aware visual concept
and aligning with the combined LangGraph + AutoGen architecture and fixed product requirements.

## 2. Core product requirements

- India-only travel.
- INR only.
- Multilingual support (English, Hindi, Telugu, Tamil, Odia, Kannada, Marathi, Malayalam, Bengali,
  Urdu, Bhojpuri, Konkani) with localized presentation; canonical identifiers preserved.
- Conversational travel planning.
- Responsive layouts.

## 3. Visual and interaction direction

### 3.1 Destination-aware visual identities

- City-specific visual identities (e.g., Pune, Hyderabad, and the supported set) with hero imagery,
  accent colours and thematic treatment.

### 3.2 Dynamic origin/destination composition

- User selects origin and destination; UI composes city-specific visuals dynamically
  (e.g., Pune → Hyderabad transition).

### 3.3 Landmark imagery

- Landmark imagery for featured destinations; licensed photography or original artwork preferred.

### 3.4 Smooth transitions

- Framer Motion / GSAP transitions for city transitions and itinerary changes.

### 3.5 Interactive maps

- Interactive maps with real geospatial data and route visualization.

### 3.6 Conversational planning

- Chat-driven requirement collection, discovery, proposal, review, approval.

### 3.7 Responsive layouts

- Responsive design across desktop and mobile.

## 4. UX flow summary

1. Travel requirement collection (conversational).
2. Destination and attraction discovery.
3. Itinerary proposal review/approval (HITL).
4. Comparisons and budget.
5. Approved final itinerary view.
6. Travel companion / saved trips.

## 5. Multilingual and localization rules

- Store canonical data in normalized form; translate presentation layer only.
- Right-to-left rendering for Urdu.
- Validate native-speaker quality for Bhojpuri/Konkani.

## 6. Out of scope for this phase

- Mobile application.
- Voice interaction (future).

---

*Companion documents: `PRODUCTION-ARCHITECTURE.md`, `ORCHESTRATION-DECISION.md`, `IMPLEMENTATION-ROADMAP.md`.*
