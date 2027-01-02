# Langfuse Integration Report (`reports/LANGFUSE_INTEGRATION_REPORT.md`)

## Telemetry Ownership Boundary
- **OpenTelemetry (`1.45.3`):** Authoritative for **application-level distributed tracing** (FastAPI spans, Chitragupt tool spans, A2A task spans, PII-redacted ring buffer, optional OTLP export).
- **LangSmith (`0.16.8`):** Retained as opt-in (`LANGSMITH_TRACING=true` + `LANGSMITH_API_KEY`).
- **Langfuse:** Opt-in LLM/agent observability & evaluation hook (`LANGFUSE_ENABLED=true` + `LANGFUSE_PUBLIC_KEY` + `LANGFUSE_SECRET_KEY`).

## Current State (`2027-01-02`)
| Field | Value |
| :--- | :--- |
| **SDK Installed** | `langfuse`: **`False`** (not installed in `backend/.venv`) |
| **Config Keys (`.env`)** | `LANGFUSE_ENABLED`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, `LANGFUSE_HOST` = **`UNSET`** |
| **Live Verification** | **NOT TESTED (BLOCKED — SDK & credentials unset)** |
| **Offline Verification** | **PASS** — `configure_langfuse()` degrades gracefully without blocking startup or leaking keys |
| **PII Protection** | Shared `redact_pii_recursive()` scrubs emails, phones, PAN, Aadhaar, Bearer tokens, and key prefixes before any span storage/export |

## To Enable Live Langfuse Later
1. Install `langfuse` in `backend/.venv`.
2. Set `LANGFUSE_ENABLED=true`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_HOST` / `LANGFUSE_BASE_URL`.
3. Reuse `framework_evaluation/scenarios.json` (`8` live-eligible deterministic scenarios) for reproducible evaluation datasets.
