# Security Threat Model (`reports/SECURITY_THREAT_MODEL.md`)

| Threat | Attack Surface | Impact | Existing Mitigation | Remaining Gap | Severity | Test Evidence |
| :--- | :--- | :---: | :--- | :--- | :---: | :--- |
| **Secret leakage in logs/traces** | `httpx` URLs, OTel spans, exceptions | Critical | `httpx`/`httpx2`/`httpcore` → `WARNING`, `redact_pii_recursive()` (key + value regexes) | **User must rotate previously leaked `SERPAPI_API_KEY`** | **P0 (open user action)** | `LOG_API_KEY_LEAK_COUNT: 0`, `39/39` |
| **HITL approval bypass** | Direct tool call, A2A, forged/replayed token | High | Centralized `authorize_tool_call()`, atomic TX A burn, CSPRNG secret (no Razorpay reuse) | Set `CHITRAGUPT_GUEST_SESSION_SECRET` in `.env` | **P1 (env)** | `39/39`, `403`/`409` verified |
| **A2A abuse / replay / flooding** | `POST /api/a2a/tasks` | High | `hmac.compare_digest` key check, 3-skill allowlist, `16 KB` cap, `409` replay, `60/min` rate limit | In-memory RL/replay caches (single-worker); set `A2A_API_KEY` | **P2** | `test_a2a_auth_replay_size_and_rate_limit` |
| **Cross-user data access (IDOR)** | Chitragupt memory, trips, events | High | `owner_profile_id` isolation, `X-Trip-Access-Token`, unauth `401` | Full user login/RBAC `NOT IMPLEMENTED` | **P1 (multi-user)** | Live `401` + 2-user isolation tests |
| **Sandbox escape / DoS** | `LocalRestrictedSandbox` | High | Pure AST allowlist (no imports/attrs/IO), `64` nodes, `500` chars, `8192` output cap | E2B remote microVM not yet installed/configured | **P2** | `test_sandbox_output_limit_and_feature_flags` |
| **Unauthorized browser actions** | `BrowserbaseAdapter` / deep links | High | `https`/`http`/`olacabs` scheme check, `requires_user_action: True`, Browserbase disabled by default | No live Browserbase session recording tests | **P2** | `test_sandbox_and_browser_adapters` |
| **Duplicate financial execution** | Retries / concurrent approvals | High | 2-TX `booking_outbox.py` lease + `idempotency_key` unique constraints | Live Razorpay key currently `400 Access Denied` | **P1 (external)** | `test_booking_foundation.py`, `5×` concurrent event test |
| **PII false positives in free text** | `_AADHAAR_RE` 12-digit matcher | Low | Structured key + value redaction | Generic 12-digit IDs may be over-redacted in prose | **P3** | Noted |
| **Prompt injection** | User/web text → CHITRAGUPT | Medium | Strict Pydantic arg validation + centralized `ToolPolicy` + HITL gates | No dedicated adversarial prompt-injection eval suite yet | **P2** | Tracked in roadmap |
