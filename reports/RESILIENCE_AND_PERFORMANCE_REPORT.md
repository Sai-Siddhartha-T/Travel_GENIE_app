# Resilience & Performance Report (`reports/RESILIENCE_AND_PERFORMANCE_REPORT.md`)

## Verified Runtime Behavior (`main` @ `8bd33ad9` + hardening edits)
| Component | Mechanism | Limitation / Single Point of Failure |
| :--- | :--- | :--- |
| **OTel Span Ring Buffer** | Thread-safe `deque(maxlen=200)` (`RingBufferSpanExporter`) | **Volatile in-memory** — lost on process restart, capped at 200 spans; not durable storage (enable OTLP exporter for persistence) |
| **Durable Event Log** | PostgreSQL `17.3` `trip_domain_events` (`UNIQUE idempotency_key`, `ON CONFLICT DO NOTHING`) | **5× concurrent duplicate append test PASSED** (1 row persisted); live SSE push still uses in-memory queues |
| **A2A Guards** | `16 KB` payload cap (`413`), `60 req/min` rate limit (`429`), `300s` replay cache (`409`) | In-memory caches are single-worker; persist `task_id` in PG for horizontal scaling |
| **Sandbox & Browser** | AST node cap (`64`), expr length (`500`), output cap (`8192` chars), explicit disabled flags | No remote E2B/Browserbase latency measured (unconfigured) |
| **LLM Providers** | Gemini (`2,858 ms`), Groq (`2,392 ms`, `>=256` floor), Ollama (`17,746 ms` cold / `2,938 ms` warm) | Single-call connectivity probes only |
| **FastAPI Baseline** | `/health` `1.13 ms`, `/ready` `17.07 ms`, `/destinations` `3.94–8.34 ms` warm | Single uvicorn worker; load/soak/p95/p99 multi-user tests **NOT RUN** |

## Status
- **Automated-test verified:** Concurrent duplicate event idempotency, A2A rate-limit/replay/size limits, sandbox output bounds.
- **Not tested:** High-concurrency load/soak testing, OS `SIGKILL` mid-commit crash recovery, cross-worker `LISTEN trip_events` forwarding, slow OTLP exporter backpressure.
