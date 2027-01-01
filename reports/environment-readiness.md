# Environment Readiness (`reports/environment-readiness.md`)

**Repository:** `Sai-Siddhartha-T/Travel_GENIE_app` (`d:\Travel-Genie`)
**Branch:** `main` · **Current Commit:** `edaa387d` (post-remediation of `90831ac8` baseline)
**Working Tree:** 6 modified files (`backend/framework_pocs/{autogen,crewai,microsoft_agent_framework}/{discovery.py,tests/test_workflow.py}`)
**Audited:** `2027-01-01` · **OS:** Windows 11 · PowerShell 5.1

> No secret values, API keys, tokens, or passwords are displayed in this report.

| Dependency | Expected Configuration | Actual State | Verification | Status |
| :--- | :--- | :--- | :--- | :---: |
| **Python venv** | Python 3.12 (`backend/.venv`) | Python `3.12.6`, `pip check` clean | `task-6485.log` | **PASS** |
| **Node.js / npm** | Current LTS | Node `v24.21.0`, npm `12.0.1` | `task-6753.log` (`typecheck`, `build` EXIT 0) | **PASS** |
| **PostgreSQL** | PG 17 (`travel_genie`, `travel_genie_catalog`, `travel_genie_test`) | `postgresql-x64-17` running (`17.3`, port `5432` open), Alembic **`0016 (head)`** | `task-6500.log`, `task-6766` `/ready` `200` | **PASS** |
| **PostGIS / pgvector** | Extensions installed on PG 17 | **Neither C extension is installed** — both DBs report `[('plpgsql', '1.0')]` only (`catalog_db.py` falls back to `DOUBLE PRECISION[]`) | `task-6500.log` | **PARTIAL** |
| **Redis** | Optional queue/cache | Not installed / not running | Confirmed absent | **NOT IMPLEMENTED** |
| **Ollama** | Local runtime + configured model | `0.40.26` running on `localhost:11434`; installed: `llama3:latest` (`4.34 GB`, `['completion']`), `llama3.2:latest` (`1.88 GB`, `['completion', 'tools']`), `mistral:latest`, `phi3:latest`, `deepseek-r1:1.5b`, `gemma3:270m`, cloud tags | Live `/api/tags`, `/api/show`, inference | **PASS** |
| **Gemini API** | `GEMINI_API_KEY` + models | Key `SET` (len=55), `75` models listed (`gemini-3.8-flash`, `3.6-flash`, `3.5-flash-lite`, `gemini-live-1`, `2.5-flash` = True; `2.0-flash` = False) | Live inference `2,858 ms` + Chrome E2E | **PASS** |
| **Groq API** | `GROQ_API_KEY` + models | Key `SET` (len=58), `11` models listed (`openai/gpt-oss-120b`, `openai/gpt-oss-20b` = True); preflight `403` fixed (`User-Agent` added) | Live `registry.resolve('groq')` → `'Mumbai'` | **PASS** |
| **OpenRouteService** | `ORS_API_KEY` | Key `SET` (len=122) | Live `200 OK` (`9279 m`, `515.4 s`, `1,778 ms`) | **PASS** |
| **Hotelbeds Sandbox** | 4 API key/secret pairs | All 4 pairs `SET` | Status `200 OK {"status":"OK"}` (full checkout not run) | **PARTIAL** |
| **SerpApi** | `SERPAPI_API_KEY` + quota | Key `SET` (len=66); **Free Plan `0 / 250` searches remaining** (`P0-1` log leak patched; key rotation recommended) | Account `200 OK`; flights `429` → fallback | **BLOCKED** |
| **Google Geocoding / Maps** | `GOOGLE_MAPS_API_KEY` + billing | Backend key `SET` (len=41); `VITE_GOOGLE_MAPS_BROWSER_API_KEY=EMPTY` | `REQUEST_DENIED` (GCP billing disabled) | **BLOCKED** |
| **Razorpay Test Mode** | `RAZORPAY_API_KEY` + secret | Test keys `SET` (len=25/26) | `POST /v1/orders` → **`HTTP 400 Access Denied`** | **BLOCKED** |
| **CHITRAGUPT Guest Secret** | `CHITRAGUPT_GUEST_SESSION_SECRET` | **UNSET** in local `.env`; patched to use ephemeral CSPRNG secret in dev/test and fail-fast in prod (never reuses `RAZORPAY_KEY_SECRET`) | `test_remediation_regressions.py` PASS | **PARTIAL** |
| **Docker / Compose** | Optional container config | Docker `28.4.0` installed; **zero `Dockerfile` / `docker-compose.yml` in repo** | Directory scan | **NOT IMPLEMENTED** |
| **CI Workflows** | GitHub Actions | `.github/workflows/ci.yml` present | File verified | **PASS** |
| **Isolated POC / Eval venvs** | 4 isolated venvs | All 4 present (`autogen`, `crewai`, `microsoft_agent_framework`, `framework_evaluation/.venvs`) | Verified by execution | **PASS** |
