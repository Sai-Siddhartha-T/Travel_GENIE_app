# External Integration Health Report (`reports/EXTERNAL_INTEGRATION_HEALTH_REPORT.md`)

**Date:** `2027-01-02` · **Environment:** Windows 11 local dev machine (no secrets printed).

| Integration | SDK / Version | Config State | Health State | Verification |
| :--- | :--- | :--- | :---: | :--- |
| **PostgreSQL 17** | `psycopg` / SQLAlchemy async | Configured | **Operational** | `0017 (head)`, `/ready` `200`, concurrent idempotency PASS (`pgvector`/`postgis` C exts absent) |
| **OpenTelemetry** | `opentelemetry-api/sdk 1.45.3` | Enabled (local ring) | **Operational (local)** | Captures & redacts FastAPI, Chitragupt & A2A spans (`deque(maxlen=200)`) |
| **OTLP Exporter** | Not installed | `OTEL_EXPORTER_OTLP_ENDPOINT` UNSET | **Disabled** | Opt-in only |
| **LangSmith** | `langsmith 0.16.8` | `LANGSMITH_API_KEY` UNSET | **Disabled** | Installed, opt-in |
| **Langfuse** | Not installed | `LANGFUSE_*` UNSET | **Disabled** | Graceful degradation verified |
| **E2B** | Not installed | `E2B_ENABLED=false`, key UNSET | **Disabled** | `local_restricted` AST sandbox active |
| **Browserbase** | Not installed | `BROWSERBASE_ENABLED=false`, keys UNSET | **Disabled** | `deep_link` safe handoff active |
| **A2A** | `a2a-sdk 1.4.0` | Enabled (`A2A_API_KEY` UNSET in dev) | **Operational (dev) / Fail-closed (prod)** | `/.well-known/agent.json` `200`, `401`/`403`/`409`/`413`/`429` verified |
| **MCP (`attraction_server` + `mcp_app`)** | `mcp 2.3.0` | Enabled | **Operational (local)** | `4` companion tools, offline discovery `34/34` |
| **Playwright** | Python `playwright 1.65.3` (no Chromium binary) + TS specs in `frontend/e2e/` | Chromium not downloaded | **Partially configured** | Live Chrome verified via `browser` subagent |
| **Gemini API** | `google-genai` | Key SET | **Operational** | `75` models + live text/JSON/SSE verified |
| **Groq API** | OpenAI-compat (`httpx`) | Key SET | **Operational** | `11` models + live failover `'Mumbai'` verified |
| **Ollama** | `0.40.26` local | Running `:11434` | **Operational** | `llama3:latest` + `llama3.2:latest` verified |
| **OpenRouteService** | `openrouteservice.py` | Key SET | **Operational** | Live `200 OK` (`9279 m`, `515.4 s`) |
| **Hotelbeds Sandbox** | `hotelbeds.py` | 4 pairs SET | **Configured / Partial** | Status `200 OK` (live checkout not run) |
| **SerpApi** | `serpapi_places.py` | Key SET (`0/250` quota) | **Degraded / Blocked** | `429` fallback OK; **rotate key** |
| **Google Geocoding/Maps** | `google_geocoding.py` | Key SET (billing off) | **Blocked** | `REQUEST_DENIED` (billing required) |
| **Razorpay Test Mode** | `razorpay.py` | Key SET | **Blocked** | `HTTP 400 Access Denied` |
