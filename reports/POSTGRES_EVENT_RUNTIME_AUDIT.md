# PostgreSQL 17 Durable Event Runtime Audit (`reports/POSTGRES_EVENT_RUNTIME_AUDIT.md`)

**Components:** `trip_domain_event.py`, `trip_events.py`, Alembic `0017` (`trip_domain_events` table, `revision = "0017"`, `down_revision = "0016"`).

## Guarantees & Delivery Semantics
- **Source of truth:** PostgreSQL `17.3` table `trip_domain_events` (append-only, FK `trips.id ON DELETE CASCADE`, unique `idempotency_key`, index `(trip_id, created_at)`).
- **Delivery semantic:** **At-least-once notification (`pg_notify('trip_events', ...)`), with idempotent DB persistence (`ON CONFLICT (idempotency_key) DO NOTHING`).** `LISTEN/NOTIFY` is strictly a wake-up signal, NOT a durable broker.
- **PII protection:** `append_domain_event()` runs `redact_pii_recursive()` before persistence **and** emits minimal routing JSON (`trip_id`, `event_type`, `id`) in `pg_notify`.
- **Ownership:** `GET /api/v1/trips/{trip_id}/events/history` enforces `_require_trip_access(request, trip)` (`X-Trip-Access-Token`).

## Verified Concurrency & Replay Tests
- **`test_durable_domain_events_idempotent_append_and_replay`:** Duplicate sequential appends return the exact same event `id` (`idempotent_replay: True`), redact emails, and replay cleanly (`len == 1`).
- **`test_concurrent_duplicate_domain_event_appends` (`asyncio.gather` × 5):** Five simultaneous producers with the same `idempotency_key` yield **exactly 1 DB row**, **1 `idempotent_replay=False`**, and **4 `idempotent_replay=True`**.

## Remaining Limitations (Honest Assessment)
- **Live SSE stream (`subscribe_trip_events`):** Still uses in-memory per-process queues for push delivery; cross-worker push requires wiring a background `LISTEN trip_events` loop forwarding to local queues (replay via `/events/history` already works across workers!).
- **Not tested:** Simulated OS-level `SIGKILL` mid-commit crash recovery against a separate PG worker process.
- **Status:** **Implemented + Automated-test verified (concurrent idempotency & replay) · Partially verified (cross-worker push listener pending).**
