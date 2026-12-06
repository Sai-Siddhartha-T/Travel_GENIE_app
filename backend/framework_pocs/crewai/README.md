# CrewAI travel review POC

## Setup and run

Use Python 3.12. Run from the repository root in PowerShell. The shared backend
environment must already be configured as described in backend/README.md.

```powershell
$d = "backend/framework_pocs/crewai"
python -m venv "$d/.venv"
& "$d/.venv/Scripts/python" -m pip install -r "$d/requirements.txt"
& "$d/.venv/Scripts/python" -m pytest "$d/tests" -q
cd backend
$python = "./framework_pocs/crewai/.venv/Scripts/python"
$module = "framework_pocs.crewai"
$request = '{"origin":"Pune","destination":"Hyderabad","departure_date":"2027-01-01","return_date":"2027-01-03","travellers":2,"budget":5000,"currency":"INR"}'
$review = $request | & $python -m $module start | ConvertFrom-Json
$review | ConvertTo-Json -Depth 10
```

Inspect the trip, discovered places, and dated visits. When you decide to approve
this version, submit the review identifiers from that output.

```powershell
$reply = @{ workflow_id=$review.workflow_id; itinerary_version=$review.itinerary_version; content_hash=$review.content_hash; decision="approve" }
$reply | ConvertTo-Json | & $python -m $module review
```

To reject, set decision to `reject` and include a nonblank `feedback` reason.
To modify, use `modify` and supply your preferred ordered subset of discovered
IDs in `feedback` (for example `hyd_003,hyd_001`). Capture the response, review
the revised dates and places, and use its new version and hash for the next
decision. Run commands from the same directory or supply the same absolute
`--store` path each time. The default store is .travel-genie/crewai.

## Execution modes

The default path validates structured trip input, retrieves authoritative mock
records over stdio, and spreads visits over the trip dates. Unknown destinations
stop without presenting an approval. Each revision uses the explicit place order.

Passing `--model PROVIDER/MODEL` to `start` explicitly enables model calls for
the three role tasks and requires configured provider credentials. The application
validates structured agent outputs and rejects altered requirements, altered MCP
evidence, invented places, and out-of-range visit dates. Human decisions always
enter through the local review command. The local store assumes a trusted operator.

Run the CLI as a backend module. Running a script from inside this POC directory
could put the local crewai package ahead of the installed crewai distribution.
