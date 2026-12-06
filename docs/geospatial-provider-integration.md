# Geospatial Provider Integration (SerpApi + Google Maps + OpenRouteService)

## 1. Provider Responsibilities
- **SerpApi (`backend/app/tools/serpapi_places.py`):** Attraction discovery, hotel discovery (`google_hotels`), restaurant discovery (`nearby`), and place details (`google_maps`).
- **Google Maps Platform:**
  - `GooglePlaces` (`google_places.py`): Secondary/optional attraction discovery & opening hours.
  - `GoogleGeocodingProvider` (`google_geocoding.py`): Address-to-coordinate geocoding with TTL cache.
- **OpenRouteService (`openrouteservice.py`):** Default routing & route matrix provider (`ROUTES_PROVIDER=ors`).

## 2. Environment Variables
- `ATTRACTION_PROVIDER` (`mock` | `serpapi` | `google`)
- `HOTEL_PROVIDER` (`mock` | `serpapi`)
- `RESTAURANT_PROVIDER` (`mock` | `serpapi`)
- `GEOCODING_PROVIDER` (`mock` | `google`)
- `ROUTES_PROVIDER` (`ors` | `google` | `mock`)
- `SERPAPI_API_KEY`, `GOOGLE_MAPS_API_KEY`, `ORS_API_KEY` (backend-only `SecretStr`)

## 3. Opt-In Live Smoke Test (Manual Only)
Never run live requests during `pytest`. To manually verify Hyderabad discovery + ORS matrix:
```powershell
cd D:\Travel-Genie\backend
$env:ATTRACTION_PROVIDER="serpapi"; $env:ROUTES_PROVIDER="ors"
.\.venv\Scripts\python.exe -c "from app.core.config import provider_readiness; print(provider_readiness())"
```
