# Enterprise Stack Hardening Audit (`reports/ENTERPRISE_STACK_HARDENING_AUDIT.md`)

**Repository:** `Sai-Siddhartha-T/Travel_GENIE_app` (`d:\Travel-Genie`) · **Branch:** `main` · **Baseline:** `8bd33ad9` · **Date:** `2027-01-02`

## Executive Summary
Hardened the Enterprise Agentic Stack (A2A, ToolPolicy, PostgreSQL 17 durable events, PII redaction, OpenTelemetry, Sandbox/Browser adapters, and Playwright E2E structure) **without adding unnecessary infrastructure** (no Kafka, Redis, Neo4j, or Kubernetes) and **without weakening any security control**.

## Key Defects Discovered & Fixed
1. **ToolPolicy ↔ `TOOL_REGISTRY` enforcement gap (High):** `_execute_chitragupt_tool_inner()` checked `spec.requires_confirmation` directly instead of calling `authorize_tool_call()`, AND `prepare_booking_proposal` was heuristically misclassified as `financial` + `requires_confirmation=True` (`5` vs `4` mismatch). **Fixed:** Added explicit `prepare_booking_proposal` policy (`write`, `requires_confirmation=False`, `a2a_allowed=False`) and wired centralized `authorize_tool_call()` into `_execute_chitragupt_tool_inner()` → **zero drift across all 61 tools (`39` read, `19` write, `3` financial, `4` HITL-gated, `22` A2A-allowed)**.
2. **A2A abuse/replay gaps (High):** `a2a_routes.py` lacked payload-size caps, rate limiting, `task_id` replay protection, correlation IDs, and artifact PII redaction. **Fixed:** Added `16 KB` cap (`413`), sliding-window `60 req/min` per agent (`429`), `task_id` replay guard (`409`), `X-Request-ID` propagation, and `redact_pii_recursive()` on artifacts.
3. **Value-based PII redaction gap (High):** `redact_sensitive_text()` missed Bearer tokens, PAN, Aadhaar, and API key prefixes (`AIza...`, `gsk_...`, `rzp_...`, `sk-lf-...`, `pk-lf-...`, `sk-...`) inside innocent fields (`message`, `url`, `error`). **Fixed:** Added value-based regex scrubbing in `logging.py`.
4. **Sandbox output & feature-flag gaps (Medium):** `LocalRestrictedSandbox` lacked an output-size bound, and `E2BSandboxAdapter` / `BrowserbaseAdapter` lacked explicit `E2B_ENABLED` / `BROWSERBASE_ENABLED` flags. **Fixed:** Added `8192`-char output cap and explicit `enabled` + `state` (`disabled`/`degraded`/`configured`) reporting.
5. **Stale regression test (Low):** `tests/test_ollama_provider.py:317` still asserted the old `P1-1` bug (`ollama.default_model == 'gemini-3.5-flash-lite'`). **Fixed:** Updated to assert `'llama3.2:latest'` when `settings.llm_provider != 'ollama'`.

## Verification Summary
- **Backend hardening suite (`test_stack_hardening.py` + `test_enterprise_agentic_stack.py` + `test_ollama_provider.py` + `test_remediation_regressions.py`):** **`39 passed` (`62.85s`, `EXIT: 0`)**.
- **Frontend `typecheck` & `npm audit --omit=dev --audit-level=high`:** **`EXIT: 0`**, **`0` vulnerabilities**.
- **Live external services (E2B, Browserbase, Langfuse, LangSmith, OTLP):** **Not live-verified** — all corresponding credentials are `UNSET` in local `.env`.
