# Travel-Genie Cross-Framework & Provider LLM Evaluation *(Corrected Draft — Pending Review)*

> **Draft Notice:** Evidence-only replacement draft for [`docs/REAL-LLM-EVALUATION.md`](file:///d:/Travel-Genie/docs/REAL-LLM-EVALUATION.md) based on verified measurements collected `2027-01-01` against `main` @ `edaa387d`. **Original `docs/REAL-LLM-EVALUATION.md` has NOT been overwritten.**

## 1. Strictly Separated Evidence Classes

| Class | Scope | Status (`2027-01-01`) |
| :--- | :--- | :--- |
| **A. App-level native adapters** | `GeminiLLMProvider`, `GroqLLMProvider`, `OllamaLLMProvider` | **Live single-call connectivity & JSON verified** (`gemini-3.5-flash-lite`, `openai/gpt-oss-20b`, `llama3:latest`); cross-provider failover fixed in `edaa387d` |
| **B. Eval harness OpenAI-compat wrappers** | `backend/framework_evaluation/worker.py` | Code verified; **zero MCP tool calling inside framework calls** (`controller.py` runs MCP centrally) |
| **C. Mocked/offline automated tests** | `framework_evaluation/tests` + 3 POC suites | **PASS post-`edaa387d`:** Eval **`34/34`**, MAF **`6/6`**, CrewAI **`9/9`**, AutoGen **`10/10`** |
| **D. Live inference inside eval harness** | Controlled multi-scenario run | **NOT RUN** (cloud free-tier confirmation flags unset; `llama3:latest` blocked by `tools` gate) |
| **E. Statistical cross-framework benchmark** | Multi-repeat (`N >= 3`) comparison | **NOT RUN** — **no framework ranking is supported** |

## 2. Single-Call Live Connectivity Probes *(NOT a Benchmark)*
- **Gemini (`gemini-3.5-flash-lite`):** `'Mumbai.'` (`2,858 ms`, `13/2` tokens); JSON `{'capital': 'Mumbai', 'state': 'Maharashtra'}` (`1,938 ms`). `75` models listed (`gemini-live-1` present).
- **Groq (`openai/gpt-oss-20b`):** `'Mumbai.'` @ `max_tokens=256` (`2,392 ms`, `86/73` tokens); JSON (`2,156 ms`). Empty `""` @ `max_tokens=40` fixed via `>= 256` floor in `edaa387d`. `11` models listed (`gpt-oss-120b`, `gpt-oss-20b`).
- **Ollama (`llama3:latest` local, `0.40.26`):** `'Mumbai'` (`17,746 ms` cold, `27/3` tokens); JSON (`2,938 ms` warm). `llama3.2:latest` (`['completion', 'tools']`) also installed locally.

## 3. Remaining Methodology Limitations
1. `controller.py` performs MCP discovery before framework execution — frameworks do **not** autonomously select/call MCP tools.
2. `llama3:latest` reports `['completion']` only (blocked by `function_calling` gate even though `worker.py` sends zero tools); `structured_output` is now honestly reported as `None`.
3. `strict_budget`, `opening_hours_conflict`, and `conflicting_constraints` depend on mock IDs (`hyd_001`–`hyd_003`).
4. No Gemini pricing table in `config.yaml`, no multi-repeat variance/confidence intervals, no prose hallucination or prompt-injection cases.
5. External blockers: SerpApi Free Plan `0/250`, Google Geocoding billing disabled, Razorpay test key `400 Access Denied`.
6. Local environment only (Windows 11, PG `17.3` without `pgvector`/`postgis`) — **NOT production verified**.
