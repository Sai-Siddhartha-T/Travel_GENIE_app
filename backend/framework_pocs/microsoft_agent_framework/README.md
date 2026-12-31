# Microsoft Agent Framework travel POC

## Setup and verification

Use Python 3.12. From the repository root in PowerShell, run the following.
Skip either environment creation command if that environment already exists.

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r requirements.txt
$poc = "backend/framework_pocs/microsoft_agent_framework"
python -m venv "$poc/.venv"
& "$poc/.venv/Scripts/python" -m pip install -r "$poc/requirements.txt"
backend/.venv/Scripts/python -m pytest backend/tests -q
& "$poc/.venv/Scripts/python" -m pytest "$poc/tests" -q
```

Verified on Python 3.12.4 with agent-framework-core 1.26.0 (requires Python
3.11+), mcp 2.3.0, Pydantic 2.14.4, iso4217 1.16.20260101, tenacity 9.2.1 and
pytest 9.2.0. Tenacity is required by the framework MCP subscription listener.
The backend server runs under its own Python executable.

## Run a local human review

From the repository root, enter the backend directory. Each command launches a
fresh process. Keep the same working directory or pass the same absolute
`--store` directory on each invocation.

```powershell
cd backend
$python = "./framework_pocs/microsoft_agent_framework/.venv/Scripts/python"
$module = "framework_pocs.microsoft_agent_framework"
$trip = '{"origin":"Pune","destination":"Hyderabad","departure_date":"2027-01-01","return_date":"2027-01-03","travellers":2,"budget":5000,"currency":"INR"}'
$review = $trip | & $python -m $module start | ConvertFrom-Json
$review | ConvertTo-Json -Depth 10
```

Read the proposed visits and the associated attraction records before deciding.
Run the following only when you choose to approve the displayed version.

```powershell
$reply = @{workflow_id=$review.workflow_id; itinerary_version=$review.itinerary_version; content_hash=$review.content_hash; decision="approve"}
$reply | ConvertTo-Json | & $python -m $module review
```

For rejection, set `decision="reject"` and add a nonblank `feedback` reason.
For modification, set `decision="modify"` and supply the desired comma-separated
ordered subset of discovered place IDs in `feedback`, for example
`hyd_003,hyd_001`. Capture and inspect the new review before submitting its
new version and hash. Missing request fields produce validation errors naming
the fields to supply. Unknown destinations end with `no_attractions`.

## Workflow and persistence

The functional workflow validates structured travel requirements, discovers
the stdio tool and checks its advertised schemas, invokes it through
MCPStdioTool, and validates the structured reply with the shared model. A
deterministic planner distributes visits across the requested dates. The
framework checkpoints this preparation step and interrupts at request_info.

Each workflow has a private directory under .travel-genie with framework file
checkpoints and a SQLite review database. SQLite records the committed
checkpoint pointer, current state, final approved itinerary and versioned human
decisions. A transaction serializes competing submissions for one workflow.
Resumption replays the committed human decisions against the saved checkpoint.
A rejection closes the workflow. A revision opens a new review. The hash covers
trip requirements, discovered records and proposed visits.

This POC assumes a trusted local operator and trusted local storage. It has no
user authentication, natural-language extraction, live availability, route
optimization or budget pricing. The planner interface is the substitution point
for future model-backed planning. No model calls are required. The framework
marks functional workflows experimental. Keep the package pin when restoring
existing checkpoints.

## Microsoft references

The archived upstream reference is organized under [docs/references/microsoft-agent-framework/](../../../docs/references/microsoft-agent-framework/README.md) (losslessly split from the former root `agent-framework.md`). The implementation follows the Python APIs in these upstream materials.

- [Framework package and Python requirements](https://pypi.org/project/agent-framework-core/1.26.0/)
- [Agent and MCP tool integration](https://learn.microsoft.com/en-us/agent-framework/agents/tools/local-mcp-tools)
- [Workflow checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints)
- [Microsoft Python human review sample](https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/functional/hitl_review.py)
- [Microsoft Python checkpointed steps sample](https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/functional/steps_and_checkpointing.py)
