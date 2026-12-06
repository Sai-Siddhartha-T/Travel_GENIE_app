# CrewAI framework evaluation

## Scope and installation

Evaluated the Windows Python 3.12.4 implementation against the Microsoft Agent
Framework (MAF) POC using identical trip input, Hyderabad fixtures, date
allocation, revision format and approval contract. CrewAI 1.15.49 was the
stable PyPI release on December 4, 2026. Its supported Python range is
3.10 through 3.13. [PyPI release](https://pypi.org/project/crewai/1.15.49/)

CrewAI's resolver selected MCP 1.30.0 and Pydantic 2.12.5. The server and MAF
use MCP 2.3.0 and Pydantic 2.14.4. Separate interpreters allow the MCP clients
to share one server and both Pydantic versions to use the existing model source.
Other direct dependencies are pytest 9.2.0 and iso4217 1.16.20260101. The
isolated install also pulls the CrewAI CLI, storage and telemetry libraries.
[Framework repository](https://github.com/crewAIInc/crewAI)

## Framework components and integration

Two CrewAI Flow classes implement proposal and review. Proposal has three stages
for extracting requirements, researching attractions and scheduling visits.
The optional model path defines three Agent roles and one structured Task per
role. Each stage uses a single-agent Crew so the application can validate
the previous output before proceeding. Deterministic execution substitutes
typed Python functions at these same boundaries. Agent output never enters
the decision interface. [Agents](https://docs.crewai.com/en/concepts/agents)
[Tasks](https://docs.crewai.com/en/concepts/tasks) [Crews](https://docs.crewai.com/en/concepts/crews)

CrewAI documents MCP servers as agent tools. This POC uses the official
async MCP session directly in the research stage to enforce discovery, inspect
required inputs, invoke the tool once and validate its structured response.
This permits identical tool execution in both modes. Discovery has a timeout.
A missing server, error response, invalid result or missing mock source stops
proposal generation. [Stdio integration](https://docs.crewai.com/en/mcp/stdio)

## Review and recovery

CrewAI supports native deferred human feedback, pending-flow restoration,
asynchronous resumption, and SQLite flow snapshots. For this evaluation the
application owns a review boundary between two documented Flows. It returns
a pending proposal to the operator and starts the review Flow only after an
external decision arrives. This is application-managed resumption of a travel
workflow. CrewAI native pending-feedback restoration was not benchmarked.
[Flows](https://docs.crewai.com/en/concepts/flows)
[Deferred human feedback](https://docs.crewai.com/en/learn/human-feedback-in-flows)

The additional persistence code is in service.py. Each trip has a SQLite
database. One transaction checks the saved workflow ID, version and content
hash, applies the decision, records it under a unique version and commits the
result. A failed revision rolls back. The MAF implementation additionally
needs a framework file checkpoint and prior human responses for functional
replay. CrewAI's adapter restores the committed trip snapshot directly.

Recovery scope begins at a committed review boundary. Initial discovery that
fails before the first commit must be run again. Both POCs assume trusted local
operators. Neither the deterministic test timings nor mock fixture itineraries
measure real model quality, token usage, route feasibility or provider latency.

## Verification protocol

Each suite ran in its own environment. Integration tests launch the backend
server with its own interpreter. The restart test uses three independent CLI
processes for initial proposal, modification and final approval, then reads the
committed database. It verifies a new version and hash after modification,
rejection of a stale version or altered hash, duplicate rejection, and equality
between the final saved itinerary and the revision presented to the reviewer.

Other cases exercise a reasoned rejection, invalid modification rollback,
missing fields, unknown destinations, interest filtering, explicit provenance,
malformed MCP output and an unavailable server. A separate offline provider
test drives all three Agent, Task and Crew paths with fixed responses. No real
provider credentials were used and no model-quality conclusion was drawn.

The installed CrewAI environment contains 126 Python distributions including
pip. Its 43-line persistence service handles the pending snapshot, final output
and decision ledger in one database per workflow. Package consistency passed
`pip check`. The benchmark includes interpreter startup and stdio subprocess
costs. The suites differ in coverage, so total times cannot establish which
framework runs the same workload faster.

## Measured results

| Suite | Result | Pytest wall time |
| --- | --- | ---: |
| Shared backend | 28 passed | 9.71 s |
| Microsoft Agent Framework | 6 passed, 1 experimental API warning | 43.58 s |
| CrewAI | 9 passed, 39 internal deprecation warnings | 102.54 s |

The CrewAI restart, revision, approval and duplicate-decision case took
37.25 seconds. The CrewAI warnings originate inside the installed Agent and
Crew implementation when it accesses deprecated attributes. No suite failed.
These runs verify the local deterministic workflow and offline role integration.
Live provider behavior and CrewAI's native pending-feedback recovery remain
unevaluated.
