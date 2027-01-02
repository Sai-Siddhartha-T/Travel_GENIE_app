# Full Regression Report (`reports/FULL_REGRESSION_REPORT.md`)

**Branch:** `main` · **Base:** `8bd33ad9` + hardening edits · **Date:** `2027-01-02`

## Test Suites Executed
| Suite | Exact Command | Pass | Fail | Duration | Exit | Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Hardening + Stack + Ollama + Remediation** | `pytest tests/test_stack_hardening.py tests/test_enterprise_agentic_stack.py tests/test_ollama_provider.py tests/test_remediation_regressions.py -q --tb=short` | **`39`** | `0` | `62.85s` | **`0`** | Fixed stale `test_ollama_provider.py:317` |
| **Prior full 42-file backend baseline** *(pre-hardening edits, `edaa387d`)* | `pytest tests -q --tb=short` (`task-6799.log`) | `420` | `1` *(fixed above!)* | `869.55s` | `1` | That single failure is now **passing** |
| **Eval harness** (`edaa387d`) | `pytest framework_evaluation/tests -q --tb=short` | **`34`** | `0` | `57.67s` | **`0`** | Offline mock MCP env verified |
| **POCs: MAF / CrewAI / AutoGen** (`edaa387d` + schema fixes) | Isolated venv pytest | **`6/6`**, **`9/9`**, **`10/10`** | `0` | — | **`0`** | 39 CrewAI depr. warnings |
| **Frontend TypeScript check** | `npm run typecheck` | Pass | `0` | — | **`0`** | `task-7015.log` |
| **Frontend prod dependency audit** | `npm audit --omit=dev --audit-level=high` | `0` vulns | `0` | — | **`0`** | `task-7015.log` |
| **Frontend production build** (`8bd33ad9`) | `npm run build` | Pass | `0` | `11.46s` | **`0`** | Lazy `ObservabilityPage` `3.40 kB` gzip |
| **Alembic migration** | `alembic upgrade head` | `0017 (head)` | `0` | — | **`0`** | `trip_domain_events` applied |

> **Honest note:** `tests/test_stack_hardening.py` + `test_enterprise_agentic_stack.py` + `test_ollama_provider.py` + `test_remediation_regressions.py` (**`39/39`**) were re-run on the exact hardened working tree; the entire 42-file suite was NOT re-run a third time after this round's edits (only the affected modules + new hardening suite).
