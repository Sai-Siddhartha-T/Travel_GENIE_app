# Performance & Reliability Audit (`reports/PERFORMANCE-RELIABILITY-AUDIT.md`)

**Baseline:** `main` @ `edaa387d` · Windows 11 local dev machine (single uvicorn worker, PG `17.3`). **No synthetic/invented numbers.**

## 1. Measured Latencies (`task-6555.log`, `task-6501.log`, `task-6516.log`, `task-6541.log`, `task-6753.log`)

| Operation | Cold / First (ms) | Warm / Cached (ms) | Notes |
| :--- | :---: | :---: | :--- |
| `GET /health` | `100.08` | `1.13` | `200 OK` |
| `GET /ready` | `22.65` | `17.07` | DB ping; does not surface missing `pgvector`/`postgis` |
| `GET /api/v1/destinations` (`50` cities, `79.7 KB`) | `84.19` | `3.94–8.34` | Fast cached payload |
| `GET /api/v1/destinations/parity` | `12.86` | — | `200 OK` |
| `GET /api/chitragupt/brain/status` | `4.14` | — | `200 OK` |
| `GET /api/chitragupt/memory` (unauth) | `3.30` | — | `401` |
| `GET /api/v1/catalog/hotels?city=...` | `1,173.0` | `214.18` | Deduplicated `8/8` (`edaa387d`) |
| `GET /api/v1/catalog/food?city=...` | `117.24` | `210.88` | `200 OK` |
| `GET /api/v1/catalog/travel-modes?...` | `435.16` | — | `200 OK` |
| `GET /api/flights/search?...` | `3,156.81` | — | Hit SerpApi `429` ×2 → fallback `200` |
| `POST /api/chitragupt/command/stream` | `58.58` (TTFB) | `11,711` (total turn) | Gemini `200 OK`, `thinking_level: medium` |
| Live ORS `driving-car` route | `1,778` | — | `9,279 m`, `515.4 s` |
| Gemini `gemini-3.5-flash-lite` text / JSON | `2,858` | `1,938` (JSON) | `13/2` tokens |
| Groq `openai/gpt-oss-20b` (`max_tokens=256`) text / JSON | `2,392` | `2,156` (JSON) | `86/73` tokens |
| Ollama `llama3:latest` text / JSON | `17,746` *(cold model load)* | `2,938` (JSON) | `27/3` tokens |
| Frontend `vite build` | `27.39s` | — | `2,148` modules; `index` JS `1,275.69 kB` (`319.67 kB` gzip) |

## 2. Bottlenecks & Single Points of Failure
1. **Single-process in-memory SSE (`trip_events.py`):** Horizontal scaling breaks live event fan-out until backed by PG `LISTEN/NOTIFY` or Redis Streams.
2. **Cold local Ollama load (`17.7 s`):** First inference blocks heavily if GPU/VRAM unloads `llama3:latest`.
3. **Frontend bundle (`1.28 MB` main chunk):** Needs lazy route-level `React.lazy()` splitting for Three.js/wizard/charts.
4. **Sequential `travel_genie_test` DB test execution:** Full 42-file backend suite takes ~`20 minutes` on Windows PG `17.3` (per-test schema setup/teardown overhead).
5. **External provider fragility:** SerpApi `429` triggers two retries (~`3.1s`) before curated fallback; no circuit breaker state persisted across requests.
6. **Memory/CPU & high-concurrency load tests:** **NOT RUN** (local dev environment only).
