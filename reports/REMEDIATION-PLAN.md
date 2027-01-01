# Remediation Plan & Status (`reports/REMEDIATION-PLAN.md`)

**Baseline:** `90831ac8` → **Current:** `edaa387d` + 3 POC test files.

## Completed & Verified in `edaa387d` (Code-Fix Remediation)
| ID | Priority | Defect | Fix Applied | Verification | Status |
| :-: | :---: | :--- | :--- | :--- | :---: |
| **P0-1** | **P0** | `httpx` INFO leaked raw `SERPAPI_API_KEY` in logs | `redact_sensitive_text()`, `SecretRedactionFilter`, `silence_noisy_http_loggers()` in `logging.py`, `attraction_server.py`, `worker.py` | `test_remediation_regressions.py` + live `:8000` **`LOG_API_KEY_LEAK_COUNT: 0`** | **FIXED** *(rotate key!)* |
| **P1-1** | **P1** | `registry.py` bled `gemini-3.5-flash-lite` to Groq (`404`) & Ollama | `_model_for_provider()` enforces per-provider defaults | Live `resolve('groq')` → `openai/gpt-oss-20b` → `'Mumbai'` | **FIXED** |
| **P1-2** | **P1** | HITL signing reused `RAZORPAY_KEY_SECRET` & static literal | Dedicated `CHITRAGUPT_GUEST_SESSION_SECRET`, ephemeral CSPRNG in dev/test, fail-fast in prod | `test_remediation_regressions.py` PASS | **FIXED** *(set `.env`)* |
| **P1-3** | **P1** | MCP `stdio_client` stripped `ATTRACTION_PROVIDER=mock` | Explicit `_MOCK_MCP_ENV` in `mcp_gateway.py` + 3 POC `discovery.py` files | Eval **`34/34`**, MAF **`6/6`**, CrewAI **`9/9`**, AutoGen **`10/10`** | **FIXED** |
| **P1-4** | **P1** | Groq preflight false `403` (`urllib` missing `User-Agent`) | Added `User-Agent: TravelGenie-Eval/1.0` in `providers.py` | Live `preflight --provider groq --remote` → `available` | **FIXED** |
| **P1-7** | **P1** | Google Geocoding masked `REQUEST_DENIED` as `address_not_found` | Explicit status mapping in `google_geocoding.py` | `test_remediation_regressions.py` (3 statuses) | **FIXED** |
| **P1-8** | **P1** | `pending_modifications` rolled back `expired`/`stale` on raise | `_confirm_modification_tx()` commits terminal state before re-raising `409` | `test_pending_modification_recovery.py` PASS (`13/13`) | **FIXED** |
| **P2-1** | **P2** | `openai/gpt-oss-20b` returned `""` at `max_tokens=40` | `max_tokens >= 256` floor in `groq.py` | Live `max_output_tokens=40` → `'Mumbai'` | **FIXED** |
| **P2-2** | **P2** | Ollama conflated `"completion"` with `structured_output: true` | Set `structured_output: None` in `providers.py` | `test_provider_configuration.py` PASS | **FIXED** |
| **P2-3** | **P2** | `--dry-run` overwrote `results/latest.json` | Skip write when `output_path is None` in `controller.py` | Code verified | **FIXED** |
| **P2-4** | **P2** | `mcp_server_failure` marked `live_eligible: true` | Set `false` in `scenarios.json` | Preflight lists `8` scenarios + test PASS | **FIXED** |
| **P2-5** | **P2** | 80 duplicate hotel-name groups in `catalog_hotels` | `DISTINCT ON` dedupe in `catalog_db.py:query_hotels()` | Live Hyderabad hotels **`8/8` unique** | **FIXED** *(no DB delete)* |
| **P2-6/7, P3-1/4** | **P2/P3** | Mobile overlaps, missing Multi-City reorder, drawer scroll/contrast | Targeted edits in `LandingPage.tsx` & `ChitraguptDock.tsx` | `typecheck` + `build` EXIT `0` | **FIXED** *(needs visual re-check)* |

## Remaining Open Items (Pending User Action / Future Milestones)
| ID | Priority | Issue | Minimal Fix / Action | Complexity |
| :-: | :---: | :--- | :--- | :---: |
| **EXT-1** | **P0** | Rotate exposed **`SERPAPI_API_KEY`** | Rotate in SerpApi dashboard & update `.env` | User action |
| **EXT-2** | **P1** | **Razorpay test key `HTTP 400 Access Denied`** | Verify/regenerate active `rzp_test_...` pair in Razorpay Dashboard | User action |
| **EXT-3** | **P1** | **SerpApi Free Plan `0 / 250` quota exhausted** | Wait for monthly reset or upgrade plan | User action |
| **EXT-4** | **P1** | **Google Geocoding/Maps GCP Billing disabled** | Enable billing on GCP project if live Google Maps/Geocoding wanted | User action |
| **EXT-5** | **P1** | Set `CHITRAGUPT_GUEST_SESSION_SECRET` in local `.env` | Add 32+ byte random string to `.env` | User action |
| **P2-OPT** | **P2** | `optimize_for == "fastest"` is a no-op (`range(0)`) in `optimization.py:410` | Upweight `travel_terms` relative to `distance_terms` when `"fastest"` | Low |
| **P2-8** | **P2** | Local PG `17.3` lacks `pgvector` & `postgis` C extensions | Install extensions or update README wording explicitly | Low |
| **P2-9** | **P2** | No frontend unit tests / ESLint | Add Vitest + Testing Library + ESLint | Medium |
| **P2-10** | **P2** | 88 stale duplicate legacy rows physically in `travel_genie_catalog.catalog_hotels` | Optional authorized SQL cleanup once backed up | Low |
| **P2-11** | **P2** | Eval harness blocks `llama3:latest` on unused `function_calling` & lacks `N>=3` benchmark | Make `tools` optional for prompt-only runs or default to `llama3.2:latest`; add multi-repeat runner | Medium |
| **P3-TEST** | **P3** | Stale test assertion `tests/test_ollama_provider.py:317` expects old `P1-1` bug (`ollama.default_model == settings.llm_model`) | Update assertion to expect `'llama3.2:latest'` when `settings.llm_provider != 'ollama'` (`421/421` green!) | Low |
| **P3-2/3/5** | **P3** | `8` form fields missing `id`/`name`; generic chips for landlocked cities; bundle >1.2 MB; re-capture mobile Chrome | Targeted frontend polish + `React.lazy()` code splitting | Low |
