# Audit of `docs/REAL-LLM-EVALUATION.md` (`reports/REAL-LLM-EVALUATION-AUDIT.md`)

**Target:** [`docs/REAL-LLM-EVALUATION.md`](file:///d:/Travel-Genie/docs/REAL-LLM-EVALUATION.md) (`209` lines — **untouched**).
**Audited against:** `main` @ `edaa387d` (original baseline findings from `90831ac8` preserved & remediation status noted).

> For full claim-by-claim status table and 18 weaknesses (**W-01..W-18**), note **7** defects were subsequently patched in `edaa387d` (`W-01` log leak, `W-02` MCP env isolation, `W-03` Groq UA `403`, `W-04` Ollama `structured_output: None`, `W-07` `registry.py` failover, `W-08` `gpt-oss` token floor, `W-09` `mcp_server_failure` `live_eligible: false`, `W-12` `dry_run` not overwriting `latest.json`).

| ID | Existing Claim or Omission | Evidence | Weakness | Severity | Correction / Status |
| :-: | :--- | :--- | :--- | :---: | :--- |
| **W-01** | *"API keys are not included in logs"* | Pre-fix `task-6534`/`6555`/`6589` leaked raw `SERPAPI_API_KEY` via `httpx` INFO | Direct secret leak (claim was **INCORRECT**) | **Critical** | **FIXED in `edaa387d`** (`LOG_API_KEY_LEAK_COUNT: 0`); rotate key |
| **W-02** | Test counts claimed `33/33`, `6/6`, `9/9`, `10/10` | Pre-fix runs failed (`32/33`, `3/6`, `5/9`, `5/10`) under live `.env` | Offline irreproducibility (**OUTDATED** on live `.env`) | **Critical** | **FIXED in `edaa387d`** + 3 POC schema assertions (`34/34`, `6/6`, `9/9`, `10/10`) |
| **W-03** | Groq preflight implies accurate key/model check | Pre-fix `urllib` lacked `User-Agent` → Cloudflare `403 (1010)` | False negative (**INCORRECT** in practice) | **High** | **FIXED in `edaa387d`** (`available` for both models) |
| **W-04** | Ollama `structured_output: true` from `/api/show` | `providers.py:255` mapped `"completion"` → `structured_output` | Heuristic conflation (**INCORRECT**) | **High** | **FIXED in `edaa387d`** (`structured_output: None`) |
| **W-05** | Default `llama3:latest` blocked by `function_calling: true` | `worker.py` sends zero `tools=` to any framework | Blocks prompt-only local eval on unused cap (**PARTIALLY VERIFIED**) | **High** | Remove `tools` gate for prompt-only runs OR switch default to `llama3.2:latest` |
| **W-06** | Missing app-level vs eval-harness separation | App uses native adapters; harness uses OpenAI-compat wrappers | Readers assume app never calls real LLMs | **High** | Add explicit 5-layer evidence separation table |
| **W-07** | Missing `registry.py` failover bug disclosure | Pre-fix `resolve('groq')` sent `gemini-3.5-flash-lite` → `404` | Silent failover breakage | **High** | **FIXED in `edaa387d`** |
| **W-08** | Missing `openai/gpt-oss-20b` reasoning-token budget | `max_tokens=40` returned `""`; `256` returned `"Mumbai."` | False empty-output failures | **High** | **FIXED in `edaa387d`** (min `256` floor) |
| **W-09** | `mcp_server_failure` labeled `live_eligible: true` | Early exit before any LLM call | Inflates count (`9` → `8`) | **Medium** | **FIXED in `edaa387d`** (`false`) |
| **W-10** | Synthetic IDs (`hyd_001`–`hyd_003`) in 3 scenarios | Hardcoded in `scenarios.json` | Mock-evidence only | **Medium** | Document explicitly |
| **W-11** | Central controller discovery prevents real agent comparison | `controller.py` runs MCP before calling frameworks | Not comparable multi-turn tool-use | **Medium** | Add separate tool-calling benchmark track |
| **W-12** | `dry_run` overwrote `results/latest.json` | Verified in `task-6517` (`ee6a5052`) | Destroys clean baseline | **Medium** | **FIXED in `edaa387d`** (`if output_path is not None`) |
| **W-13** | Gemini `model_prices: {}` unconfigured | `config.yaml` lacks Gemini pricing | Cannot compare cloud cost | **Medium** | Label `estimate_unconfigured` / add dated source |
| **W-14** | No real latency/token table | Now measured in `REAL-PROVIDER-VERIFICATION.md` | No cold-vs-warm reference | **Medium** | Include *Single-Call Connectivity Probe* table |
| **W-15** | Zero statistical rigor (`N=1`, no CI/variance) | Single deterministic run | Cannot rank frameworks | **Medium** | Require `N >= 3` repeats + temperature/seed notes |
| **W-16** | Missing external-provider blocker state | SerpApi `0/250`, Google billing, RZP `400` | Unexplained live failures | **Medium** | Add external-dependency readiness table |
| **W-17** | Missing exact SDK/DB version pin table | PG `17.3`, `ortools 9.12.4544`, `ollama 0.40.26` | Limits reproducibility | **Low** | Pin verified versions |
| **W-18** | No prompt-injection or prose-hallucination tests | Only attraction ID matching in `scoring.py` | Blind to invented fares/hours prose | **Low** | Add adversarial cases to future roadmap |
