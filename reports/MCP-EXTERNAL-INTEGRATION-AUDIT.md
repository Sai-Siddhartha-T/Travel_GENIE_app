# MCP & External Integration Audit (`reports/MCP-EXTERNAL-INTEGRATION-AUDIT.md`)

**Baseline:** `main` @ `edaa387d`

## 1. MCP Servers

| Server | Path | Tools / Resources | Verification Tier | Result |
| :--- | :--- | :--- | :---: | :--- |
| **Travel-Genie-Discovery** | `backend/app/tools/attraction_server.py` (stdio) | `search_attractions`, `get_attraction_details`, `get_attractions_nearby`, `get_attraction_opening_hours`, `compute_route`, `compute_route_matrix` + hotel/restaurant/transport tools | **Local integration + Real API (ORS)** | Offline mock env **fixed (`edaa387d`)**: eval `34/34`, POCs `6/6`, `9/9`, `10/10`. Log leak silenced. |
| **Travel-Genie Companion App (`mcp_app/`)** | `mcp_app/server.py` (`mcp_app/ui/`) | `3` tools (`open_trip_companion`, `estimate_multi_city_route`, `app_lookup_destination`), `1` resource (`ui://travel-genie/companion.html`, `238,060 B`) | **Local integration tested** | `task-6518.log`: PASS (`Pune → Goa → Kochi` 2 legs, `Mysuru` lookup OK; `backend_online: False` prior to `:8000` start). Not yet installed as a global Antigravity plugin. |

## 2. External Service Integration Classification

| Integration | Adapter | Mock-Tested | Local Integration | Real External API Tested | Full App Workflow | Current Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Gemini API** | `llm/gemini.py`, `chitragupt_live.py` | Yes | Yes | **Yes (`2,858 ms` + `75` models)** | **Yes (Chrome SSE)** | **PASS** *(mic audio not run)* |
| **Groq API** | `llm/groq.py` | Yes | Yes | **Yes (`2,392 ms` + `11` models)** | **Yes (post-fix `registry.resolve`)** | **PASS** |
| **Ollama (local)** | `llm/ollama.py` | Yes | Yes | **Yes (`17,746 ms` cold / `2,938 ms` warm)** | Partial | **PASS** |
| **OpenRouteService** | `tools/openrouteservice.py` | Yes | Yes | **Yes (`200 OK`, `9279 m`, `515.4 s`, `1,778 ms`)** | Partial | **PASS** |
| **Hotelbeds Sandbox** | `tools/hotelbeds.py`, `hotelbeds_checkout.py` | Yes | Yes | **Status only (`200 OK {"status":"OK"}`)** | No (live checkout not run) | **PARTIAL** |
| **SerpApi** | `tools/serpapi_places.py`, `chitragupt_brain.py` | Yes | Yes | **Account `200`: Free Plan `0/250` remaining** | Fallback `200` on `429` | **BLOCKED (quota exhausted)** |
| **Google Geocoding / Maps** | `tools/google_geocoding.py`, `google_places.py`, `google_routes.py` | Yes | Yes | **`REQUEST_DENIED` (billing disabled)** | Built-in SVG map fallback | **BLOCKED (GCP billing)** |
| **Razorpay Test Mode** | `providers/razorpay.py`, `razorpay_payments.py` | Yes | Yes | **`HTTP 400 Access Denied`** | No | **BLOCKED (invalid/denied key)** |
| **Ola Cab Deep Links** | `chitragupt_platform_tools.py` | Yes | Yes | Deep-link builder only (no live Ola API) | HITL gate pytest PASS | **PARTIAL (deep-link only)** |
| **Weather / Live Traffic / IRCTC / Airline Direct** | None (curated catalog / SerpApi fallback) | — | — | No | No | **NOT IMPLEMENTED** |
