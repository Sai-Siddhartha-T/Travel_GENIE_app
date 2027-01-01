# Real Provider Verification (`reports/REAL-PROVIDER-VERIFICATION.md`)

**Strictly separating:** (A) Application-level native adapters, (B) Evaluation harness OpenAI-compatible wrappers, (C) Mocked unit tests, (D) Live single-call connectivity probes, and (E) Multi-scenario cross-framework benchmarks.

> Single-call probes (`"Capital of Maharashtra?"`) verify **live reachability, auth, model validity, latency, and JSON parsing only** — they are **NOT** statistical benchmarks.

## 1. Live Provider Probe Results (`2027-01-01`)

| Provider | Surface | Model | Text Result | Latency (ms) | Tokens (in/out) | Structured JSON (`CapAns`) | JSON ms | Status |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- | :---: | :---: |
| **Gemini** | Native app adapter (`default_registry.resolve('gemini')`) | `gemini-3.5-flash-lite` | `'Mumbai.'` | `2,858` | `13 / 2` | `{'capital': 'Mumbai', 'state': 'Maharashtra'}` | `1,938` | **PASS** |
| **Gemini** | Live Chrome CHITRAGUPT SSE turn | `gemini-3.5-flash-lite` | Exact Step 6 readout | `11,711` (turn) | — | — | — | **PASS** |
| **Groq** | Direct OpenAI-compat (`max_tokens=40`) | `openai/gpt-oss-20b` | `''` *(reasoning tokens exhausted cap)* | `1,596` | `86 / 40` | — | — | **PASS (fixed `>=256`)** |
| **Groq** | Direct OpenAI-compat (`max_tokens=256`) | `openai/gpt-oss-20b` | `'Mumbai.'` | `2,392` | `86 / 73` | `{'capital': 'Mumbai', 'state': 'Maharashtra'}` | `2,156` | **PASS** |
| **Groq** | Post-fix app adapter (`default_registry.resolve('groq')`, `max_tokens=40`) | `openai/gpt-oss-20b` | `'Mumbai'` *(pre-fix was `HTTP 404`!)* | — | — | — | — | **PASS (`edaa387d`)** |
| **Ollama** | Direct local `/api/chat` (`0.40.26`) | `llama3:latest` | `'Mumbai'` | `17,746` *(cold)* | `27 / 3` | `{'capital': 'Mumbai', 'state': 'Maharashtra'}` | `2,938` *(warm)* | **PASS** |
| **Ollama** | Pre-fix app adapter (`registry.py`) | `gemini-3.5-flash-lite` *(bug)* | — | — | — | — | — | **FIXED (`llama3.2:latest`)** |

## 2. Model-List Metadata Verification
- **Gemini (`HTTP 200`, `75` models):** `gemini-3.8-flash`: `True`, `gemini-3.6-flash`: `True`, `gemini-3.5-flash-lite`: `True`, `gemini-live-1`: `True`, `gemini-2.5-flash`: `True`, `gemini-2.0-flash`: `False`.
- **Groq (`HTTP 200`, `11` models via `httpx` & post-fix preflight):** `openai/gpt-oss-120b`: `True`, `openai/gpt-oss-20b`: `True`. Post-fix `preflight --provider groq --remote` returns `available` for both (no longer `403 error code: 1010`), blocked only by `free_tier_account_confirmation_required`.
- **Ollama (`/api/tags`, `/api/show`):** `llama3:latest` (`4.34 GB`, `['completion']` — no `'tools'`), `llama3.2:latest` (`1.88 GB`, `['completion', 'tools']`), plus `mistral:latest`, `phi3:latest`, `deepseek-r1:1.5b`, `gemma3:270m`, cloud tags.

## 3. Cross-Provider Controlled Evaluation Status
- **Status:** **NOT RUN** (sample size `N = 1` connectivity probe only; **no** statistical comparison, cost comparison, hallucination rate, or tool-call accuracy benchmark executed).
- **Why blocked:** `GEMINI_FREE_TIER_CONFIRMED` and `GROQ_FREE_TIER_CONFIRMED` are unset; `llama3:latest` lacks reported `'tools'` capability for the eval harness gate; Gemini `model_prices` is unconfigured in `config.yaml`.
