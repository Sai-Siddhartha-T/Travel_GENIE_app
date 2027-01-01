# Backend, Database & Security Audit (`reports/BACKEND-DATABASE-SECURITY-AUDIT.md`)

**Baseline:** `main` @ `edaa387d` (post-remediation from `90831ac8`)

## 1. API Layer Findings
- FastAPI `0.162.7` mounts routers lazily (`app.routes` reports 6 top-level entries: 4 built-in + 2 `_IncludedRouter`), resolving all REST and SSE endpoints cleanly at runtime.
- Live `:8000` verification: `/health` (`200`), `/ready` (`200`), `/api/v1/destinations` (`200`, `50` items), `/api/v1/destinations/parity` (`200`), `/api/chitragupt/brain/status` (`200`), `/api/chitragupt/memory` (`401` unauthenticated), `/api/v1/catalog/{hotels,food,travel-modes}` (`200`), `/api/flights/search` (`200` fallback on SerpApi `429`).
- **Fixed in `edaa387d` (`P1-8`):** `routes.py:_confirm_modification_tx()` previously rolled back `pm.status = "expired"` / `"stale"` when raising `PendingModificationError` inside `session.begin()`. Now commits terminal state before re-raising `409`.
- **Gap:** Rate limiting is not uniformly enforced across public catalog/flight search endpoints beyond guest session scoping; full user login/RBAC is **NOT IMPLEMENTED** (uses per-trip `X-Trip-Access-Token` and `X-Chitragupt-Session-Token`).

## 2. Database & Migration Findings
- Dual PostgreSQL `17.3` databases (`travel_genie` @ Alembic **`0016 (head)`**, `travel_genie_catalog`, `travel_genie_test`).
- **Extension Gap:** Both DBs contain only `[('plpgsql', '1.0')]` — **no `pgvector`, no `postgis`**. `catalog_db.py` falls back silently to `DOUBLE PRECISION[]`.
- **Fixed in `edaa387d` (`P2-5`):** `catalog_hotels` had `488` rows with **`80` duplicate `(city_id, hotel_name)` groups** across legacy (`hotel-{city}-{tier}`) and current (`hotel-{city}-{idx}-{tier}`) IDs. `query_hotels()` now deduplicates via `DISTINCT ON (LOWER(city_id), LOWER(hotel_name))` (`8/8` unique for Hyderabad). **Note:** 88 stale legacy rows remain physically in `travel_genie_catalog` (no `DELETE` performed without explicit user consent).
- **Data Integrity Strengths:** Stable `visit_id` diffing, `409` stale-version guard on replans, `202` preview gate on direct multi-city route edits, 2-TX claim/lease outbox (`FOR UPDATE SKIP LOCKED`), tenant-scoped `owner_profile_id` on Chitragupt memories/behavior.

## 3. Reliability Findings
- **Fixed in `edaa387d` (`P1-1`):** `llm/registry.py` previously bled `LLM_MODEL=gemini-3.5-flash-lite` into Groq (`404`) and Ollama. Per-provider defaults are now enforced (`openai/gpt-oss-20b`, `llama3.2:latest`).
- **Fixed in `edaa387d` (`P2-1`):** `GroqLLMProvider._build_body()` enforces `max_tokens >= 256` on `gpt-oss` models so reasoning tokens do not consume the entire output budget.
- **Fixed in `edaa387d` (`P1-7`):** `GoogleGeocodingProvider` now maps `REQUEST_DENIED` → `geocoding_billing_or_auth_required` and `OVER_QUERY_LIMIT` → `provider_rate_limited` instead of `address_not_found`.
- **Remaining:** `trip_events.py` SSE uses in-memory subscriber queues (single-worker only; multi-worker deployment would require Redis Pub/Sub or PG `LISTEN/NOTIFY`).

## 4. Security Findings

| ID | Issue | Evidence | Severity | Status |
| :--- | :--- | :--- | :---: | :---: |
| **P0-1** | `httpx` INFO logging leaked raw `SERPAPI_API_KEY` in live FastAPI & MCP subprocesses | `task-6534.log`, `task-6555.log`, `task-6589.log` | **Critical** | **Code FIXED (`edaa387d`) — `LOG_API_KEY_LEAK_COUNT: 0`**; **user must rotate `SERPAPI_API_KEY`** |
| **P1-2** | HITL confirmation token signing fell back from unset `CHITRAGUPT_GUEST_SESSION_SECRET` to `RAZORPAY_KEY_SECRET` to `"chitragupt-local-hitl"` | `chitragupt_tools.py:146-151` | **High** | **Code FIXED (`edaa387d`)**; configure `CHITRAGUPT_GUEST_SESSION_SECRET` in `.env` |
| **S-03** | `runtime.py:91` interpolates table name into `SELECT 1 FROM {table} LIMIT 1` | Static scan `task-6561.log` | **Low** | Static internal table list only; verify allowlist before exposing dynamically |
| **S-04** | No user accounts / RBAC / login flow | Guest tokens only (`X-Trip-Access-Token`, `X-Chitragupt-Session-Token`) | **Medium** | Architectural gap (single-owner/guest isolation passes) |
| **S-05** | Static scan (`eval`, `exec`, `pickle`, `yaml.load`, `shell=True`, `verify=False`, `dangerouslySetInnerHTML`, hardcoded secrets) | `task-6561.log`, `dist_AIza_count: 0`, `npm audit`: `0` high/critical | **None** | **PASS** |
