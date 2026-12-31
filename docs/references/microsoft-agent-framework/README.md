# Microsoft Agent Framework — Concise Reference Summary

> **Provenance & Licensing Notice:** The former `39,143`-line (`1.36 MiB`) verbatim copy of Microsoft Learn documentation (`agent-framework.md` and split chapters `01–08`) has been replaced with this concise technical summary and official source links to avoid redistributing third-party documentation inside this repository.

## Why It Matters to Travel-Genie

Travel-Genie's **production runtime** uses **LangGraph 1.2 + bounded AutoGen AgentChat 0.7.5 + MCP 2.3 + OR-Tools CP-SAT**. Microsoft Agent Framework is evaluated strictly as an **isolated POC and benchmark adapter**:

- POC: [backend/framework_pocs/microsoft_agent_framework/README.md](../../../backend/framework_pocs/microsoft_agent_framework/README.md)
- Evaluation comparison: [docs/FRAMEWORK-EVALUATION.md](../../FRAMEWORK-EVALUATION.md)
- Orchestration decision: [docs/ORCHESTRATION-DECISION.md](../../ORCHESTRATION-DECISION.md)

## Key Architectural Concepts (Summary)

| Concept | Summary |
| :--- | :--- |
| **Agents vs. Workflows** | Use agents for open-ended tool use and conversation; use graph/functional workflows when step order, durability, and human review boundaries must be explicit. |
| **Sessions & Memory** | Stateful agent sessions and context providers carry multi-turn context across invocations without duplicating conversation payloads. |
| **MCP Tool Integration** | Supports local stdio and streamable HTTP MCP servers with typed tool definitions and approval hooks (SDK 2.x lifecycle). |
| **Checkpointing & HITL** | Workflows checkpoint execution state between steps so runs can pause for human approval/plan review and resume reliably. |
| **Hosting & Interop** | Supports self-hosted ASP.NET/FastAPI services, durable execution patterns, AG-UI streaming clients, DevUI testing, and Agent-to-Agent (A2A) endpoints. |
| **Relation to AutoGen / SK** | Successor unifying AutoGen's multi-agent patterns with Semantic Kernel's middleware, typing, and telemetry. |

## Official Upstream Sources

- [Microsoft Agent Framework Documentation (Microsoft Learn)](https://learn.microsoft.com/en-us/agent-framework/)
- [Local MCP Tools Integration](https://learn.microsoft.com/en-us/agent-framework/agents/tools/local-mcp-tools)
- [Workflow Checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints)
- [PyPI: `agent-framework-core`](https://pypi.org/project/agent-framework-core/)
- [GitHub: `microsoft/agent-framework`](https://github.com/microsoft/agent-framework)
