# Geospatial Integration Gap Audit

## 1. Files Inspected
- `backend/app/tools/{serpapi_places.py,google_geocoding.py,attraction_server.py,google_places.py,google_routes.py,openrouteservice.py}`
- `backend/app/workflows/nodes.py`, `backend/app/services/optimization.py`, `backend/app/core/config.py`
- `frontend/src/features/itinerary/components/ItineraryMap.tsx`

## 2. Provider Integration Matrix

| Path | Implemented | Registered / Configurable | Called by Workflow | Normalized & Persisted | Automated Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Attraction Discovery (SerpApi)** | Yes (`SerpApiPlacesProvider`) | Yes (`ATTRACTION_PROVIDER=serpapi`) | Yes (via MCP `search_attractions`) | Yes (`Attraction`, `TripAttraction`) | Mocked (`test_geospatial_providers.py`) |
| **Hotel Discovery (SerpApi)** | Yes (`search_hotels`) | Config only (`HOTEL_PROVIDER`) | **No** (no MCP tool or LangGraph node) | `HotelOption` only (not persisted) | Mocked (`test_geospatial_providers.py`) |
| **Restaurant Discovery (SerpApi)** | Partial (`nearby` query) | Config only (`RESTAURANT_PROVIDER`) | **No** | `Attraction` only | Mocked (`test_geospatial_providers.py`) |
| **Address Geocoding (Google)** | Yes (`GoogleGeocodingProvider`) | Config only (`GEOCODING_PROVIDER`) | **No** (not wired into `validate_requirements` or `HotelOrigin`) | `GeocodingResult` only | Mocked (`test_geospatial_providers.py`) |
| **Route Matrix & Directions (ORS)** | Yes (`OpenRouteService`) | Yes (`ROUTES_PROVIDER=ors`) | Yes (`retrieve_routes` -> `compute_route_matrix`) | Yes (`Route`, `RouteMatrix`, `ItineraryProposal.routes`) | Mocked (`test_openrouteservice.py`) |
| **Route Geometry -> Frontend Map** | **No** | N/A | **No** | No polyline geometry returned by matrix | N/A (SVG coordinate map only) |

## 3. OpenRouteService & Frontend Gaps
- **ORS:** Supports `[lon, lat]` conversion, `DRIVE`/`WALK`/`BICYCLE`, `distance_meters`, `duration_seconds`, unreachable (`None`) handling, and `retrieve_routes` >10-pt tiling. **Missing:** `directions` polyline geometry decoding/persistence.
- **Frontend Map (`ItineraryMap.tsx`):** Plots attraction markers by day and optional hotel marker on an SVG canvas, and explicitly avoids inventing straight-line road polylines. Google Maps JS API is not yet wired.

## 4. Prioritized Next Steps
1. Wire `GoogleGeocodingProvider` into `HotelOrigin` / address resolution when coordinates are omitted.
2. Expose `search_hotels` and `search_restaurants` via MCP tools / REST if needed by the Command Centre.
3. Add optional ORS `directions` geometry fetching for approved itineraries to render real road polylines in the frontend.
