# Tool Policy Security Audit (`reports/TOOL_POLICY_SECURITY_AUDIT.md`)

## Exact 61-Tool Reconciliation (`TOOL_REGISTRY` ↔ `tool_policy.py`)
- **Total tools:** **`61`** (partitioned strictly by `risk_tier`: **`39` read + `19` write + `3` financial = `61`**)
- **Overlapping governance attributes (NOT separate categories):**
  - **`requires_confirmation: true` (HITL-gated): `4`** — `approve_itinerary` (`write`), `authorize_booking` (`financial`), `initiate_payment` (`financial`), `prepare_ola_ride` (`financial`).
  - **`a2a_allowed: true` (read-only A2A subset): `22`** — strictly non-mutating, non-memory, non-booking read/search/compare tools.
- **Root cause of earlier `4` vs `5` mismatch:** Heuristic substring match on `"book"` previously flagged `prepare_booking_proposal` as `financial` + `requires_confirmation=True`, while `TOOL_REGISTRY['prepare_booking_proposal'].requires_confirmation` was `False`. Resolved via explicit policy entry (`category="booking"`, `risk_tier="write"`, `requires_confirmation=False`, `a2a_allowed=False`).

## Centralized Enforcement Status
- **Verified:** `_execute_chitragupt_tool_inner()` now calls `authorize_tool_call()` directly as the single source of truth (no route or spec can downgrade policy).
- **Verified:** Unknown tools fail closed (`category="unknown"`, `risk_tier="write"`, `requires_confirmation=True`, `required_scopes=("admin:deny",)`).
- **Verified:** A2A route (`POST /api/a2a/tasks`) enforces both an explicit 3-skill allowlist and `authorize_tool_call(..., from_a2a=True)`.
- **Verified by test:** `test_policy_and_registry_hitl_exact_match_zero_drift`, `test_tool_policy_covers_all_61_tools_and_fails_closed`, `test_a2a_auth_replay_size_and_rate_limit` (part of `39/39` passing suite).

## Status Classification
- **Implemented:** Yes · **Automated-test verified:** Yes (`39/39`) · **Live verified:** Yes (`/api/v1/observability/policies`) · **Production RBAC note:** Per-user RBAC scopes still rely on guest token session isolation (full user login/RBAC remains `NOT IMPLEMENTED`).
