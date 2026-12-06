# AutoGen framework evaluation

## Release and installation

Verified Microsoft AutoGen AgentChat, Core and Extensions 0.7.5 on Python
3.12.4. All three packages declare Python 3.10 or newer. This is the
AgentChat 0.4+ architecture. Microsoft places AutoGen in maintenance mode
and directs new feature development to Microsoft Agent Framework.
[Repository](https://github.com/microsoft/autogen)
[AgentChat](https://pypi.org/project/autogen-agentchat/0.7.5/)
[Core](https://pypi.org/project/autogen-core/0.7.5/)
[Extensions](https://pypi.org/project/autogen-ext/0.7.5/)

An isolated pip install with the MCP extra resolved 45 installed distributions
including pip. The client uses MCP 1.30.0, Pydantic 2.14.4, iso4217
1.16.20260101 and pytest 9.2.0. Package consistency passed pip check. A separate
stdio process runs the existing MCP 2.3.0 server. No changes were needed to
the shared model source or server.

## Orchestration and discovery

Three custom BaseChatAgent roles implement structured request extraction,
attraction research and itinerary planning. One SelectorGroupChat uses a
deterministic speaker function and SourceMatchTermination on planner output,
with a three-turn cap. The selector API requires a model client. An empty
replay client makes unintended model selection fail. No credentials, model
responses or paid requests were used. AssistantAgent supports model-driven
tool use and structured output through output_content_type. Model-powered
AssistantAgent reasoning was outside this offline run.
[Agents](https://microsoft.github.io/autogen/stable/reference/python/autogen_agentchat.agents.html)
[Termination](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/termination.html)

One McpWorkbench adapter starts the backend executable, lists the tool,
checks its required inputs, and calls it once per proposal. The workbench
exposes result content as ToolResult. The adapter checks its error flag and
validates JSON from the text content with the existing AttractionSearchResult
model. Missing mock attribution and malformed output fail discovery.
[MCP workbench](https://microsoft.github.io/autogen/stable/reference/python/autogen_ext.tools.mcp.html)

## Human review and durability

After the planner speaks, the team run ends. The application calls save_state
on the stopped team and returns the pending itinerary. On a later decision it
checks the saved version, hash and workflow ID, loads the native team snapshot
into a fresh team, and runs it with a human-source message. Only the planner
speaks on resumption. Its state hook restores the proposal used to validate and
apply the decision. SQLite commits the next native snapshot, application state
and accepted decision in one transaction. A blocking UserProxyAgent would keep
the process waiting. The stop-and-resume pattern allows it to exit between turns.
[Human feedback](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/human-in-the-loop.html)
[Team and agent state](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/state.html)

| Implementation | Framework-specific execution | What survives restart |
| --- | --- | --- |
| AutoGen | Three custom agents, one selector team, one source termination condition, one workbench adapter | Native team manager, participant buffers and planner state in an application-owned SQLite transaction with the versioned decision |
| MAF | Functional workflow, checkpointed preparation, request-info interruption | Framework file checkpoints plus SQLite checkpoint pointer, trip state and decision history used during replay |
| CrewAI | Two Flows and three optional model-backed roles | Application-owned SQLite review state and ledger between Flows |

The native AutoGen snapshot alone supplies conversation and participant state.
The application supplies durable storage, exact-version approval, concurrency
control and duplicate protection. Snapshots include trip data and conversation
history and can grow with revisions. The POC assumes trusted local storage
and a trusted operator. Crash recovery mid-discovery, authenticated reviewers,
live model quality and migration across framework releases were not tested.

## Verification results

| Suite | Passed | Failed | Warnings | Pytest elapsed |
| --- | ---: | ---: | ---: | ---: |
| Shared backend | 28 | 0 | 0 | 4.85 s |
| MAF | 6 | 0 | 1 | 23.49 s |
| CrewAI | 9 | 0 | 39 | 101.66 s |
| AutoGen | 10 | 0 | 0 | 33.77 s |

The AutoGen three-process start, revise and approve test took 10.33 seconds.
It verified the saved final itinerary against the exact revision presented to
the reviewer. A separate test loaded a serialized team into a new team and
compared the reserialized manager and all three participant states. Tests
also exercised request validation, unknown destinations, filtering, MCP errors,
invalid revisions, rejection, stale and duplicate decisions, hash mismatch
and wrong workflow IDs. An invalid modification originally surfaced inside
AgentChat as a wrapped RuntimeError. Validation now runs before resumption
and a failed submission leaves the pending review available.

The MAF warning concerns experimental functional workflows. CrewAI warnings
come from internal deprecated attribute accesses. AutoGen used the current
AgentChat APIs and emitted no pytest warnings. These are suite times with
different coverage and overlapping verification jobs, not controlled
per-framework latency measurements.
