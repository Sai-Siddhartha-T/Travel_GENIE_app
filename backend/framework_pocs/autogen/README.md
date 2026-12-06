# AutoGen travel review POC

## Install and test

Run from the repository root with Python 3.12. The shared backend environment
must contain the dependencies in the root requirements.txt. The server runs
with the shared interpreter and the client runs with the AutoGen interpreter.

```powershell
$d = "backend/framework_pocs/autogen"
python -m venv "$d/.venv"
& "$d/.venv/Scripts/python" -m pip install -r "$d/requirements.txt"
& "$d/.venv/Scripts/python" -m pytest "$d/tests" -q
```

## Start, inspect and resume

```powershell
cd backend
$python = "./framework_pocs/autogen/.venv/Scripts/python"
$module = "framework_pocs.autogen"
$trip = '{"origin":"Pune","destination":"Hyderabad","departure_date":"2027-01-01","return_date":"2027-01-03","travellers":2,"budget":5000,"currency":"INR"}'
$review = $trip | & $python -m $module start | ConvertFrom-Json
$review | ConvertTo-Json -Depth 10
```

After inspecting the requirements, attraction records and dated visits, submit
your decision. For approval, use the identifiers from the version you reviewed.

```powershell
$reply = @{workflow_id=$review.workflow_id; itinerary_version=$review.itinerary_version; content_hash=$review.content_hash; decision="approve"}
$reply | ConvertTo-Json | & $python -m $module review
```

For rejection, set decision to `reject` and include a nonblank `feedback`
reason. For modification use `modify` and specify an ordered, comma-separated
subset of discovered place IDs in `feedback`. Inspect the returned revision
before deciding on its new version and hash. A terminal trip rejects further
decisions. Unknown destinations produce an empty itinerary and no approval.

The default store is .travel-genie/autogen relative to the working directory.
Use the same working directory or absolute `--store` on restart. Each trip has
a SQLite database holding its current review, native team snapshot and accepted
decisions. Recovery starts at the first committed review or terminal result.

All three agents execute deterministic code. The proposal invokes the real
local MCP server. Resumption loads the team's planner state and delivers the
human decision directly to the planner. No model configuration is required.
