Both frameworks provide model clients for major AI providers, with similar but not identical APIs.

Feature AutoGen Agent Framework
OpenAI Client OpenAIChatCompletionClient OpenAIChatCompletionClient 
OpenAI Responses Client ❌ Not available OpenAIChatClient
Azure OpenAI AzureOpenAIChatCompletionClient OpenAIChatCompletionClient
Azure OpenAI Responses ❌ Not available OpenAIChatClient

# Both frameworks follow similar patterns
# AutoGen
agent = AssistantAgent(name="assistant", model_client=client, tools=[my_tool]) 
result = await agent.run(task="Help me with this task")
# Agent Framework
agent = Agent(name="assistant", client=client, tools=[my_tool]) 
result = await agent.run("Help me with this task")
Key Differences

Model Client Creation and Configuration

ﾉ Expand table


Feature AutoGen Agent Framework
Azure AI AzureAIChatCompletionClient FoundryChatClient / FoundryAgent
Anthropic AnthropicChatCompletionClient 🚧 Planned
Ollama OllamaChatCompletionClient 🚧 Planned
Caching ChatCompletionCache wrapper 🚧 Planned

Python

Python

AutoGen Model Clients

from autogen_ext.models.openai import OpenAIChatCompletionClient, 
AzureOpenAIChatCompletionClient
# OpenAI
client = OpenAIChatCompletionClient(
    model="gpt-5", 
    api_key="your-key"
)
# Azure OpenAI
client = AzureOpenAIChatCompletionClient(
    azure_endpoint="https://your-endpoint.openai.azure.com/", 
    azure_deployment="gpt-5",
    api_version="2024-12-01",
    api_key="your-key"
)
Agent Framework ChatClients

from agent_framework.openai import OpenAIChatCompletionClient 
from azure.identity import AzureCliCredential
# OpenAI (reads API key from environment)
client = OpenAIChatCompletionClient(model="gpt-5")
# Azure OpenAI (pass explicit Azure routing inputs) 
client = OpenAIChatCompletionClient(
    model="gpt-5", 
    azure_endpoint="https://your-endpoint.openai.azure.com/", 
    api_version="2024-12-01",
    credential=AzureCliCredential(),
)


For detailed examples, see:
OpenAI Chat Completion Client - Basic OpenAI chat-completions setup
Azure OpenAI Chat Completion Client - Azure OpenAI with explicit routing and 
authentication
Foundry Chat Client - Foundry project inference with the current Python client

Agent Framework's OpenAIChatClient provides Responses API support for both direct OpenAI 
and Azure OpenAI routing, including reasoning models and structured responses not available in 
AutoGen:

Python

For Responses API examples, see:
Azure Responses Client Basic - Azure OpenAI with the Responses client 
OpenAI Responses Client Basic - OpenAI responses integration

This section maps single‑agent features between AutoGen and Agent Framework. With a client in 
place, create an agent, attach tools, and choose between non‑streaming and streaming 
execution.

Once you have a model client configured, the next step is creating agents. Both frameworks 
provide similar agent abstractions, but with different default behaviors and configuration options.

Responses API Support (Agent Framework Exclusive)

from agent_framework.openai import OpenAIChatClient 
from azure.identity import AzureCliCredential
# Azure OpenAI with Responses API 
azure_responses_client = OpenAIChatClient(
    model="gpt-5", 
    azure_endpoint="https://your-endpoint.openai.azure.com/", 
    api_version="2024-12-01",
    credential=AzureCliCredential(),
)
# OpenAI with Responses API
openai_responses_client = OpenAIChatClient(model="gpt-5")

Single-Agent Feature Mapping

Basic Agent Creation and Execution


Python

Python

AutoGen AssistantAgent

from autogen_agentchat.agents import AssistantAgent
agent = AssistantAgent(
    name="assistant",
    model_client=client,
    system_message="You are a helpful assistant.", 
    tools=[my_tool],
    max_tool_iterations=1  # Single-turn by default
)
# Execution
result = await agent.run(task="What's the weather?")
Agent Framework Agent

from agent_framework import Agent, tool
from agent_framework.openai import OpenAIChatClient
# Create simple tools for the example 
@tool
def get_weather(location: str) -> str:
    """Get weather for a location.""" 
    return f"Weather in {location}: sunny"
@tool
def get_time() -> str:
    """Get current time."""
    return "Current time: 2:30 PM"
# Create client
client = OpenAIChatClient(model="gpt-5")
async def example():
    # Direct creation with default options
    agent = Agent( 
        name="assistant",
        client=client,
        instructions="You are a helpful assistant.", 
        tools=[get_weather],  # Multi-turn by default 
        default_options={
            "temperature": 0.7,
            "max_tokens": 1000,
        }
    )
    # Factory method (more convenient)


Key Differences:
Default behavior: Agent automatically iterates through tool calls, while AssistantAgent 
requires explicit max_tool_iterations setting
Runtime configuration: Agent.run() accepts tools as a keyword argument and other 
options via the options dict parameter for per-invocation customization
Options system: Agent Framework uses TypedDict-based options (e.g., OpenAIChatOptions) 
for type safety and IDE autocomplete. Options are passed via default_options at 
construction and options at runtime
Factory methods: Agent Framework provides convenient factory methods directly from chat 
clients
State management: Agent is stateless and doesn't maintain conversation history between 
invocations, unlike AssistantAgent which maintains conversation history as part of its state

To continue conversations with Agent, use AgentSession to manage conversation history:

Python

    agent = client.as_agent(
        name="assistant",
        instructions="You are a helpful assistant.", 
        tools=[get_weather],
        default_options={"temperature": 0.7} 
    )
    # Execution with runtime tool and options configuration 
    result = await agent.run(
        "What's the weather?",
        tools=[get_time],  # Can add tools at runtime (keyword arg) 
        options={"tool_choice": "auto"}  # Other options go in options dict
    )

Managing Conversation State with AgentSession

# Assume we have an agent from previous examples 
async def conversation_example():
    # Create a new session that will be reused 
    session = agent.create_session()
    # First interaction - session is empty
    result1 = await agent.run("What's 2+2?", session=session) 
    print(result1.text)  # "4"
    # Continue conversation - session contains previous messages
    result2 = await agent.run("What about that number times 10?", session=session) 
    print(result2.text)  # "40" (understands "that number" refers to 4)


Stateless by default: quick demo

Python

For conversation session examples, see:
Foundry Chat Client with Session - Conversation state management with Foundry project 
inference
OpenAI Chat Completion Client with Session - Session usage patterns
Redis-backed Sessions - Persisting conversation state externally

AutoGen still exposes an OpenAIAssistantAgent, but current Agent Framework Python guidance 
no longer uses a Python Assistants-specific surface. Migrate to the Responses client for direct 
OpenAI or Azure OpenAI work, or use FoundryAgent when you need a service-managed agent:

Python

For comparable current Python examples, see:
OpenAI with Code Interpreter - Hosted tool workflow with the Responses client 
OpenAI with File Search - Hosted file search with the Responses client
Foundry Hosted Agent - Service-managed agent pattern in Foundry

    # AgentSession can use external storage, similar to ChatCompletionContext in 
AutoGen

# Without a session (two independent invocations) 
r1 = await agent.run("What's 2+2?") 
print(r1.text)  # for example, "4"
r2 = await agent.run("What about that number times 10?")
print(r2.text)  # Likely ambiguous without prior context; cannot be "40"
# With a session (shared context across calls)
session = agent.create_session()
print((await agent.run("What's 2+2?", session=session)).text)  # "4"
print((await agent.run("What about that number times 10?", session=session)).text)  # 
"40"

OpenAI Assistant Agent Equivalence

from agent_framework.openai import OpenAIChatClient 
from agent_framework.foundry import FoundryAgent

Streaming Support


Both frameworks stream tokens in real time—from clients and from agents—to keep UIs 
responsive.

Python

Python

Tip: In Agent Framework, both clients and agents yield the same update shape; you can read 
chunk.text in either case. Note that for chat clients, tools goes in the options dict, while for
agents, tools remains a direct keyword argument.

Understanding how messages work is crucial for effective agent communication. Both 
frameworks provide different approaches to message creation and handling, with AutoGen using

AutoGen Streaming

# Model client streaming
async for chunk in client.create_stream(messages):
    if isinstance(chunk, str):
        print(chunk, end="")
# Agent streaming
async for event in agent.run_stream(task="Hello"):
    if isinstance(event, ModelClientStreamingChunkEvent):
        print(event.content, end="") 
    elif isinstance(event, TaskResult):
        print("Final result received")
Agent Framework Streaming

# Assume we have client, agent, and tools from previous examples 
async def streaming_example():
    # Chat client streaming - tools go in options dict 
    async for chunk in client.get_response(
        "Hello",
        options={"tools": tools}, 
        stream=True,
    ):
        if chunk.text:
            print(chunk.text, end="")
    # Agent streaming - tools can be keyword arg on agents
    async for chunk in agent.run("Hello", tools=tools, stream=True):
        if chunk.text:
            print(chunk.text, end="", flush=True)

Message Types and Creation


separate message classes and Agent Framework using a unified message system.

Python

Python

Key Differences:
AutoGen uses separate message classes ( TextMessage, MultiModalMessage) with a source 
field

AutoGen Message Types

from autogen_agentchat.messages import TextMessage, MultiModalMessage 
from autogen_core.models import UserMessage
# Text message
text_msg = TextMessage(content="Hello", source="user")
# Multi-modal message
multi_modal_msg = MultiModalMessage(
    content=["Describe this image", image_data], 
    source="user"
)
# Convert to model format for use with model clients 
user_message = text_msg.to_model_message()
Agent Framework Message Types

from agent_framework import Message, Content 
import base64
# Text message
text_msg = Message(role="user", contents=["Hello"])
# Supply real image bytes, or use a data: URI/URL via Content.from_uri() 
image_bytes = b"<your_image_bytes>"
image_b64 = base64.b64encode(image_bytes).decode()
image_uri = f"data:image/jpeg;base64,{image_b64}"
# Multi-modal message with mixed content 
multi_modal_msg = Message(
    role="user",
    contents=[
        Content.from_text(text="Describe this image"), 
        Content.from_uri(uri=image_uri, media_type="image/jpeg")
    ]
)


Agent Framework uses a unified Message with typed content objects and a role field 
Agent Framework messages use Role enum (USER, ASSISTANT, SYSTEM, TOOL) instead of 
string sources

Tools extend agent capabilities beyond text generation. The frameworks take different 
approaches to tool creation, with Agent Framework providing more automated schema 
generation.

Python

Python

Tool Creation and Integration

AutoGen FunctionTool

from autogen_core.tools import FunctionTool
async def get_weather(location: str) -> str:
    """Get weather for a location.""" 
    return f"Weather in {location}: sunny"
# Manual tool creation 
tool = FunctionTool(
    func=get_weather,
    description="Get weather information"
)
# Use with agent
agent = AssistantAgent(name="assistant", model_client=client, tools=[tool])
Agent Framework @tool

from agent_framework import tool 
from typing import Annotated
from pydantic import Field
@tool
def get_weather(
    location: Annotated[str, Field(description="The location to get weather for")] 
) -> str:
    """Get weather for a location.""" 
    return f"Weather in {location}: sunny"
# Direct use with agent (automatic conversion)
agent = Agent(name="assistant", client=client, tools=[get_weather])


For detailed examples, see:
OpenAI Chat Completion Agent Basic - Simple OpenAI chat-completions agent 
OpenAI with Function Tools - Agent with custom tools
Azure OpenAI Basic - Azure OpenAI agent setup

Agent Framework provides hosted tools that are not available in AutoGen:

Python

For detailed examples, see:
Foundry with Code Interpreter - Code execution tool 
Foundry with Hosted MCP - Hosted MCP tool integration 
OpenAI with Web Search - Web search integration
Requirements and caveats:
Hosted tools are only available on models/accounts that support them. Verify entitlements 
and model support for your provider before enabling these tools.
Configuration differs by provider; follow the prerequisites in each sample for setup and 
permissions.
Not every model supports every hosted tool (for example, web search vs code interpreter). 
Choose a compatible model in your environment.

Hosted Tools (Agent Framework Exclusive)

from agent_framework.openai import OpenAIChatClient
# Responses client with a model that supports hosted tools 
client = OpenAIChatClient(model="gpt-5")
# Hosted tools are created from the client 
code_tool = client.get_code_interpreter_tool() 
search_tool = client.get_web_search_tool()
agent = client.as_agent(
    name="researcher",
    instructions="Use the available hosted tools to research answers.", 
    tools=[code_tool, search_tool]
)

７ Note


Key Difference: Agent Framework handles tool iteration automatically at the agent level. Unlike 
AutoGen's max_tool_iterations parameter, Agent Framework agents continue tool execution 
until completion by default, with built-in safety mechanisms to prevent infinite loops.

For advanced tool integration, both frameworks support Model Context Protocol (MCP), enabling 
agents to interact with external services and data sources. Agent Framework provides more 
comprehensive built-in support.

AutoGen has basic MCP support through extensions (specific implementation details vary by 
version).

Python

Python Agent Framework 1.23 uses the MCP SDK 2.x high-level client lifecycle. WebSocket 
transport and MCP Tasks aren't supported. For application-owned connections, enter an

AutoGen supports local code execution tools, but this feature is planned for future Agent 
Framework versions.

MCP Server Support

AutoGen MCP Support

Agent Framework MCP Support

from agent_framework import Agent, MCPStdioTool, MCPStreamableHTTPTool 
from agent_framework.openai import OpenAIChatClient
# Create client for the example
client = OpenAIChatClient(model="gpt-5")
# Stdio MCP server 
mcp_tool = MCPStdioTool(
    name="filesystem",
    command="uvx mcp-server-filesystem", 
    args=["/allowed/directory"]
)
# HTTP streaming MCP
http_mcp = MCPStreamableHTTPTool(
    name="http_mcp", 
    url="http://localhost:8000/mcp"
)
agent = Agent(name="assistant", client=client, tools=[mcp_tool])


mcp.Client and pass it through mcp_client=; otherwise, continue to pass command= or url= and 
let Agent Framework own the connection.
For MCP examples, see:
OpenAI with Local MCP - Using MCP with the chat-completions client
OpenAI with Hosted MCP - Using hosted MCP services with the Responses client 
Foundry with Local MCP - Using MCP with Foundry project inference
Foundry with Hosted MCP - Using hosted MCP with Foundry

One powerful pattern is using agents themselves as tools, enabling hierarchical agent 
architectures. Both frameworks support this pattern with different implementations.

Python

Python

Agent-as-a-Tool Pattern

AutoGen AgentTool

from autogen_agentchat.tools import AgentTool
# Create specialized agent 
writer = AssistantAgent(
    name="writer",
    model_client=client,
    system_message="You are a creative writer."
)
# Wrap as tool
writer_tool = AgentTool(agent=writer)
# Use in coordinator (requires disabling parallel tool calls) 
coordinator_client = OpenAIChatCompletionClient(
    model="gpt-5", 
    parallel_tool_calls=False
)
coordinator = AssistantAgent(
    name="coordinator", 
    model_client=coordinator_client, 
    tools=[writer_tool]
)
Agent Framework as_tool()


Explicit migration note: In AutoGen, set parallel_tool_calls=False on the coordinator's model 
client when wrapping agents as tools to avoid concurrency issues when invoking the same agent 
instance. In Agent Framework, as_tool() does not require disabling parallel tool calls as agents 
are stateless by default.

Agent Framework introduces middleware capabilities that AutoGen lacks. Middleware enables 
powerful cross-cutting concerns like logging, security, and performance monitoring.

Python

from agent_framework import Agent
# Assume we have client from previous examples 
# Create specialized agent
writer = Agent(
    name="writer", 
    client=client, 
    instructions="You are a creative writer."
)
# Convert to tool
writer_tool = writer.as_tool(
    name="creative_writer", 
    description="Generate creative content", 
    arg_name="request", 
    arg_description="What to write"
)
# Use in coordinator 
coordinator = Agent(
    name="coordinator", 
    client=client, 
    tools=[writer_tool]
)

Middleware (Agent Framework Feature)

from agent_framework import Agent, AgentContext, FunctionInvocationContext 
from typing import Callable, Awaitable
# Assume we have client from previous examples 
async def logging_middleware(
    context: AgentContext,
    call_next: Callable[[], Awaitable[None]]
) -> None:
    print(f"Agent {context.agent.name} starting")
    await call_next()
    print(f"Agent {context.agent.name} completed")


Benefits:
Security: Input validation and content filtering 
Observability: Logging, metrics, and tracing 
Performance: Caching and rate limiting
Error handling: Graceful degradation and retry logic
For detailed middleware examples, see:
Function-based Middleware - Simple function middleware 
Class-based Middleware - Object-oriented middleware 
Exception Handling Middleware - Error handling patterns 
State Middleware - State management across agents

Sometimes you don't want a model-backed agent at all—you want a deterministic or API-backed 
agent with custom logic. Both frameworks support building custom agents, but the patterns 
differ.

Python

async def security_middleware(
    context: FunctionInvocationContext,
    call_next: Callable[[], Awaitable[None]] 
) -> None:
    if "password" in str(context.arguments): 
        print("Blocking function call with sensitive data")
        return  # Don't call call_next() 
    await call_next()
agent = Agent( 
    name="secure_agent",
    client=client,
    middleware=[logging_middleware, security_middleware]
)

Custom Agents

AutoGen: Subclass BaseChatAgent

from typing import Sequence
from autogen_agentchat.agents import BaseChatAgent
from autogen_agentchat.base import Response
from autogen_agentchat.messages import BaseChatMessage, TextMessage, StopMessage 
from autogen_core import CancellationToken
class StaticAgent(BaseChatAgent):
    def __init__(self, name: str = "static", description: str = "Static responder") -> 


Notes:
Implement on_messages(...) and return a Response with a chat message. 
Optionally implement on_reset(...) to clear internal state between runs.

Python

None:
        super().__init__(name, description)
    @property
    def produced_message_types(self) -> Sequence[type[BaseChatMessage]]:  # Which 
message types this agent produces
        return (TextMessage,)
    async def on_messages(self, messages: Sequence[BaseChatMessage], 
cancellation_token: CancellationToken) -> Response:
        # Always return a static response
        return Response(chat_message=TextMessage(content="Hello from AutoGen custom 
agent", source=self.name))

Agent Framework: Extend BaseAgent (run-centric)

from collections.abc import AsyncIterable, Awaitable, Sequence 
from typing import Any, Literal, overload
from agent_framework import (
    AgentResponse, 
    AgentResponseUpdate, 
    AgentSession, 
    BaseAgent,
    Message,
    Content,
    ResponseStream, 
    normalize_messages,
)
class StaticAgent(BaseAgent):
    @overload
    def run(
        self,
        messages: str | Message | Sequence[str | Message] | None = None, 
        *,
        stream: Literal[False] = False, 
        session: AgentSession | None = None, 
        **kwargs: Any,
    ) -> Awaitable[AgentResponse]: ...
    @overload
    def run(
        self,
        messages: str | Message | Sequence[str | Message] | None = None, 
        *,


Notes:
To satisfy SupportsAgentRun, implement run(...) with the stream and non-stream return 
contract.
BaseAgent provides create_session() / get_session(); keep custom state in session.state.

        stream: Literal[True],
        session: AgentSession | None = None, 
        **kwargs: Any,
    ) -> ResponseStream[AgentResponseUpdate, AgentResponse]: ...
    def run(
        self,
        messages: str | Message | Sequence[str | Message] | None = None, 
        *,
        stream: bool = False,
        session: AgentSession | None = None, 
        **kwargs: Any,
    ) -> Awaitable[AgentResponse] | ResponseStream[AgentResponseUpdate, 
AgentResponse]:
        normalized_messages = normalize_messages(messages) 
        response_text = "Hello from AF custom agent"
        async def _run_non_streaming() -> AgentResponse:
            reply = Message(role="assistant", contents= 
[Content.from_text(response_text)])
            if session is not None:
                stored = session.state.setdefault("memory", {}).setdefault("messages", 
[])
                stored.extend(normalized_messages)
                stored.append(reply)
            return AgentResponse(messages=[reply])
        async def _run_streaming() -> AsyncIterable[AgentResponseUpdate]:
            yield AgentResponseUpdate(contents=[Content.from_text(response_text)], 
role="assistant")
            if session is not None:
                reply = Message(role="assistant", contents=
[Content.from_text(response_text)])
                stored = session.state.setdefault("memory", {}).setdefault("messages", 
[])
                stored.extend(normalized_messages)
                stored.append(reply)
        if stream:
            return ResponseStream(_run_streaming(), 
finalizer=AgentResponse.from_updates)
        return _run_non_streaming()


Persist custom conversation state in session.state (or via history/context providers) so it 
survives across turns.
See the full sample: Custom Agent

Next, let's look at multi‑agent orchestration—the area where the frameworks differ most.

The multi-agent programming models represent the most significant difference between the two 
frameworks.

AutoGen provides two programming models:
1. autogen-core: Low-level, event-driven programming with RoutedAgent and message
subscriptions
2. Team abstraction: High-level, run-centric model built on top of autogen-core

Python

Challenges:
Low-level model is too complex for most users
High-level model can become limiting for complex behaviors 
Bridging between the two models adds implementation complexity

Multi-Agent Feature Mapping
Programming Model Overview

AutoGen's Dual Model Approach

# Low-level autogen-core (complex) 
class MyAgent(RoutedAgent):
    @message_handler
    async def handle_message(self, message: TextMessage, ctx: MessageContext) -> 
None:
        # Handle specific message types
        pass
# High-level Team (easier but limited) 
team = RoundRobinGroupChat(
    participants=[agent1, agent2], 
    termination_condition=StopAfterNMessages(5)
)
result = await team.run(task="Collaborate on this task")


Agent Framework provides a single Workflow abstraction that combines the best of both 
approaches:

Python

For detailed workflow examples, see:
Workflow Basics - Introduction to executors and edges 
Agents in Workflow - Integrating agents in workflows 
Workflow Streaming - Real-time workflow execution
Benefits:
Unified model: Single abstraction for all complexity levels
Type safety: Strongly typed inputs and outputs
Graph visualization: Clear data flow representation
Flexible composition: Mix agents, functions, and sub-workflows

The Agent Framework's Workflow abstraction is inspired by AutoGen's experimental GraphFlow 
feature, but represents a significant evolution in design philosophy:

Agent Framework's Unified Workflow Model

from agent_framework import WorkflowBuilder, executor, WorkflowContext 
from typing_extensions import Never
# Assume we have agent1 and agent2 from previous examples 
@executor(id="agent1")
async def agent1_executor(input_msg: str, ctx: WorkflowContext[str]) -> None:
    response = await agent1.run(input_msg) 
    await ctx.send_message(response.text)
@executor(id="agent2")
async def agent2_executor(input_msg: str, ctx: WorkflowContext[Never, str]) -> None:
    response = await agent2.run(input_msg)
    await ctx.yield_output(response.text)  # Final output
# Build typed data flow graph
workflow = (WorkflowBuilder(start_executor=agent1_executor)
           .add_edge(agent1_executor, agent2_executor) 
           .build())
# Example usage (would be in async context)
# result = await workflow.run("Initial input")

Workflow vs GraphFlow


GraphFlow: Control-flow based where edges are transitions and messages are broadcast to 
all agents; transitions are conditioned on broadcasted message content
Workflow: Data-flow based where messages are routed through specific edges and 
executors are activated by edges, with support for concurrent execution.

The diagram below contrasts AutoGen's control-flow GraphFlow (left) with Agent Framework's 
data-flow Workflow (right). GraphFlow models agents as nodes with conditional transitions and 
broadcasts. Workflow models executors (agents, functions, or sub-workflows) connected by typed 
edges; it also supports request/response pauses and checkpointing.

mermaid

In practice:
GraphFlow uses agents as nodes and broadcasts messages; edges represent conditional 
transitions.

Visual Overview

flowchart LR
  subgraph AutoGenGraphFlow
    direction TB
    U[User / Task] --> A[Agent A] 
    A -->|success| B[Agent B]
    A -->|retry| C[Agent C]
    A -. broadcast .- B
    A -. broadcast .- C
  end
  subgraph AgentFrameworkWorkflow
    direction TB
    I[Input] --> E1[Executor 1]
    E1 -->|"str"| E2[Executor 2]
    E1 -->|"image"| E3[Executor 3] 
    E3 -->|"str"| E2
    E2 --> OUT[(Final Output)]
  end
  R[Request / Response Gate] 
  E2 -. request .-> R
  R -. resume .-> E2
  CP[Checkpoint]
  E1 -. save .-> CP 
  CP -. load .-> E1


Workflow routes typed messages along edges. Nodes (executors) can be agents, pure 
functions, or sub-workflows.
Request/response lets a workflow pause for external input; checkpointing persists progress 
and enables resume.

Python

Python

Code Comparison
1) Sequential + Conditional

# AutoGen GraphFlow (fluent builder) — writer → reviewer → editor (conditional) 
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import DiGraphBuilder, GraphFlow
writer = AssistantAgent(name="writer", description="Writes a draft", 
model_client=client)
reviewer = AssistantAgent(name="reviewer", description="Reviews the draft", 
model_client=client)
editor = AssistantAgent(name="editor", description="Finalizes the draft", 
model_client=client)
graph = ( 
    DiGraphBuilder()
    .add_node(writer).add_node(reviewer).add_node(editor) 
    .add_edge(writer, reviewer)  # always
    .add_edge(reviewer, editor, condition=lambda msg: "approve" in 
msg.to_model_text()) 
    .set_entry_point(writer)
).build()
team = GraphFlow(participants=[writer, reviewer, editor], graph=graph) 
result = await team.run(task="Draft a short paragraph about solar power")

# Agent Framework Workflow — sequential executors with conditional logic 
from agent_framework import WorkflowBuilder, executor, WorkflowContext 
from typing_extensions import Never
@executor(id="writer")
async def writer_exec(task: str, ctx: WorkflowContext[str]) -> None:
    await ctx.send_message(f"Draft: {task}")
@executor(id="reviewer")
async def reviewer_exec(draft: str, ctx: WorkflowContext[str]) -> None:
    decision = "approve" if "solar" in draft.lower() else "revise" 
    await ctx.send_message(f"{decision}:{draft}")
@executor(id="editor")


Python

Python

async def editor_exec(msg: str, ctx: WorkflowContext[Never, str]) -> None:
    if msg.startswith("approve:"):
        await ctx.yield_output(msg.split(":", 1)[1])
    else:
        await ctx.yield_output("Needs revision")
workflow_seq = ( 
    WorkflowBuilder(start_executor=writer_exec)
    .add_edge(writer_exec, reviewer_exec) 
    .add_edge(reviewer_exec, editor_exec) 
    .build()
)

2) Fan‑out + Join (ALL vs ANY)

# AutoGen GraphFlow — A → (B, C) → D with ALL/ANY join
from autogen_agentchat.teams import DiGraphBuilder, GraphFlow 
A, B, C, D = agent_a, agent_b, agent_c, agent_d
# ALL (default): D runs after both B and C 
g_all = (
    DiGraphBuilder() 
    .add_node(A).add_node(B).add_node(C).add_node(D) 
    .add_edge(A, B).add_edge(A, C)
    .add_edge(B, D).add_edge(C, D) 
    .set_entry_point(A)
).build()
# ANY: D runs when either B or C completes 
g_any = (
    DiGraphBuilder()
    .add_node(A).add_node(B).add_node(C).add_node(D)
    .add_edge(A, B).add_edge(A, C)
    .add_edge(B, D, activation_group="join_d", activation_condition="any") 
    .add_edge(C, D, activation_group="join_d", activation_condition="any") 
    .set_entry_point(A)
).build()

# Agent Framework Workflow — A → (B, C) → aggregator (ALL vs ANY)
from agent_framework import WorkflowBuilder, executor, WorkflowContext 
from typing_extensions import Never
@executor(id="A")
async def start(task: str, ctx: WorkflowContext[str]) -> None:
    await ctx.send_message(f"B:{task}", target_id="B") 
    await ctx.send_message(f"C:{task}", target_id="C")
@executor(id="B")


Python

async def branch_b(text: str, ctx: WorkflowContext[str]) -> None:
    await ctx.send_message(f"B_done:{text}")
@executor(id="C")
async def branch_c(text: str, ctx: WorkflowContext[str]) -> None:
    await ctx.send_message(f"C_done:{text}")
@executor(id="join_any")
async def join_any(msg: str, ctx: WorkflowContext[Never, str]) -> None:
    await ctx.yield_output(f"First: {msg}")  # ANY join (first arrival)
@executor(id="join_all")
async def join_all(msg: str, ctx: WorkflowContext[str, str]) -> None:
    state = await ctx.get_executor_state() or {"items": []} 
    state["items"].append(msg)
    await ctx.set_executor_state(state)
    if len(state["items"]) >= 2:
        await ctx.yield_output(" | ".join(state["items"]))  # ALL join
wf_any = ( 
    WorkflowBuilder(start_executor=start)
    .add_edge(start, branch_b).add_edge(start, branch_c) 
    .add_edge(branch_b, join_any).add_edge(branch_c, join_any) 
    .build()
)
wf_all = ( 
    WorkflowBuilder(start_executor=start)
    .add_edge(start, branch_b).add_edge(start, branch_c) 
    .add_edge(branch_b, join_all).add_edge(branch_c, join_all) 
    .build()
)

3) Targeted Routing (no broadcast)

from agent_framework import WorkflowBuilder, executor, WorkflowContext 
from typing_extensions import Never
@executor(id="ingest")
async def ingest(task: str, ctx: WorkflowContext[str]) -> None:
    # Route selectively using target_id 
    if task.startswith("image:"):
        await ctx.send_message(task.removeprefix("image:"), target_id="vision") 
    else:
        await ctx.send_message(task, target_id="writer")
@executor(id="writer")
async def write(text: str, ctx: WorkflowContext[Never, str]) -> None:
    await ctx.yield_output(f"Draft: {text}")
@executor(id="vision")


What to notice:
GraphFlow broadcasts messages and uses conditional transitions. Join behavior is 
configured via target‑side activation and per‑edge
activation_group/ activation_condition (for example, group both edges into join_d with 
activation_condition="any").
Workflow routes data explicitly; use target_id to select downstream executors. Join 
behavior lives in the receiving executor (for example, yield on first input vs wait for all), or 
via orchestration builders/aggregators.
Executors in Workflow are free‑form: wrap a Agent, a function, or a sub‑workflow and mix 
them within the same graph.

The table below summarizes the fundamental differences between AutoGen's GraphFlow and 
Agent Framework's Workflow:

Aspect AutoGen GraphFlow Agent Framework Workflow 
Flow Type Control flow (edges are transitions) Data flow (edges route messages) 
Node Types Agents only Agents, functions, sub-workflows
Activation Message broadcast Edge-based activation
Type Safety Limited Strong typing throughout
Composability Limited Highly composable

async def caption(image_ref: str, ctx: WorkflowContext[Never, str]) -> None:
    await ctx.yield_output(f"Caption: {image_ref}")
workflow = ( 
    WorkflowBuilder(start_executor=ingest)
    .add_edge(ingest, write) 
    .add_edge(ingest, caption) 
    .build()
)
# Example usage (async):
# await workflow.run("Summarize the benefits of solar power") 
# await workflow.run("image:https://example.com/panel.jpg")

Key Differences

ﾉ Expand table

Nesting Patterns


Python

AutoGen nesting characteristics:
Nested team receives all messages from outer team
Nested team messages are broadcast to all outer team participants 
Shared message context across all levels

Python

AutoGen Team Nesting

# Inner team
inner_team = RoundRobinGroupChat(
    participants=[specialist1, specialist2], 
    termination_condition=StopAfterNMessages(3)
)
# Outer team with nested team as participant 
outer_team = RoundRobinGroupChat(
    participants=[coordinator, inner_team, reviewer],  # Team as participant 
    termination_condition=StopAfterNMessages(10)
)
# Messages are broadcasted to all participants including nested team 
result = await outer_team.run("Complex task requiring collaboration")

Agent Framework Workflow Nesting

from agent_framework import WorkflowExecutor, WorkflowBuilder
# Assume we have executors from previous examples
# specialist1_executor, specialist2_executor, coordinator_executor, reviewer_executor
# Create sub-workflow
sub_workflow = (WorkflowBuilder(start_executor=specialist1_executor)
               .add_edge(specialist1_executor, specialist2_executor) 
               .build())
# Wrap as executor
sub_workflow_executor = WorkflowExecutor(
    workflow=sub_workflow, 
    id="sub_process"
)
# Use in parent workflow
parent_workflow = (WorkflowBuilder(start_executor=coordinator_executor)
                  .add_edge(coordinator_executor, sub_workflow_executor)
                  .add_edge(sub_workflow_executor, reviewer_executor)
                  .build())


Agent Framework nesting characteristics:
Isolated input/output through WorkflowExecutor
No message broadcasting - data flows through specific connections 
Independent state management for each workflow level

Group chat patterns enable multiple agents to collaborate on complex tasks. Here's how 
common patterns translate between frameworks.

AutoGen Implementation:

Python

Agent Framework Implementation:

Python

For detailed orchestration examples, see:
Sequential Agents - Round-robin style agent execution

Group Chat Patterns

RoundRobinGroupChat Pattern

from autogen_agentchat.teams import RoundRobinGroupChat 
from autogen_agentchat.conditions import StopAfterNMessages
team = RoundRobinGroupChat( 
    participants=[agent1, agent2, agent3],
    termination_condition=StopAfterNMessages(10)
)
result = await team.run("Discuss this topic")

from agent_framework.orchestrations import SequentialBuilder
# Assume we have agent1, agent2, agent3 from previous examples
# Sequential workflow through participants
workflow = SequentialBuilder(participants=[agent1, agent2, agent3]).build()
# Example usage (would be in async context) 
async def sequential_example():
    # Each agent appends to shared conversation
    async for event in workflow.run("Discuss this topic", stream=True):
        if event.type == "output":
            conversation_history = event.data  # list[Message]


Sequential Custom Executors - Custom executor patterns
For concurrent execution patterns, Agent Framework also provides:

Python

For concurrent execution examples, see:
Concurrent Agents - Parallel agent execution
Concurrent Custom Executors - Custom parallel patterns 
Concurrent with Custom Aggregator - Result aggregation patterns

AutoGen Implementation:

Python

Agent Framework Implementation:

Python

from agent_framework.orchestrations import ConcurrentBuilder
# Assume we have agent1, agent2, agent3 from previous examples
# Concurrent workflow for parallel processing
workflow = (ConcurrentBuilder(participants=[agent1, agent2, agent3])
           .build())
# Example usage (would be in async context) 
async def concurrent_example():
    # All agents process the input concurrently
    async for event in workflow.run("Process this in parallel", stream=True):
        if event.type == "output":
            results = event.data  # Combined results from all agents

MagenticOneGroupChat Pattern

from autogen_agentchat.teams import MagenticOneGroupChat
team = MagenticOneGroupChat( 
    participants=[researcher, coder, executor],
    model_client=coordinator_client, 
    termination_condition=StopAfterNMessages(20)
)
result = await team.run("Complex research and analysis task")

from typing import cast
from agent_framework import (
    AgentResponseUpdate,


Agent Framework Customization Options:
The Magentic workflow provides extensive customization options:
Manager configuration: Use a Agent with custom instructions and model settings 
Round limits: max_round_count, max_stall_count, max_reset_count
Event streaming: Use output events ( event.type == "output") with AgentResponseUpdate 
data for streaming
Agent specialization: Custom instructions and tools per agent
Human-in-the-loop: Plan review, tool approval, and stall intervention

Python

    Agent,
    Message,
)
from agent_framework.orchestrations import (
    MAGENTIC_EVENT_TYPE_AGENT_DELTA, 
    MAGENTIC_EVENT_TYPE_ORCHESTRATOR, 
    MagenticBuilder,
)
from agent_framework.openai import OpenAIChatClient
# Create a manager agent for orchestration 
manager_agent = Agent(
    name="MagenticManager",
    description="Orchestrator that coordinates the workflow",
    instructions="You coordinate a team to complete complex tasks efficiently.", 
    client=OpenAIChatClient(),
)
workflow = MagenticBuilder( 
    participants=[researcher, coder],
    manager_agent=manager_agent, 
    max_round_count=20, 
    max_stall_count=3, 
    max_reset_count=2,
).build()
# Example usage (would be in async context) 
async def magentic_example():
    output: str | None = None
    async for event in workflow.run("Complex research task", stream=True):
        if event.type == "output":
            output_messages = cast(list[Message], event.data)
            if output_messages:
                output = output_messages[-1].text

# Advanced customization example with human-in-the-loop 
from typing import cast


For detailed Magentic examples, see:

from agent_framework import (
    AgentResponseUpdate, 
    Agent,
    WorkflowEvent,
)
from agent_framework.orchestrations import (
    MAGENTIC_EVENT_TYPE_AGENT_DELTA, 
    MAGENTIC_EVENT_TYPE_ORCHESTRATOR, 
    MagenticBuilder, 
    MagenticHumanInterventionDecision, 
    MagenticHumanInterventionKind, 
    MagenticHumanInterventionReply, 
    MagenticHumanInterventionRequest,
)
from agent_framework.openai import OpenAIChatClient
# Create manager agent with custom configuration 
manager_agent = Agent(
    name="MagenticManager",
    description="Orchestrator for complex tasks", 
    instructions="Custom orchestration instructions...", 
    client=OpenAIChatClient(model="gpt-4o"),
)
workflow = ( 
    MagenticBuilder(
        participants=[researcher_agent, coder_agent, analyst_agent], 
        enable_plan_review=True,
        manager_agent=manager_agent,
        max_round_count=15,      # Limit total rounds 
        max_stall_count=2,       # Trigger stall handling 
        max_reset_count=1,       # Allow one reset on failure
    )
    .with_human_input_on_stall()  # Enable human intervention on stalls 
    .build()
)
# Handle human intervention requests during execution
async for event in workflow.run("Complex task", stream=True):
    if event.type == "request_info" and event.request_type is 
MagenticHumanInterventionRequest:
        req = cast(MagenticHumanInterventionRequest, event.data) 
        if req.kind == MagenticHumanInterventionKind.PLAN_REVIEW:
            # Review and approve the plan
            reply = MagenticHumanInterventionReply( 
                decision=MagenticHumanInterventionDecision.APPROVE
            )
            async for ev in workflow.run(responses={event.request_id: reply}, 
stream=True):
                pass  # Handle continuation


Basic Magentic Workflow - Standard orchestrated multi-agent workflow 
Magentic with Checkpointing - Persistent orchestrated workflows 
Magentic Human Plan Review - Human-in-the-loop plan review

The Agent Framework roadmap includes several AutoGen patterns currently in development:
Swarm pattern: Handoff-based agent coordination 
SelectorGroupChat: LLM-driven speaker selection

A key new feature in Agent Framework's Workflow is the concept of request and response, which 
allows workflows to pause execution and wait for external input before continuing. This capability 
is not present in AutoGen's Team abstraction and enables sophisticated human-in-the-loop
patterns.

AutoGen's Team abstraction runs continuously once started and doesn't provide built-in 
mechanisms to pause execution for human input. Any human-in-the-loop functionality requires 
custom implementations outside the framework.

Agent Framework provides built-in request-response capabilities where any executor can send 
requests using ctx.request_info() and handle responses with the @response_handler decorator.

Python

Future Patterns

Human-in-the-Loop with Request Response

AutoGen Limitations

Agent Framework Request-Response API

from agent_framework import ( 
    WorkflowBuilder, WorkflowContext,
    Executor, handler, response_handler
)
from dataclasses import dataclass
# Assume we have agent_executor defined elsewhere
# Define typed request payload 
@dataclass
class ApprovalRequest:
    """Request human approval for agent output.""" 
    content: str = ""
    agent_name: str = ""


Agent Framework provides streaming APIs to handle the pause-resume cycle:

Python

# Workflow executor that requests human approval 
class ReviewerExecutor(Executor):
    @handler
    async def review_content(
        self,
        agent_response: str,
        ctx: WorkflowContext
    ) -> None:
        # Request human input with structured data 
        approval_request = ApprovalRequest(
            content=agent_response,
            agent_name="writer_agent"
        )
        await ctx.request_info(request_data=approval_request, response_type=str)
    @response_handler
    async def handle_approval_response(
        self,
        original_request: ApprovalRequest, 
        decision: str,
        ctx: WorkflowContext
    ) -> None:
        decision_lower = decision.strip().lower() 
        original_content = original_request.content
        if decision_lower == "approved":
            await ctx.yield_output(f"APPROVED: {original_content}")
        else:
            await ctx.yield_output(f"REVISION NEEDED: {decision}")
# Build workflow with human-in-the-loop 
reviewer = ReviewerExecutor(id="reviewer")
workflow = (WorkflowBuilder(start_executor=agent_executor)
           .add_edge(agent_executor, reviewer) 
           .build())
Running Human-in-the-Loop Workflows

# Assume we have workflow defined from previous examples 
async def run_with_human_input():
    pending_responses = None 
    completed = False
    while not completed:
        # First iteration starts the workflow; subsequent iterations pass responses 
back


For human-in-the-loop workflow examples, see:
Guessing Game with Human Input - Interactive workflow with user feedback 
Workflow as Agent with Human Input - Nested workflows with human interaction

Another key advantage of Agent Framework's Workflow over AutoGen's Team abstraction is built-
in support for checkpointing and resuming execution. This enables workflows to be paused, 
persisted, and resumed later from any checkpoint, providing fault tolerance and enabling long-
running or asynchronous workflows.

AutoGen's Team abstraction does not provide built-in checkpointing capabilities. Any persistence 
or recovery mechanisms must be implemented externally, often requiring complex state 
management and serialization logic.

Agent Framework provides comprehensive checkpointing through FileCheckpointStorage and 
the checkpoint_storage constructor parameter on WorkflowBuilder. Checkpoints capture:
Executor state: Local state for each executor using ctx.set_executor_state()

        stream = (
            workflow.run(responses=pending_responses, stream=True) 
            if pending_responses
            else workflow.run("initial input", stream=True) 
        )
        events = [event async for event in stream] 
        pending_responses = None
        # Collect human requests and outputs 
        for event in events:
            if event.type == "request_info":
                # Display request to human and collect response
                request_data = event.data  # ApprovalRequest instance 
                print(f"Review needed: {request_data.content}")
                human_response = input("Enter 'approved' or revision notes: ") 
                pending_responses = {event.request_id: human_response}
            elif event.type == "output":
                print(f"Final result: {event.data}")
                completed = True

Checkpointing and Resuming Workflows

AutoGen Limitations

Agent Framework Checkpointing


State: Cross-executor state using ctx.set_state()
Message queues: Pending messages between executors 
Workflow position: Current execution progress and next steps

Python
from agent_framework import (
    FileCheckpointStorage, WorkflowBuilder, WorkflowContext,
    Executor, handler
)
from typing_extensions import Never
class ProcessingExecutor(Executor):
    @handler
    async def process(self, data: str, ctx: WorkflowContext[str]) -> None:
        # Process the data
        result = f"Processed: {data.upper()}" 
        print(f"Processing: '{data}' -> '{result}'")
        # Persist executor-local state
        prev_state = await ctx.get_executor_state() or {} 
        count = prev_state.get("count", 0) + 1
        await ctx.set_executor_state({
            "count": count,
            "last_input": data,
            "last_output": result
        })
        # Persist shared state for other executors 
        ctx.set_state("original_input", data) 
        ctx.set_state("processed_output", result)
        await ctx.send_message(result)
class FinalizeExecutor(Executor):
    @handler
    async def finalize(self, data: str, ctx: WorkflowContext[Never, str]) -> None:
        result = f"Final: {data}" 
        await ctx.yield_output(result)
# Configure checkpoint storage
checkpoint_storage = FileCheckpointStorage(storage_path="./checkpoints") 
processing_executor = ProcessingExecutor(id="processing") 
finalize_executor = FinalizeExecutor(id="finalize")
# Build workflow with checkpointing enabled
workflow = (WorkflowBuilder(start_executor=processing_executor, 
checkpoint_storage=checkpoint_storage)
           .add_edge(processing_executor, finalize_executor) 
           .build())
# Example usage (would be in async context) 
async def checkpoint_example():


Agent Framework provides APIs to list, inspect, and resume from specific checkpoints:

Python

    # Run workflow - checkpoints are created automatically
    async for event in workflow.run("input data", stream=True):
        print(f"Event: {event}")
Resuming from Checkpoints

from typing_extensions import Never
from agent_framework import (
    Executor,
    FileCheckpointStorage, 
    WorkflowContext, 
    WorkflowBuilder, 
    handler,
)
class UpperCaseExecutor(Executor):
    @handler
    async def process(self, text: str, ctx: WorkflowContext[str]) -> None:
        result = text.upper()
        await ctx.send_message(result)
class ReverseExecutor(Executor):
    @handler
    async def process(self, text: str, ctx: WorkflowContext[Never, str]) -> None:
        result = text[::-1]
        await ctx.yield_output(result)
def create_workflow(checkpoint_storage: FileCheckpointStorage): 
    """Create a workflow with two executors and checkpointing."""
    upper_executor = UpperCaseExecutor(id="upper") 
    reverse_executor = ReverseExecutor(id="reverse")
    return (WorkflowBuilder(start_executor=upper_executor, 
checkpoint_storage=checkpoint_storage)
           .add_edge(upper_executor, reverse_executor) 
           .build())
# Assume we have checkpoint_storage from previous examples 
checkpoint_storage = FileCheckpointStorage(storage_path="./checkpoints")
async def checkpoint_resume_example():
    # Create workflow instance to get its configured name
    new_workflow = create_workflow(checkpoint_storage)
    # List available checkpoints 
    checkpoints = await 
checkpoint_storage.list_checkpoints(workflow_name=new_workflow.name)


Checkpoint with Human-in-the-Loop Integration:
Checkpointing works seamlessly with human-in-the-loop workflows, allowing workflows to be 
paused for human input and resumed later. When resuming from a checkpoint that contains 
pending requests, those requests will be re-emitted as events:

Python

    # Display checkpoint information 
    for checkpoint in checkpoints:
        print(f"Checkpoint {checkpoint.checkpoint_id}: iteration= 
{checkpoint.iteration_count}")
    # Resume from a specific checkpoint 
    if checkpoints:
        chosen_checkpoint_id = checkpoints[0].checkpoint_id
        async for event in new_workflow.run( 
            checkpoint_id=chosen_checkpoint_id,
            checkpoint_storage=checkpoint_storage, 
            stream=True,
        ):
            print(f"Resumed event: {event}")
Advanced Checkpointing Features

# Assume we have workflow, checkpoint_id, and checkpoint_storage from previous 
examples
async def resume_with_pending_requests_example():
    # Resume from checkpoint - pending requests will be re-emitted 
    request_info_events = []
    async for event in workflow.run(
        checkpoint_id=checkpoint_id, 
        checkpoint_storage=checkpoint_storage, 
        stream=True,
    ):
        if event.type == "request_info":
            request_info_events.append(event)
    # Handle re-emitted pending request 
    responses = {}
    for event in request_info_events:
        response = handle_request(event.data) 
        responses[event.request_id] = response
    # Send response back to workflow
    async for event in workflow.run(responses=responses, stream=True):
        print(f"Event: {event}")
Key Benefits


Compared to AutoGen, Agent Framework's checkpointing provides:
Automatic persistence: No manual state management required
Granular recovery: Resume from any superstep boundary
State isolation: Separate executor-local and shared state 
Human-in-the-loop integration: Seamless pause-resume with human input 
Fault tolerance: Robust recovery from failures or interruptions

For comprehensive checkpointing examples, see:
Checkpoint with Resume - Basic checkpointing and interactive resume
Checkpoint with Human-in-the-Loop - Persistent workflows with human approval gates 
Sub-workflow Checkpoint - Checkpointing nested workflows
Magentic Checkpoint - Checkpointing orchestrated multi-agent workflows

Both AutoGen and Agent Framework provide observability capabilities, but with different 
approaches and features.

AutoGen has native support for OpenTelemetry with instrumentation for:
Runtime tracing: SingleThreadedAgentRuntime and GrpcWorkerAgentRuntime
Tool execution: BaseTool with execute_tool spans following GenAI semantic conventions 
Agent operations: BaseChatAgent with create_agent and invoke_agent spans

Python

Practical Examples

Observability

AutoGen Observability

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider 
from autogen_core import SingleThreadedAgentRuntime
# Configure OpenTelemetry
tracer_provider = TracerProvider() 
trace.set_tracer_provider(tracer_provider)
# Pass to runtime
runtime = SingleThreadedAgentRuntime(tracer_provider=tracer_provider)


Agent Framework provides comprehensive observability through multiple approaches:
Zero-code setup: Automatic instrumentation via environment variables 
Manual configuration: Programmatic setup with custom parameters 
Rich telemetry: Agents, workflows, and tool execution tracking
Console output: Built-in console logging and visualization

Python

Key Differences:
Setup complexity: Agent Framework offers simpler zero-code setup options
Scope: Agent Framework provides broader coverage including workflow-level observability 
Visualization: Agent Framework includes built-in console output and development UI 
Configuration: Agent Framework offers more flexible configuration options
For detailed observability examples, see:
Zero-code Setup - Environment variable configuration 
Manual Setup - Programmatic configuration
Agent Observability - Single agent telemetry
Workflow Observability - Multi-agent workflow tracing

Agent Framework Observability

from agent_framework import Agent
from agent_framework.observability import configure_otel_providers 
from agent_framework.openai import OpenAIChatClient
# Zero-code setup via environment variables
# Set OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
# Or manual setup 
configure_otel_providers()
# Create client for the example
client = OpenAIChatClient(model="gpt-5")
async def observability_example():
    # Observability is automatically applied to all agents and workflows
    agent = Agent(name="assistant", client=client)
    result = await agent.run("Hello")  # Automatically traced

Conclusion


This migration guide provides a comprehensive mapping between AutoGen and Microsoft Agent 
Framework, covering everything from basic agent creation to complex multi-agent workflows. 
Key takeaways for migration:
Single-agent migration is straightforward, with similar APIs and enhanced capabilities in 
Agent Framework
Multi-agent patterns require rethinking your approach from event-driven to data-flow 
based architectures, but if you already familiar with GraphFlow, the transition will be easier 
Agent Framework offers additional features like middleware, hosted tools, and typed 
workflows
For additional examples and detailed implementation guidance, refer to the Agent Framework 
samples directory.

The Agent Framework provides samples across several other important areas:
Conversations: Conversation samples - Managing conversation state and context 
Multimodal Input: Multimodal samples - Working with images and other media types 
Context Providers: Context Provider samples - External context integration patterns

Last updated on 10/23/2026

Additional Sample Categories

Next steps
Quickstart Guide


