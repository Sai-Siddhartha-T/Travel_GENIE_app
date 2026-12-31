---
description: Travel-Genie CHITRAGUPT architecture, UI glass parity, HITL safety, and 20-city invariants.
---

# Travel-Genie CHITRAGUPT Invariants

1. **Ultra-Transparent Glass Parity**: Keep all Chitragupt cards, pills, and empty states aligned with `.tg-glass-card` (`rgba(255,255,255,0.28)`, `blur(10px) saturate(140%)`, crisp `border-white/60`, dark `#020617` ink). Never reintroduce opaque/milky overrides.
2. **Strict HITL Financial & Ride Safety**: `approve_itinerary`, `authorize_booking`, `initiate_payment`, and `prepare_ola_ride` must always pause for explicit user confirmation using single-use hashed tokens. Never use detected emotion or urgency as authorization.
3. **Checkpoint Stop Rule**: When walking Plan & Launch interactively, answering a single checkpoint updates only that field and pauses at the next checkpoint (e.g., `misc_budget` pauses at `Places`; `auto_fill_places` pauses at `Review`). Only auto-chain `launch_plan_and_orchestrate` when all details arrive together or the user explicitly says `"create trip"` / `"launch"`.
4. **Provenance & Fallback Honesty**: Curated attraction fallbacks must use `source="curated_city_catalog"` (matching `ALLOWED_ATTRACTION_SOURCES`) and run only outside `ENVIRONMENT=test` so unit tests asserting `no_attractions` keep passing.
5. **City & Alias Parity**: Whenever updating city landmarks or tools, keep all 20 backend catalog cities plus Discover OS aliases (`Manali`, `Pondicherry`/`Puducherry`, `Srinagar`, `Mysore`/`Mysuru`, `Bangalore`/`Bengaluru`) synchronized.
6. **Input Parsing Safety**: Numeric regex extractors must start with `\d` (never `[\d,]+`) and verify `.isdigit()` before calling `int()`.
7. **Secret Hygiene**: Never place `GEMINI_API_KEY`, `GROQ_API_KEY`, or `RAZORPAY_KEY_SECRET` in `frontend/src` or print `.env` values. Use short-lived backend-minted ephemeral tokens for Gemini Live 1.
8. **Live API Surface**: `google-genai 3.7.0` uses the **Live Interactions API** (`client.interactions.create` + `auth_tokens.create`, `api_version="v1beta"`, lowercase `thinking_level`). Do not mix legacy `BidiGenerateContent` uppercase formats into Interactions calls.
