# Planning & OR-Tools Optimization Audit (`reports/PLANNING-OPTIMIZATION-AUDIT.md`)

**Source Inspected:** [`backend/app/services/optimization.py`](file:///d:/Travel-Genie/backend/app/services/optimization.py) (`559` lines) · **Solver:** Google OR-Tools CP-SAT (`9.12.4544`)

## 1. Exact Mathematical Model

### Decision Variables
- `visit[d, i]` ∈ `{0, 1}` — whether attraction `i` is visited on day `d`.
- `arrival[d, i]` ∈ `[0, 1440]` — arrival minute on day `d` (forced to `0` if `~visit[d, i]`).
- `arc[d, i, j]` ∈ `{0, 1}` — directed route arc from node `i` to `j` on day `d` (node `n` = hotel depot).
- `empty[d]` ∈ `{0, 1}` — day `d` has zero visits (`depot -> depot` self-loop).
- `retained[i]` ∈ `{0, 1}` — attraction `i` is scheduled on at most one day.
- `load[d]` ∈ `[0, day.end - day.start]` — total travel + visit minutes on day `d`.
- `peak` ∈ `[0, 1440]` — `max_d(load[d])` (workload balancing).

### Hard Constraints
1. **Circuit & visit uniqueness:** `model.add_circuit(circuit)` per day; `sum_d visit[d, i] == retained[i]`; `sum_i retained[i] >= 1` (and `== 1` for all unless `allow_exclusions=True` and not mandated).
2. **Time windows & pinned days:** `arrival[d, i]` restricted to intersection of `day.start..day.end` and verified opening windows minus `visit_minutes`; `blocked` days force `visit[d, i] == 0`; `pinned_day` restricts to that day.
3. **Travel & buffer propagation:** `start[j] >= end[i] + ceil(duration_seconds/60) + transition_buffer_minutes` enforced when `arc[d, i, j] == 1`.
4. **Daily travel cap:** `sum(day_travel) <= max_daily_travel_minutes`; unavailable/over-cap legs omitted.
5. **Preserve selection order (optional):** `absolute_start[i] > absolute_start[i-1]`.
6. **Budget cap:** If `known_fixed + sum(prices) > budget`, enforces `sum(p_i * retained[i]) <= budget - known_fixed`.

### Objective Function & Weights
```text
score = sum(distance_meters)
      + 100 * sum(travel_minutes)
      + 200 * peak_workload_minutes
      + sum(preference_terms)         # rank * (d*1440 + arrival) + |arrival - preferred_start|
      + 2 * sum(comfort_penalties)    # early/late deviation from preferred_day_start/end
      + 50000 * sum(empty_days)
      [+ (priority + preferred) * 50000 * (1 - retained[i])  if allow_exclusions]
      [+ admission_paise * retained[i]                       if optimize_for == "budget"]
```
- **Solver config:** `num_search_workers = 1`, `random_seed = 0`, `max_deterministic_time = 5` (fully deterministic!).

## 2. Independent 12-Case Validation Results (`2027-01-01`)

| # | Case | Result | Solver / Optimality | Independent Check |
| :-: | :--- | :---: | :---: | :--- |
| 1 | `ONE_DAY_FEASIBLE` (2 stops) | `optimized` | `OPTIMAL/optimal` | `visits=[2]`, `overlap=False`, `win_ok=True`, `dist=3000m`, `budget_ok=True` |
| 2 | `MULTI_DAY_BALANCED` (4 stops, 2 days) | `optimized` | `OPTIMAL/optimal` | `visits=[2, 2]`, `overlap=False`, `win_ok=True`, `dist=6000m`, `budget_ok=True` |
| 3 | `IMPOSSIBLE_TIGHT_NO_EXCL` (3×60m in 60m) | `infeasible` | `INFEASIBLE` | Correctly rejected |
| 4 | `IMPOSSIBLE_ALLOW_EXCL` (1×60m + 20m travel in 60m) | `infeasible` | `INFEASIBLE` | Correctly rejected (even 1 visit exceeds 60m with hotel round-trip) |
| 5 | `TIGHT_BUDGET_EXCEEDED` (₹200 > ₹100) | `infeasible` | `INFEASIBLE` | Exact warning: `Known group costs exceed the trip budget.` |
| 6 | `EXCESSIVE_TRAVEL_DIST` (180m > 30m cap) | `infeasible` | `INFEASIBLE` | Correctly rejected |
| 7 | `CLOSED_ATTRACTION` (`windows=[[]]`) | `infeasible` | `INFEASIBLE` | Correctly rejected |
| 8 | `MISSING_DURATION` | `incomplete` | `not_run` | Exact warning: `Missing visit duration: p0` |
| 9 | `UNAVAILABLE_ROUTE` | `infeasible` | `INFEASIBLE` | Correctly rejected |
| 10 | `MISSING_ROUTES` | `incomplete` | `not_run` | Exact warning: `Some directed route measurements are missing...` |
| 11 | `ZERO_ATTRACTIONS` | `ValidationError` | — | Pydantic `selected` requires `>= 1` item |
| 12 | `INVALID_DATES_SAME_DAY` (`ret == dep`) | `ValidationError` | — | Rejects same-day 1-day return trips |

## 3. Defects & Limitations Discovered
1. **No-op `optimize_for == "fastest"` branch (`optimization.py:410`):** `score += sum(int(d_val) for d_val in range(0))` does nothing — `"fastest"` does **not** actually upweight `travel_terms` relative to `distance_terms`!
2. **Same-day trips rejected (`return_date > departure_date`):** Single-day excursions cannot be modeled directly in `OptimizationRequest`.
3. **No meal-break or rest-slot decision variables:** Breaks are implicitly handled via `transition_buffer_minutes` rather than dedicated lunch/dinner windows.
4. **No multi-objective Pareto frontier yet:** Single weighted scalar sum (Travel Genie 2.0 Flagship 6 proposes 3-profile scenario generation).
