# Travel-Genie OS — Frontend/Backend Integration Matrix (Milestone 7.0)

| OS Surface / Capability | Backend Endpoint | Status | Notes |
| :--- | :--- | :--- | :--- |
| **Trip Creation & Async Launch** | `POST /api/trips` (`202`) | **Implemented** | Returns `trip_id`, `workflow_id`, one-time `access_token`. |
| **Trip & Workflow Status** | `GET /api/trips/{id}`, `GET /api/trips/{id}/workflow` | **Implemented** | Protected by `X-Trip-Access-Token`. |
| **Persisted Itinerary & Versions** | `GET /api/trips/{id}/itinerary` | **Implemented** | Returns `ItineraryProposal`, `routes[]`, `visits[]`, `versions[]`. |
| **HITL Approve / Reject** | `POST /api/trips/{id}/decision` | **Implemented** | Bound to `itinerary_version` + `content_hash`; `modify` restricted. |
| **Conversational Lifecycle Agent** | `GET /api/trips/{id}/conversation`, `POST /api/trips/{id}/conversation/messages` | **Implemented** | LangGraph + AutoGen 0.7.5 + PostgreSQL persistence. |
| **20-City Spatial Discover** | `frontend/src/assets/cities/` | **Photographic Fallback** | 20 verified Wikimedia Commons photos (`photographic_parallax_fallback`); no `.glb` 3D models yet. |
| **Flight / Hotel / Restaurant / Ride Booking** | N/A | **Not Implemented** | No REST booking/payment/search endpoints; surfaced honestly in Decision & Execution panels. |
