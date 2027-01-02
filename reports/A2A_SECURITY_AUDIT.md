# A2A Protocol Security Audit (`reports/A2A_SECURITY_AUDIT.md`)

**Endpoints:** `GET /.well-known/agent.json` · `POST /api/a2a/tasks` ([`a2a_routes.py`](file:///d:/Travel-Genie/backend/app/api/a2a_routes.py))

## Controls Implemented & Tested
| Control | Implementation | Test Result |
| :--- | :--- | :---: |
| **Authentication** | `X-A2A-API-Key` constant-time `hmac.compare_digest()`; **fail-closed `503`** in production if unset | **`401` PASS** |
| **Authorization & Policy** | Explicit 3-skill read-only allowlist (`search_destinations`, `estimate_multi_city_route`, `lookup_destination`) + `authorize_tool_call(..., from_a2a=True)` | **`403` PASS** (`initiate_payment`, `authorize_booking`, `approve_itinerary`, `delete_everything`) |
| **Payload size limit** | `_MAX_A2A_PAYLOAD_BYTES = 16 KB` | **`413` PASS** |
| **Replay protection** | Bounded TTL cache (`300s`, max `2000` IDs) rejecting duplicate `task_id` | **`409` PASS** |
| **Rate limiting** | Sliding window `60 req/min` per `X-A2A-Agent-Id` / client IP | **`429` PASS** |
| **Correlation ID** | Echoes `X-Request-ID` (or `task_id`) into response + OTel span | **PASS (`corr-123`)** |
| **PII redaction** | `redact_pii_recursive()` on returned artifact payloads | **PASS** |

## Limitations
- Rate-limit and replay caches are in-memory (single-worker); multi-worker production deployment should persist `task_id` uniqueness in PostgreSQL.
- `A2A_API_KEY` is `UNSET` in local `.env` (dev open / prod fail-closed).
- **Status:** **Implemented + Automated-test verified (`test_a2a_auth_replay_size_and_rate_limit`) + Live local `:8000` verified.**
