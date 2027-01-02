# E2B Sandbox Integration Report (`reports/E2B_INTEGRATION_REPORT.md`)

| Field | Value |
| :--- | :--- |
| **SDK Installed** | `e2b`: **`False`** (not installed in `backend/.venv`) |
| **Config Keys (`.env`)** | `E2B_API_KEY`: `UNSET`, `E2B_ENABLED`: `UNSET` (defaults `False`), `E2B_TIMEOUT_SECONDS`: default `30` |
| **Default Active Provider** | `local_restricted` (`LocalRestrictedSandbox` — pure AST allowlisted calculator) |
| **Live Verification** | **NOT TESTED (BLOCKED — credentials & SDK not installed)** |
| **Mock / Offline Verification** | **PASS (`39/39` suite)** |

## Verified Controls
- `LocalRestrictedSandbox`: allows safe numeric/list/dict math (`round(sum(costs)/people, 2)` → `1250.0`), blocks `__import__`, `open`, attribute access (`x.__class__`), >64 AST nodes, >500-char expressions, and **output > `8192` chars**.
- `E2BSandboxAdapter`: honestly reports `state: "disabled"`, `configured: False`, `secrets_injected: False`; raises clear `SandboxError` when disabled or unconfigured. **Zero fake execution.**

## To Enable Live E2B Later
1. Install `e2b` SDK in `backend/.venv`.
2. Set `SANDBOX_PROVIDER=e2b`, `E2B_ENABLED=true`, `E2B_API_KEY=...` in `.env`.
3. Implement and run an opt-in live test verifying isolated execution, timeout, cleanup, and zero host env secret exposure.
