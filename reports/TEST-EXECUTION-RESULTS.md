# Test Execution Results (`reports/TEST-EXECUTION-RESULTS.md`)

**Baseline:** Original `90831ac8` vs Post-Remediation `edaa387d` (+ 3 POC test files) · **OS:** Windows 11 / Python `3.12.6` / Node `v24.21.0` / PG `17.3` (`0016 (head)`)

> All counts are reported per command — **overlapping runs are NOT summed into inflated totals.**

## 1. Post-Remediation Suite Results (`edaa387d` + 3 POC Test Files)

| Suite / Check | Exact Command | Pass | Fail | Skip / Warn | Duration | Exit | Evidence |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Backend full suite (42 files)** | `.\.venv\Scripts\python.exe -m pytest tests -q --tb=short` | **`420`** | **`1`** *(stale test!)* | `0` | `869.55s` (`14m29s`) | **`1`** | `task-6799.log` |
| **Backend targeted remediation + recovery** | `pytest tests/test_pending_modification_recovery.py tests/test_remediation_regressions.py -q --tb=short` | **`13`** | `0` | `0` | `84.58s` | **`0`** | `task-6751.log` |
| **Eval harness tests** | `pytest framework_evaluation/tests -q --tb=short` | **`34`** | `0` | `0` | `57.67s` | **`0`** | `task-6752.log` |
| **POC: Microsoft Agent Framework** *(after P1-3 + schema fix)* | `microsoft_agent_framework\.venv` pytest | **`6`** *(5+1 re-run)* | `0` | `1 exp. warn` | `35.04s` + `23.55s` | **`0`** | `task-6760`, `task-6780` |
| **POC: CrewAI** *(after P1-3 + schema fix)* | `crewai\.venv` pytest | **`9`** *(8+1 re-run)* | `0` | `39 depr. warn` | `155.65s` + `86.77s` | **`0`** | `task-6760`, `task-6780` |
| **POC: AutoGen** *(after P1-3 + schema fix)* | `autogen\.venv` pytest | **`10`** *(9+1 re-run)* | `0` | `0` | `56.61s` + `23.03s` | **`0`** | `task-6760`, `task-6780` |
| **Frontend TypeScript check** | `npm run typecheck` | Pass | `0` | `0` | — | **`0`** | `task-6753.log` |
| **Frontend production build** | `npm run build` | Pass | `0` | chunk >500 kB | `27.39s` | **`0`** | `task-6753.log` |
| **Frontend prod dependency audit** | `npm audit --omit=dev --audit-level=high` | `0` vulns | `0` | `0` | — | **`0`** | `task-6535.log` |
| **Python dependency integrity** | `pip check` | Clean | `0` | `0` | — | **`0`** | `task-6485.log` |
| **Groq eval preflight (`--remote`)** | `python -m framework_evaluation preflight --provider groq --remote` | `available` | `0` | free-tier flag | `17s` | **`0`** | `task-6754.log` |
| **Live Groq failover (`max_tokens=40`)** | `default_registry.resolve('groq').generate(...)` | `'Mumbai'` | `0` | `0` | — | **`0`** | `task-6754.log` |
| **Independent OR-Tools 12-case check** | Direct Python script against `optimize_itinerary()` | `12/12` valid | `0` | — | `<5s` | **`0`** | Verified |
| **MCP App standalone (`mcp_app/`)** | Direct Python call of 3 tools + resource + HTML check | `3/3` tools | `0` | `backend_online: False` | — | **`0`** | `task-6518.log` |
| **Live `:8000` smoke (`edaa387d`)** | `/ready`, Hyderabad hotels, `/api/flights/search`, log scan | Pass | `0` | **`0` key leaks** | — | **`0`** | `task-6766.log` |

## 2. Original Pre-Fix Baseline Comparison (`90831ac8`)
| Suite | Pre-Fix (`90831ac8`) | Post-Fix (`edaa387d`) |
| :--- | :--- | :--- |
| Full backend pytest | `411 passed, 1 failed` (`1194.70s`, `pending_modifications` TX rollback) | **`420 passed, 1 failed`** (`869.55s`, **only stale test `test_ollama_provider.py:317`!**) |
| Eval harness tests | `32 passed, 1 failed` (`SerpApi 429` + key leak!) | **`34 passed, 0 failed`** |
| POC: MAF / CrewAI / AutoGen | `3/6`, `5/9`, `5/10` (`SerpApi 429` + missing mock provenance) | **`6/6`, `9/9`, `10/10`** *(re-run after schema update)* |
| Groq preflight | False `HTTP 403 error code: 1010` | **`available` (both `gpt-oss` models)** |
| Live `registry.resolve('groq')` | `HTTP 404` (`gemini-3.5-flash-lite`) | **`'Mumbai'` (`openai/gpt-oss-20b`)** |
| Live `catalog/hotels?city=Hyderabad` | `12` rows (`4` duplicates) | **`8/8` unique** |
| Live `httpx` log key leak | **YES (raw `SERPAPI_API_KEY`)** | **`LOG_API_KEY_LEAK_COUNT: 0`** |

## 3. Only Remaining Failure in Full 42-File Backend Suite (`task-6799.log`)
- **Test:** `tests/test_ollama_provider.py::test_ollama_registered_in_default_registry` (line `317`)
- **Assertion:** `assert provider.default_model == settings.llm_model`
- **Actual:** `'llama3.2:latest' != 'gemini-3.5-flash-lite'`
- **Diagnosis:** **Stale test assertion** that literally expected the old **P1-1 cross-provider model bleed bug** (`registry.py` passing Gemini's model ID to Ollama!). Not a runtime defect. Update to assert `provider.default_model == "llama3.2:latest"` (when `settings.llm_provider != "ollama"`).

## 4. Not Run / Blocked / Not Implemented
- **Frontend unit/component tests & ESLint:** `NOT IMPLEMENTED`.
- **Docker build / Compose validation:** `NOT IMPLEMENTED` (zero `Dockerfile` / `docker-compose.yml`).
- **Live cross-framework multi-scenario benchmark (`N >= 3`):** `NOT RUN`.
- **Live microphone WebRTC audio (`gemini-live-1`):** `NOT RUN`.
- **Live Razorpay payment / SerpApi discovery / Google Geocoding:** `BLOCKED` (`400 Access Denied`, `0/250` quota, GCP billing disabled).
- **Load/soak/staging/production testing:** `NOT RUN`.
