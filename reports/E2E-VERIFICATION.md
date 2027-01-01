# Browser E2E Verification (`reports/E2E-VERIFICATION.md`)

**Environment:** Live Vite frontend (`http://127.0.0.1:5173/`) + live FastAPI backend (`http://127.0.0.1:8000/`) · Browser subagent (`ca88df5a-441e-4c2c-8c56-0c0882c0b04d`).
**Recordings:** `recording.mp4`, `recording_2.mp4` under subagent artifact directory.
**Telemetry (`90831ac8` baseline Chrome run):** **`0` console errors, `0` console warnings, `100/100` network requests `200`/`304`**.

| # | Workflow | Expected | Actual | Console / Net | Status |
| :-: | :--- | :--- | :--- | :---: | :---: |
| 1 | Startup & Landing Page (Discover OS) | 50 cities load, centered hero, 4 landmark cards | Exact `50` destinations loaded (`GET /api/v1/destinations` `200`), 4 Pune WebP cards rendered cleanly | Clean | **PASS** |
| 2 | Browse 50 Indian Cities drawer | Search & category filter work | `50` buttons, `"Jaipur"` filtered to Jaipur, `"Beaches"` → `11` cities. **Pre-fix UX:** opened below fold, low pill contrast (**patched in `edaa387d`**, not yet re-captured in Chrome) | Clean | **PARTIAL** |
| 3 | Switch planning modes | All 3 modes update UI cleanly | `Explore One City`, `Multi-City Trip` (add `3→4`, remove `4→3`), `City to City` all worked. **Pre-fix gap:** Landing Page lacked reorder buttons (**patched in `edaa387d`**, not yet re-captured) | Clean | **PARTIAL** |
| 4 | `Pune → Hyderabad` 6-step wizard | Client-side nav (0 refresh), all 6 steps + AI Auto-Fill | Walked Steps 1–6 smoothly, AI Auto-Fill populated `12` stops, Review displayed summary | Clean | **PASS** |
| 5 | CHITRAGUPT dock + screen awareness | Reads exact live screen state | `"what is on my screen?"` SSE turn (`11,711 ms`, Gemini `200 OK`, `thinking_level: medium`) accurately reported Step 6 route, dates, travellers & budgets | Clean | **PASS** |
| 6 | CHITRAGUPT voice (`gemini-live-1`) | Live mic audio & barge-in | **NOT RUN** (headless browser QA lacks hardware microphone input) | — | **NOT RUN** |
| 7 | Auth / Login flows | User accounts & protected routes | **NOT IMPLEMENTED** (guest token model only; unauth `GET /api/chitragupt/memory` verified `401`) | — | **NOT IMPLEMENTED** |
| 8 | Live payment checkout (Razorpay) | Complete payment & ticket issue | **BLOCKED** (`rzp_test_...` returns `HTTP 400 Access Denied`) | — | **BLOCKED** |
| 9 | Google Maps live tiles | Interactive Google Map | Fallback built-in SVG map active (`VITE_GOOGLE_MAPS_BROWSER_API_KEY` empty; GCP billing disabled) | Clean | **PASS (SVG fallback)** |
| 10 | Mobile viewport (`390×844`) | No overlapping controls | **Pre-fix:** 2 overlaps (`Launch Trip OS` clipped cards; `CHITRAGUPT` pill crowded Swap). **Patched in `edaa387d`**, awaiting visual re-check | Clean | **PARTIAL** |
| 11 | Accessibility (DevTools) | Zero form-field warnings | 1 issue: `8` form fields missing `id`/`name` | Clean | **PARTIAL** |
| 12 | Post-fix live `:8000` API smoke (`edaa387d`) | Unique hotels, no log leak | `/ready` `200`, Hyderabad hotels **`8/8` unique**, `/api/flights/search` `200`, **`LOG_API_KEY_LEAK_COUNT: 0`** | Clean | **PASS** |
