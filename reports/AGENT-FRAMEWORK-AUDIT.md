# Agent Framework Audit (`reports/AGENT-FRAMEWORK-AUDIT.md`)

**Baseline:** `main` @ `edaa387d` + 3 POC `tests/test_workflow.py` updates

## 1. Frameworks Present in Repository

| Framework | Role in Travel-Genie | Real Model Calls? | Exposes MCP Tools to Agent? | Offline Test Suite Result |
| :--- | :--- | :--- | :---: | :--- |
| **LangGraph** | **Authoritative production workflow orchestrator** (`backend/app/workflows/`) | Yes (via `LLMProviderRegistry` + deterministic nodes) | Via bounded AutoGen & service nodes | Included in full backend suite |
| **AutoGen (production)** | Bounded attraction-research subsystem (`app/services/agent_runs.py`) | Optional/configured | Yes (stdio MCP) | Included in full backend suite |
| **Microsoft Agent Framework POC** | Offline comparative POC (`backend/framework_pocs/microsoft_agent_framework/`) | Mock/offline in tests; OpenAI-compat in eval harness | **No** in eval harness; **Yes** in POC `discovery.py` | Pre-fix `3/6` → **Post-fix `6/6` (`EXIT 0` on re-run)** |
| **CrewAI POC** | Offline comparative POC (`backend/framework_pocs/crewai/`) | Mock/offline in tests; OpenAI-compat in eval harness | **No** in eval harness; **Yes** in POC `discovery.py` | Pre-fix `5/9` → **Post-fix `9/9` (`EXIT 0` on re-run, 39 deprecation warnings)** |
| **AutoGen POC** | Offline comparative POC (`backend/framework_pocs/autogen/`) | Mock/offline in tests; OpenAI-compat in eval harness | **No** in eval harness; **Yes** in POC `discovery.py` | Pre-fix `5/10` → **Post-fix `10/10` (`EXIT 0` on re-run)** |

## 2. Fairness & Architecture Assessment of `framework_evaluation/`
- **Not a fair agentic tool-use comparison:** [`controller.py`](file:///d:/Travel-Genie/backend/framework_evaluation/controller.py) executes `discover_once()` centrally **before** calling any framework adapter. [`worker.py`](file:///d:/Travel-Genie/backend/framework_evaluation/worker.py) passes the same static JSON evidence to single-shot prompt wrappers (`_call_maf`, `_call_autogen`, `_call_crewai`) with **zero `tools=` / MCP bindings**.
- **What it actually measures:** SDK wrapper initialization + JSON-schema prompt compliance + single-shot completion reliability — **not** autonomous multi-turn tool calling, error recovery, or agent coordination.
- **Defects resolved in `edaa387d`:**
  - `mcp_gateway.py` and all 3 POC `discovery.py` files now pass explicit mock `env=` allowlists to `StdioServerParameters` (eliminating `SerpApi 429` leaks and making offline tests reproducible: **`34/34` eval harness**).
  - `providers.py` sends explicit `User-Agent` (fixing Groq Cloudflare `403`), reports Ollama `structured_output: None` (no longer conflating `"completion"` with JSON-schema support), and `controller.py` no longer overwrites `results/latest.json` on `--dry-run` unless `--output` is passed.
  - `scenarios.json` marks `mcp_server_failure` as `live_eligible: false` (`8` live-eligible scenarios).
  - 3 POC `tests/test_workflow.py` files aligned with the 4 current `TravelRequest` defaults (`hotel`, `travel_mode: "DRIVE"`, `cost_inputs`, `transport_timeline`).
- **Recommendation:** Keep **LangGraph + bounded AutoGen + OR-Tools** as the single production architecture. Do **not** run multi-framework swarms in production; evolve `framework_evaluation/` with a separate multi-turn tool-calling benchmark track before drawing framework rankings.
