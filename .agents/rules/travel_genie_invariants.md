---
description: Travel-Genie architecture, CHITRAGUPT, 50-destination parity, CI, OR-Tools, provider, and UI invariants.
---

# Travel-Genie CHITRAGUPT Invariants

1. **Ultra-Transparent Glass Parity**: Keep all Chitragupt cards, pills, and empty states aligned with `.tg-glass-card` (`rgba(255,255,255,0.28)`, `blur(10px) saturate(140%)`, crisp `border-white/60`, dark `#020617` ink). Never reintroduce opaque/milky overrides.
2. **Strict HITL Financial & Ride Safety**: `approve_itinerary`, `authorize_booking`, `initiate_payment`, and `prepare_ola_ride` must always pause for explicit user confirmation using single-use hashed tokens. Never use detected emotion or urgency as authorization.
3. **Checkpoint Stop Rule**: When walking Plan & Launch interactively, answering a single checkpoint updates only that field and pauses at the next checkpoint (e.g., `misc_budget` pauses at `Places`; `auto_fill_places` pauses at `Review`). Only auto-chain `launch_plan_and_orchestrate` when all details arrive together or the user explicitly says `"create trip"` / `"launch"`.
4. **Provenance & Fallback Honesty**: Curated attraction fallbacks must use `source="curated_city_catalog"` (matching `ALLOWED_ATTRACTION_SOURCES`) and run only outside `ENVIRONMENT=test` so unit tests asserting `no_attractions` keep passing.
5. **50-Destination Single-Registry Parity**: All planning, validation (`services/validation.py`), attraction catalogs (`CITY_FAMOUS_ATTRACTIONS`), food catalogs (`CITY_FOOD_CURATED`), catalog DB seeding (`catalog_seed_data.py`), and frontend `cities.ts` must derive from or stay synchronized with the canonical **50-destination registry** (`FIFTY_DESTINATIONS` / `CANONICAL_DESTINATIONS`). Match keys by canonical `id` (e.g., `"mysore"`, not `"mysuru"`).
6. **Input Parsing Safety**: Numeric regex extractors must start with `\d` (never `[\d,]+`) and verify `.isdigit()` before calling `int()`.
7. **Secret Hygiene**: Never place `GEMINI_API_KEY`, `GROQ_API_KEY`, or `RAZORPAY_KEY_SECRET` in `frontend/src` or print `.env` values. Use short-lived backend-minted ephemeral tokens for Gemini Live 1.
8. **Live API Surface**: `google-genai 3.7.0` uses the **Live Interactions API** (`client.interactions.create` + `auth_tokens.create`, `api_version="v1beta"`, lowercase `thinking_level`). Do not mix legacy `BidiGenerateContent` uppercase formats into Interactions calls.
9. **CI Shared-DB & Fresh-Seed Verification**: GitHub Actions points `CATALOG_DATABASE_URL` to `travel_genie_test`. When changing catalog seeding or DB tests, verify with `$env:CATALOG_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:5432/travel_genie_test"` and keep `catalog_*` tables excluded from `conftest.py`'s per-test `TRUNCATE`. For migration backfill tests that downgrade past `0015`, insert legacy rows with raw SQL matching that revision's schema rather than the `head` ORM model.
10. **OR-Tools CP-SAT Return Check**: Always check `res.solver_optimality in ("optimal", "feasible")` (not `res.status`), because `optimize_itinerary()` returns `status="conditional"` whenever landmark opening hours are `not_verified`.
11. **Verified Provider & MCP 2.x Signatures**:
    - `OpenRouteService.matrix(MatrixInput(...))` (not `compute_matrix`).
    - `SerpApiPlacesProvider(api_key=...).search(destination, interests, category, bounds, page_token)`.
    - `GoogleGeocodingProvider(api_key=...).geocode(address)`.
    - `estimate_leg_transport()` returns keys `origin_name` and `destination_name` (not `from_name`/`to_name`).
    - `mcp` 2.x uses `from mcp.server.mcpserver import MCPServer` (renamed from `FastMCP`) and `CallToolResult(structured_content=...)` on Python side.
12. **Curated Photo Asset Fetching**: Prefer `en.wikipedia.org/w/api.php` (`prop=pageimages`) over Commons CirrusSearch (which frequently returns `cirrussearch-too-busy-error`), filter out SVGs/maps/logos, convert to WebP via Pillow, keep `provenance.json` updated, and store `public/cities/<id>/place-1..4.webp` + `src/assets/cities/<id>/hero.webp`.
13. **Zero-Jargon UI & Alignment**: Never display internal framework names (`OR-Tools`, `CP-SAT`, `LangGraph`, `AutoGen`, `SerpApi`, `HITL`, `PostgreSQL`) in visible user-facing UI text; run a grep check across `frontend/src/` after UI edits. Keep Landing Page hero cards centered (`mx-auto w-full max-w-4xl text-center`) to align with the mode switcher and command bar.
14. **Pre-Edit Git State Check**: Always inspect `git status --short`, `git branch -vv`, and `git log -n 5 --oneline` before editing after long tasks or external user merges, and never push directly to `main` or rewrite history automatically.
