# CHITRAGUPT Complete Audit (`reports/CHITRAGUPT-AUDIT.md`)

**Baseline:** `main` @ `edaa387d` · **Identity:** `GENIE — CHITRAGUPT` (Persistent, voice/text, screen-aware operating control plane)

## 1. Tool Registry Inventory (`TOOL_REGISTRY`)
- **Total registered tools:** **`61`** (verified live via `app.services.chitragupt_tools.TOOL_REGISTRY` in `task-6810.log`).
- **HITL-gated (`requires_confirmation: true`):** **`4` tools** — `approve_itinerary`, `authorize_booking`, `initiate_payment`, `prepare_ola_ride`.
- **Other categories:** Trip management, discovery (destinations, attractions, hotels, restaurants, transport, cabs, routes), itinerary generation/editing/replanning (`chitragupt_platform_tools.py`), screen-awareness & UI control (`chitragupt_screen_tools.py`, `7` tools), memory & brain search (`chitragupt_brain.py`), booking proposal/status.
- **Note:** `ToolSpec` does not populate a uniform `category` metadata field (`BY_CAT: {'?': 61}` in runtime introspection) — adding explicit `category`, `side_effect_level`, `idempotent`, and `permission_scope` metadata is recommended for Travel Genie 2.0 Upgrade B.

## 2. Interaction Modes & Live Verification
| Capability | Implementation | Verification Evidence | Status |
| :--- | :--- | :--- | :---: |
| **Text + SSE streaming** | `POST /api/chitragupt/command/stream` | Live Chrome E2E (`200`, `58.58 ms` first byte, `11,711 ms` total turn via `gemini-3.5-flash-lite`) | **PASS** |
| **Automatic thinking-level orchestration** | `thinking_level_selector.py` (`minimal`/`low`/`medium`/`high`) | `test_thinking_level_selector.py` + live SSE badge (`medium`) | **PASS** |
| **Live screen awareness & ACK loop** | `screenState.ts` + `chitragupt_screen_tools.py` (7 tools) | Live Chrome: `"what is on my screen?"` reported exact Step 6 state, route (`Pune → Hyderabad`), dates, travellers & budgets | **PASS** |
| **Voice (`gemini-live-1`)** | `chitragupt_live.py` (ephemeral session tokens, v1beta) | `gemini-live-1` listed in live Gemini API (`True`); live browser mic WebRTC audio NOT exercised in headless QA | **PARTIAL** |
| **Memory & tenant isolation** | `chitragupt_memory.py` (`owner_profile_id`) | Live `:8000`: unauth `GET /api/chitragupt/memory` → **`401`**, `/brain/status` → `learned_habits: {}`; pytest 2-user isolation passes | **PASS** |
| **Embedding quality (memory recall)** | `compute_semantic_embedding(text, dim=24)` | **24-dim SHA-256 token-hash vector**, NOT a neural semantic embedding model (exact/lexical overlap only, misses synonyms!) | **PARTIAL** |
| **HITL single-use confirmation** | `POST /api/chitragupt/confirm` (TX A atomic burn) | Pytest-verified (`403` forged, `409` replay, `consumed_failed`); **P1-2 fixed in `edaa387d`** (no longer reuses `RAZORPAY_KEY_SECRET`) | **PASS (code fixed; set `.env` secret)** |
| **Multi-LLM Brain failover** | `chitragupt_brain.py` + `llm/registry.py` | **P1-1 fixed in `edaa387d`** — `default_registry.resolve('groq')` now hits `openai/gpt-oss-20b` → `'Mumbai'` | **PASS** |
| **Audit-log sanitization** | `_sanitize_value()` recursive dict + list/tuple | Recursively redacts nested passenger/ID/payment fields in lists & dicts (`992ab420`) | **PASS** |
| **Ola cab deep-link booking (HITL)** | `prepare_ola_ride`, `ask_ola_destination` | Pytest-verified HITL gate (`test_connected_os_and_brain.py`) | **PASS** |

## 3. Gaps & Weaknesses
1. **Lexical-only memory embeddings:** `dim=24` SHA-256 hashing cannot understand semantic similarity (e.g., `"relaxing hill station"` vs `"peaceful mountain retreat"`).
2. **No uniform `ToolSpec` permission/side-effect metadata:** Tools lack declarative `category`, `idempotent`, and `risk_tier` attributes.
3. **No live mic/barge-in WebRTC verification** in automated browser QA.
4. **In-memory cross-turn state vs persistent typed Travel Command Language** (addressed in Travel Genie 2.0 Flagship 5).
5. **Local `.env` lacks `CHITRAGUPT_GUEST_SESSION_SECRET`** (uses ephemeral CSPRNG secret in dev/test; fails fast in production).
