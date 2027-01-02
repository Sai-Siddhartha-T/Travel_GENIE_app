# PII Redaction Security Audit (`reports/PII_REDACTION_SECURITY_AUDIT.md`)

**Central sanitizer:** `redact_pii_recursive()` & `redact_sensitive_text()` in [`backend/app/core/logging.py`](file:///d:/Travel-Genie/backend/app/core/logging.py).

## Coverage Matrix
| Pattern / Key | Key-Based? | Value-Based Regex? | Tested? |
| :--- | :---: | :---: | :---: |
| Query params (`api_key`, `key`, `token`, `access_token`, `secret`, `signature`, `auth`) | Yes | Yes | **PASS** |
| Bearer tokens (`Bearer <jwt/token>`) | Yes | Yes | **PASS** |
| API key prefixes (`AIza...`, `gsk_...`, `rzp_test_...`, `rzp_live_...`, `sk-lf-...`, `pk-lf-...`, `sk-...`) | Yes | Yes | **PASS** |
| Email addresses | Yes | Yes | **PASS** |
| Indian mobile numbers (`+91`, 10-digit `[6-9]`) | Yes | Yes | **PASS** |
| PAN (`[A-Z]{5}\d{4}[A-Z]`) | Yes | Yes | **PASS** |
| Aadhaar (`\d{4}[\s-]?\d{4}[\s-]?\d{4}` / 12-digit) | Yes | Yes | **PASS** |
| Passwords, cookies, passport, card_number, cvv, dob, address | Yes (dict/nested list/tuple) | Partial | **PASS (key-based)** |

## Enforcement Points
- `JsonFormatter` + `SecretRedactionFilter` (`logging.py`) + silenced `httpx`, `httpx2`, `httpcore` loggers (`WARNING`).
- `RingBufferSpanExporter` + `traced_span()` (`observability.py`) — redacts before storing or exporting spans.
- `append_domain_event()` (`trip_events.py`) — redacts before persisting `payload_json`.
- `execute_a2a_task()` (`a2a_routes.py`) — redacts returned artifact payloads.
- `_sanitize_value()` (`chitragupt_tools.py`) — recursively redacts dicts, lists, and tuples in `ChitraguptToolAuditLog`.

## Remaining Gaps
- **Value-based false positives:** Generic 12-digit numbers (e.g., long order/timestamp integers) could match `_AADHAAR_RE` inside free-text strings.
- **Not externally verified:** Langfuse/LangSmith/OTLP outbound exporters are unconfigured locally (`UNSET` keys).
- **Status:** **Implemented + Automated-test verified (`test_value_based_pii_redaction_in_innocent_fields`, `test_otel_traced_span_captures_and_redacts_pii`, `test_p0_1_secret_redaction_and_noisy_logger_silencing`).**
