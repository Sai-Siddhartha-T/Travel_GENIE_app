MCP Tool Integration

#
# Search documentation using MCP
#
kind: Workflow 
trigger:
  kind: OnConversationStart 
  id: docs_search
  actions:
    - kind: SetVariable
      variable: Local.SearchQuery
      value: =System.LastMessage.Text
    # Search Microsoft Learn 
    - kind: InvokeMcpTool
      id: search_docs
      serverUrl: https://learn.microsoft.com/api/mcp 
      toolName: microsoft_docs_search
      conversationId: =System.ConversationId 
      arguments:
        query: =Local.SearchQuery 
      output:
        result: Local.SearchResults 
        autoSend: true
    # Summarize results with agent 
    - kind: InvokeAzureAgent
      id: summarize
      agent:
        name: SummaryAgent
      conversationId: =System.ConversationId 
      input:
        messages: =UserMessage("Summarize these search results")
Next Steps


InvokeMcpTool - MCP server tool integration 
InvokeFunctionTool - Direct function invocation from workflows 
FunctionTools - Agent with function tools
ToolApproval - Human approval for tool execution 
CustomerSupport - Complex support ticket workflow 
DeepResearch - Research workflow with multiple agents
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026


Microsoft Agent Framework Workflows 
- Observability
Observability provides insights into the internal state and behavior of workflows during 
execution. This includes logging, metrics, and tracing capabilities that help monitor and debug 
workflows.

Aside from the standard GenAI telemetry , Agent Framework Workflows emits additional spans, 
logs, and metrics to provide deeper insights into workflow execution. These observability features 
help developers understand the flow of messages, the performance of executors, and any errors 
that might occur.

Please refer to Enabling Observability for instructions on enabling observability in your 
applications.

The following spans are emitted during workflow execution:

Span Name Description
workflow.build Emitted for each workflow build.
workflow.session Outer span representing the entire lifetime of a workflow execution, from
start until stop or error.
workflow_invoke Emitted for each input-to-halt cycle within a workflow session.
executor.process 
{executor_id}

Emitted for each executor processing a message. The executor ID is 
appended to the span name.

 Tip
Observability is a framework-wide feature and is not limited to workflows. For more 
information, see Observability.

Enable Observability

Workflow Spans

ﾉ Expand table


Span Name Description
edge_group.process Emitted for each edge group processing a message.
message.send Emitted for each message sent from an executor to another executor.

Spans carry attributes that provide additional context about the operation. The following 
attributes are set on workflow spans:

Attribute Span(s) Description
workflow.id workflow.build,
workflow.session

The unique identifier of the workflow.

workflow.name workflow.session The name of the workflow.
workflow.description workflow.session The description of the workflow.
workflow.definition workflow.build The JSON definition of the workflow graph.
session.id workflow.session The unique session identifier.
executor.id executor.process The unique identifier of the executor.
executor.type executor.process The type name of the executor. 
executor.input executor.process The input message. Only set when sensitive
data is enabled.
executor.output executor.process The output of the executor. Only set when
sensitive data is enabled.
message.type executor.process,
message.send

The type name of the message.

message.content message.send The message content. Only set when sensitive
data is enabled.
message.source_id message.send The ID of the executor that sent the message.
message.target_id message.send The ID of the target executor, if specified.
edge_group.type edge_group.process The type of the edge group.
edge_group.delivered edge_group.process Whether the message was delivered

Span Attributes

ﾉ Expand table


Attribute Span(s) Description
(boolean).
edge_group.delivery_status edge_group.process The delivery outcome (see Edge Group
Delivery Status).
error.type Any span on error The exception type name.

Span events are structured log entries attached to spans, providing a timeline of key moments 
within each span.

Event Name Span(s) Description
build.started workflow.build Emitted when the build process begins.
build.validation_completed workflow.build Emitted when build validation passes.
build.completed workflow.build Emitted when the build completes successfully.
build.error workflow.build Emitted when the build fails.
session.started workflow.session Emitted when a workflow session begins. 
session.completed workflow.session Emitted when a workflow session completes.
session.error workflow.session Emitted when a workflow session encounters an error.
workflow.started workflow_invoke Emitted when a workflow invocation begins.
workflow.completed workflow_invoke Emitted when a workflow invocation completes.
workflow.error workflow_invoke Emitted when a workflow invocation encounters an error.

When an executor sends a message to another executor, the message.send span is created as a 
child of the executor.process span. However, the executor.process span of the target executor is 
not a child of the message.send span because the execution is not nested. Instead, the
executor.process span of the target executor is linked to the message.send span of the source 
executor. This linking creates a traceable path through the workflow execution without implying a
nested call hierarchy.

Span Events

ﾉ Expand table

Links between Spans


The same linking approach applies to edge_group.process spans, which are linked to the source 
message.send spans for causality tracking. This supports fan-in scenarios where multiple source
spans contribute to a single processing span.

Edge group processing spans include delivery status attributes that indicate the outcome of 
message routing through each edge group. The edge_group.delivery_status attribute is set to 
one of the following values:

Status Description
delivered The message was delivered to the target executor.
dropped type mismatch The target executor cannot handle the message type.
dropped target mismatch The message specified a target that does not match this edge. 
dropped condition false The edge routing condition evaluated to false.
exception An exception occurred during edge processing.
buffered The message was buffered, waiting for additional messages (fan-in).

The edge_group.delivered boolean attribute provides a quick check for whether the message was 
successfully delivered.

Workflow telemetry can be enabled through the WithOpenTelemetry extension method on the 
workflow builder. The WorkflowTelemetryOptions class provides fine-grained control over which 
spans are emitted:

Option Default Description
EnableSensitiveData false Includes raw inputs, outputs, and message content in span attributes.
DisableWorkflowBuild false Disables workflow.build spans.
DisableWorkflowRun false Disables workflow.session and workflow_invoke spans.

Edge Group Delivery Status

ﾉ Expand table

Telemetry Configuration

ﾉ Expand table


Option Default Description
DisableExecutorProcess false Disables executor.process spans.
DisableEdgeGroupProcess false Disables edge_group.process spans.
DisableMessageSend false Disables message.send spans.

Learn about state isolation in workflows. 
Learn how to visualize workflows.
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

２ Warning
Enabling sensitive data causes raw message content, executor inputs, and executor outputs 
to be included in telemetry. Only enable this in secure environments where telemetry data is 
appropriately protected.
Next Steps


Microsoft Agent Framework Workflows -
Using Workflows as Agents
This document provides an overview of how to use Workflows as Agents in Microsoft Agent 
Framework.

Sometimes you've built a sophisticated workflow with multiple agents, custom executors, and 
complex logic - but you want to use it just like any other agent. That's exactly what workflow 
agents let you do. By wrapping your workflow as an Agent, you can interact with it through the 
same familiar API you'd use for a simple chat agent.

Unified Interface: Interact with complex workflows using the same API as simple agents 
API Compatibility: Integrate workflows with existing systems that support the Agent 
interface
Composability: Use workflow agents as building blocks in larger agent systems or other 
workflows
Session Management: Leverage agent sessions for conversation state and resumption 
Streaming Support: Get real-time updates as the workflow executes

When you convert a workflow to an agent:
1. The workflow is validated to ensure its start executor can accept the required input types 
2. A session is created to manage conversation state
3. Input messages are routed to the workflow's start executor
4. Workflow events are converted to agent response updates
5. External input requests (from RequestInfoExecutor) are surfaced as function calls

To use a workflow as an agent, the workflow's start executor must be able to handle 
IEnumerable<ChatMessage> as input. This is automatically satisfied when using agent-based

Overview

Key Benefits

How It Works

Requirements


executors created with AsAIAgent.

Use the AsAIAgent() extension method to convert any compatible workflow into an agent:

C#

Parameter Type Description
id string? Optional unique identifier for the
agent. Auto-generated if not 
provided.
name string? Optional display name for the
agent.
description string? Optional description of the agent's
purpose.

Create a Workflow Agent

using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Workflows; 
using Microsoft.Extensions.AI;
// Create agents
AIAgent researchAgent = chatClient.AsAIAgent("You are a researcher. Research and 
gather information on the given topic.");
AIAgent writerAgent = chatClient.AsAIAgent("You are a writer. Write clear, engaging 
content based on research.");
AIAgent reviewerAgent = chatClient.AsAIAgent("You are a reviewer. Review the content 
and provide a final polished version.");
// Build a sequential workflow
var workflow = new WorkflowBuilder(researchAgent)
    .AddEdge(researchAgent, writerAgent) 
    .AddEdge(writerAgent, reviewerAgent) 
    .Build();
// Convert the workflow to an agent
AIAgent workflowAgent = workflow.AsAIAgent(
    id: "content-pipeline",
    name: "Content Pipeline Agent",
    description: "A multi-agent workflow that researches, writes, and reviews content"
);
AsAIAgent Parameters
ﾉ Expand table


Parameter Type Description
executionEnvironment IWorkflowExecutionEnvironment? Optional execution environment.
Defaults to 
InProcessExecution.OffThread or
InProcessExecution.Concurrent 
based on workflow configuration.
includeExceptionDetails bool If true, includes exception
messages in error content. Defaults 
to false.
includeWorkflowOutputsInResponse bool If true, transforms outgoing
workflow outputs into content in 
agent responses. Defaults to false.

Each conversation with a workflow agent requires a session to manage state:

C#

For simple use cases where you want the complete response:

C#

Using Workflow Agents
Creating a Session

// Create a new session for the conversation
AgentSession session = await workflowAgent.CreateSessionAsync();
Non-Streaming Execution

var messages = new List<ChatMessage>
{
    new(ChatRole.User, "Write an article about renewable energy trends in 2025")
};
AgentResponse response = await workflowAgent.RunAsync(messages, session);
foreach (ChatMessage message in response.Messages)
{
    Console.WriteLine($"{message.AuthorName}: {message.Text}");
}
Streaming Execution


For real-time updates as the workflow executes:

C#

When a workflow contains executors that request external input (using RequestInfoExecutor), 
these requests are surfaced as function calls in the agent response:

C#

Workflow agent sessions can be serialized for persistence and resumed later:

C#

var messages = new List<ChatMessage>
{
    new(ChatRole.User, "Write an article about renewable energy trends in 2025")
};
await foreach (AgentResponseUpdate update in 
workflowAgent.RunStreamingAsync(messages, session))
{
    // Process streaming updates from each agent in the workflow 
    if (!string.IsNullOrEmpty(update.Text))
    {
        Console.Write(update.Text); 
    }
}
Handling External Input Requests

await foreach (AgentResponseUpdate update in 
workflowAgent.RunStreamingAsync(messages, session))
{
    // Check for function call requests
    foreach (AIContent content in update.Contents) 
    {
        if (content is FunctionCallContent functionCall) 
        {
            // Handle the external input request
            Console.WriteLine($"Workflow requests input: {functionCall.Name}"); 
            Console.WriteLine($"Request data: {functionCall.Arguments}");
            // Provide the response in the next message 
        }
    }
}
Session Serialization and Resumption


Wrap a multi-agent workflow as a single agent for use in applications:

Use workflow agents as components in larger systems:

// Serialize the session state
JsonElement serializedSession = await workflowAgent.SerializeSessionAsync(session);
// Store serializedSession to your persistence layer...
// Later, resume the session
AgentSession resumedSession = await 
workflowAgent.DeserializeSessionAsync(serializedSession);
// Continue the conversation
await foreach (var update in workflowAgent.RunStreamingAsync(newMessages, 
resumedSession))
{
    Console.Write(update.Text);
}

） Important
A serialized workflow-agent session contains the inner workflow checkpoint. If your 
application reconstructs the workflow before deserializing or running the session, every 
inner agent must be recreated with the same ChatClientAgentOptions.Id (and, if a Name is 
set, the same Name).
The id passed to workflow.AsAIAgent(...) identifies only the outer workflow agent. It does 
not stabilize the executor identities of agents inside the workflow. For configuration 
guidance, see Rehydrating from Checkpoints.
Use Cases
1. Complex Agent Pipelines

User Request --> [Workflow Agent] --> Final Response
                      |
                      +-- Researcher Agent
                      +-- Writer Agent  
                      +-- Reviewer Agent
2. Agent Composition


A workflow agent can be used as a tool by another agent 
Multiple workflow agents can be orchestrated together 
Workflow agents can be nested within other workflows

Expose complex workflows through APIs that expect the standard Agent interface, enabling:
Chat interfaces that use sophisticated backend workflows 
Integration with existing agent-based systems
Gradual migration from simple agents to complex workflows

Learn how to handle requests and responses in workflows 
Learn how to manage state in workflows
Learn how to create checkpoints and resume from them 
Learn how to monitor workflows
Learn about state isolation in workflows
Learn how to visualize workflows
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

3. API Integration

Next Steps


Microsoft Agent Framework Workflows 
- Visualization
Sometimes a workflow that has multiple executors and complex interactions can be hard to 
understand from just reading the code. Visualization can help you see the structure of the 
workflow more clearly, so that you can verify that it has the intended design.
Workflow visualization can be achieved via extension methods on the Workflow class: 
ToMermaidString(), and ToDotString(), which generate Mermaid diagram format and Graphviz
DOT format respectively.

C#

To create an image file from the DOT format, you can use GraphViz tools with the following 
command:

Bash

For a complete working implementation with visualization, see the Visualization sample .
The exported diagram will look similar to the following for the example workflow:

using Microsoft.Agents.AI.Workflows;
// Create a workflow with a fan-out and fan-in pattern 
var workflow = new WorkflowBuilder(dispatcher)
    .AddFanOutEdge(dispatcher, [researcher, marketer, legal]) 
    .AddFanInBarrierEdge([researcher, marketer, legal], aggregator) 
    .Build();
// Mermaid diagram 
Console.WriteLine(workflow.ToMermaidString());
// DiGraph string 
Console.WriteLine(workflow.ToDotString());

dotnet run | tail -n +20 | dot -Tpng -o workflow.png

 Tip
To export visualization images you need to install GraphViz .


mermaid

or in Graphviz DOT format:
The Mermaid diagram above also represents the Graphviz DOT format output, rendered as a 
directed graph.

Start executors: Green background with "(Start)" label
Regular executors: Blue background with executor ID
Fan-in nodes: Golden background with ellipse shape (DOT) or double circles (Mermaid)

Normal edges: Solid arrows
Conditional edges: Dashed/dotted arrows with "conditional" labels 
Fan-out/Fan-in: Automatic routing through intermediate nodes

Top-down layout: Clear hierarchical flow visualization
Subgraph clustering: Nested workflows shown as grouped clusters 
Automatic positioning: GraphViz handles optimal node placement

flowchart TD
  dispatcher["dispatcher (Start)"];
  researcher["researcher"]; 
  marketer["marketer"];
  legal["legal"];
  aggregator["aggregator"]; 
  fan_in__aggregator__e3a4ff58((fan-in))
  legal --> fan_in__aggregator__e3a4ff58; 
  marketer --> fan_in__aggregator__e3a4ff58; 
  researcher --> fan_in__aggregator__e3a4ff58; 
  fan_in__aggregator__e3a4ff58 --> aggregator; 
  dispatcher --> researcher;
  dispatcher --> marketer;
  dispatcher --> legal;

Visualization Features
Node Styling

Edge Styling

Layout Options

Next steps


Last updated on 08/25/2026

Orchestrations


Workflow orchestrations
Agent Framework provides several built-in multi-agent orchestration patterns:

Pattern Description
Sequential Agents execute one after another in a defined order 
Concurrent Agents execute in parallel
Handoff Agents transfer control to each other based on context 
Group Chat Agents collaborate in a shared conversation
Magentic A manager agent dynamically coordinates specialized agents

Last updated on 08/25/2026

ﾉ Expand table

 Tip
Orchestrations support human-in-the-loop interactions through tool approval and request 
info. Agents can use approval-required tools that pause the workflow for human review 
before execution. See Human-in-the-Loop and the sequential orchestration HITL tutorial 
for details.
Next steps
Sequential Orchestration


Microsoft Agent Framework Workflows 
Orchestrations - Sequential
In sequential orchestration, agents are organized in a pipeline. Each agent processes the task in 
turn, passing its output to the next agent in the sequence. This is ideal for workflows where each 
step builds upon the previous one, such as document review, data processing pipelines, or multi-
stage reasoning.

） Important
By default, each agent in the sequence consumes the previous agent's full conversation —
both the input messages provided to the previous agent and its response messages. You can


How to create a sequential pipeline of agents
How to chain agents where each builds upon the previous output 
How to add human-in-the-loop approval for sensitive tool calls 
How to mix agents with custom executors for specialized tasks 
How to track the conversation flow through the pipeline

In sequential orchestration, agents are organized in a pipeline where each agent processes the 
task in turn, passing output to the next agent in the sequence.

C#

configure agents to consume only the previous agent's response messages instead. See 
Controlling Context Between Agents for details.
What You'll Learn

Define Your Agents

Set Up the Azure OpenAI Client

using System;
using System.Collections.Generic; 
using System.Linq;
using System.Threading.Tasks;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI.Workflows; 
using Microsoft.Extensions.AI;
using Microsoft.Agents.AI;
// 1) Set up the Azure OpenAI client
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ??
    throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini"; 
var client = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,


Create specialized agents that will work in sequence:

C#

Build the workflow using AgentWorkflowBuilder:

C#

Execute the workflow and process the events:

C#

ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

// 2) Helper method to create translation agents
static ChatClientAgent GetTranslationAgent(string targetLanguage, IChatClient 
chatClient) =>
    new(chatClient,
        $"You are a translation assistant who only responds in {targetLanguage}. 
Respond to any " +
        $"input by outputting the name of the input language and then translating the 
input to {targetLanguage}.");
// Create translation agents for sequential processing
var translationAgents = (from lang in (string[])["French", "Spanish", "English"]
                         select GetTranslationAgent(lang, client));
Set Up the Sequential Orchestration

// 3) Build sequential workflow
var workflow = AgentWorkflowBuilder.BuildSequential(translationAgents);
Run the Sequential Workflow

// 4) Run the workflow
var messages = new List<ChatMessage> { new(ChatRole.User, "Hello, world!") };
await using StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, 
messages);
await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
string? lastExecutorId = null; 
List<ChatMessage> result = []; 
await foreach (WorkflowEvent evt in run.WatchStreamAsync())
{
    if (evt is AgentResponseUpdateEvent e)


plaintext

Sequential orchestrations support human-in-the-loop interactions through tool approval. When 
agents use tools wrapped with ApprovalRequiredAIFunction, the workflow pauses and emits a
RequestInfoEvent containing a ToolApprovalRequestContent. External systems (such as a human 
operator) can inspect the tool call, approve or reject it, and the workflow resumes accordingly.

    {
        if (e.ExecutorId != lastExecutorId)
        {
            lastExecutorId = e.ExecutorId;
            Console.WriteLine();
            Console.Write($"{e.ExecutorId}: ");
        }
        Console.Write(e.Update.Text);
    }
    else if (evt is WorkflowOutputEvent outputEvt) 
    {
        result = outputEvt.As<List<ChatMessage>>()!; 
        break;
    }
}
// Display final result 
Console.WriteLine();
foreach (var message in result)
{
    Console.WriteLine($"{message.Role}: {message.Text}");
}
Sample Output

French_Translation: User: Hello, world!
French_Translation: Assistant: English detected. Bonjour, le monde ! 
Spanish_Translation: Assistant: French detected. ¡Hola, mundo! 
English_Translation: Assistant: Spanish detected. Hello, world!
Sequential Orchestration with Human-in-the-Loop


Create agents where sensitive tools are wrapped with ApprovalRequiredAIFunction:

C#

 Tip
For more details on the request and response model, see Human-in-the-Loop.
Define Agents with Approval-Required Tools

ChatClientAgent deployAgent = new(
    client,


Build the sequential workflow normally. The approval flow is handled through the event stream:

C#

    "You are a DevOps engineer. Check staging status first, then deploy to 
production.",
    "DeployAgent",
    "Handles deployments", 
    [
        AIFunctionFactory.Create(CheckStagingStatus),
        new ApprovalRequiredAIFunction(AIFunctionFactory.Create(DeployToProduction))
    ]);
ChatClientAgent verifyAgent = new(
    client,
    "You are a QA engineer. Verify that the deployment was successful and summarize 
the results.",
    "VerifyAgent",
    "Verifies deployments");
Build and Run with Approval Handling

var workflow = AgentWorkflowBuilder.BuildSequential([deployAgent, verifyAgent]);
await foreach (WorkflowEvent evt in run.WatchStreamAsync())
{
    if (evt is RequestInfoEvent e &&
        e.Request.TryGetDataAs(out ToolApprovalRequestContent? approvalRequest))
    {
        await run.SendResponseAsync(
            e.Request.CreateResponse(approvalRequest.CreateResponse(approved: true))); 
    }
}

７ Note
AgentWorkflowBuilder.BuildSequential() supports tool approval out of the box — no 
additional configuration is needed. When an agent calls a tool wrapped with
ApprovalRequiredAIFunction, the workflow automatically pauses and emits a 
RequestInfoEvent.

 Tip
For a complete runnable example of this approval flow, see the GroupChatToolApproval 
sample . The same RequestInfoEvent handling pattern applies to other orchestrations.


Tool approval lets a human accept or reject a specific tool call, but a sequential orchestration 
does not include a built-in step to pause for free-form user feedback between agents, and it 
cannot return control to a previous agent. When an agent needs to interactively ask the user for 
more information and iterate before continuing; for example, collecting booking details before it 
calls a reservation tool; use one of the following approaches instead:
Handoff orchestration is interactive by default: when an agent responds without handing 
off, control returns to the user for the next input, enabling multi-turn back-and-forth within 
the orchestration. Restrict each agent to a single handoff target to approximate a sequential 
flow that still pauses for user input.
A custom workflow built with WorkflowBuilder and a RequestPort lets you send a typed 
request to the user at any point and route the response back to an executor, which you can 
place before or after your agents in the pipeline.

Sequential Processing: Each agent processes the output of the previous agent in order 
AgentWorkflowBuilder.BuildSequential(): Creates a pipeline workflow from a collection of 
agents
ChatClientAgent: Represents an agent backed by a chat client with specific instructions 
InProcessExecution.RunStreamingAsync(): Runs the workflow and returns a StreamingRun 
for real-time event streaming
Event Handling: Monitor agent progress through AgentResponseUpdateEvent and 
completion through WorkflowOutputEvent
Tool Approval: Wrap sensitive tools with ApprovalRequiredAIFunction to require human 
approval before execution
RequestInfoEvent: Emitted when a tool requires approval; contains
ToolApprovalRequestContent with the tool call details
Interactive HITL: Sequential orchestration covers tool approval; for interactive back-and-
forth where an agent gathers more information from the user, use handoff orchestration or 
a custom RequestPort workflow

）Note: The author created this article with assistance from AI. Learn more

Beyond Tool Approval: Interactive Feedback

Key Concepts

Next steps
Concurrent Orchestration


Last updated on 10/26/2026


Microsoft Agent Framework Workflows 
Orchestrations - Concurrent
Concurrent orchestration enables multiple agents to work on the same task in parallel. Each
agent processes the input independently, and their results are collected and aggregated. This 
approach is well-suited for scenarios where diverse perspectives or solutions are valuable, such as 
brainstorming, ensemble reasoning, or voting systems.

How to define multiple agents with different expertise
How to orchestrate these agents to work concurrently on a single task 
How to collect and process the results
In concurrent orchestration, multiple agents work on the same task simultaneously and 
independently, providing diverse perspectives on the same input.

C#

What You'll Learn

Set Up the Azure OpenAI Client


Create multiple specialized agents that will work on the same task concurrently:

C#

using System;
using System.Collections.Generic; 
using System.Linq;
using System.Threading.Tasks;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI.Workflows; 
using Microsoft.Extensions.AI;
using Microsoft.Agents.AI;
// 1) Set up the Azure OpenAI client
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ??
    throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini"; 
var client = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Define Your Agents

// 2) Helper method to create translation agents
static ChatClientAgent GetTranslationAgent(string targetLanguage, IChatClient 
chatClient) =>
    new(chatClient,
        $"You are a translation assistant who only responds in {targetLanguage}. 
Respond to any " +
        $"input by outputting the name of the input language and then translating the 
input to {targetLanguage}.");
// Create translation agents for concurrent processing
var translationAgents = (from lang in (string[])["French", "Spanish", "English"]
                         select GetTranslationAgent(lang, client));


Build the workflow using AgentWorkflowBuilder to run agents in parallel:

C#

Execute the workflow and process events from all agents running simultaneously:

C#

plaintext

Set Up the Concurrent Orchestration

// 3) Build concurrent workflow
var workflow = AgentWorkflowBuilder.BuildConcurrent(translationAgents);
Run the Concurrent Workflow and Collect Results

// 4) Run the workflow
var messages = new List<ChatMessage> { new(ChatRole.User, "Hello, world!") };
await using StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, 
messages);
await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
List<ChatMessage> result = new();
await foreach (WorkflowEvent evt in run.WatchStreamAsync())
{
    if (evt is AgentResponseUpdateEvent e) 
    {
        Console.WriteLine($"{e.ExecutorId}: {e.Update.Text}"); 
    }
    else if (evt is WorkflowOutputEvent outputEvt)
    {
        result = outputEvt.As<List<ChatMessage>>()!; 
        break;
    }
}
// Display aggregated results from all agents 
Console.WriteLine("===== Final Aggregated Results ====="); 
foreach (var message in result)
{
    Console.WriteLine($"{message.Role}: {message.Text}");
}
Sample Output


Parallel Execution: All agents process the input simultaneously and independently 
AgentWorkflowBuilder.BuildConcurrent(): Creates a concurrent workflow from a collection 
of agents
Automatic Aggregation: Results from all agents are automatically collected into the final 
result
Event Streaming: Real-time monitoring of agent progress through
AgentResponseUpdateEvent
Diverse Perspectives: Each agent brings its unique expertise to the same problem

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

French_Agent: English detected. Bonjour, le monde ! 
Spanish_Agent: English detected. ¡Hola, mundo! 
English_Agent: English detected. Hello, world!
===== Final Aggregated Results =====
User: Hello, world!
Assistant: English detected. Bonjour, le monde ! 
Assistant: English detected. ¡Hola, mundo! 
Assistant: English detected. Hello, world!
Key Concepts

Next steps
Sequential Orchestration


Microsoft Agent Framework Workflows 
Orchestrations - Handoff
Handoff orchestration allows agents to transfer control to one another based on the context or 
user request. Each agent can "handoff" the conversation to another agent with the appropriate 
expertise, ensuring that the right agent handles each part of the task. This is particularly useful in
customer support, expert systems, or any scenario requiring dynamic delegation.
Internally, the handoff orchestration is implemented using a mesh topology where agents are 
connected directly without an orchestrator. Each agent can decide when to hand off the 
conversation based on predefined rules or the content of the messages.

７ Note
Handoff orchestration only supports Agent and the agents must support local tools 
execution.
Differences Between Handoff and Agent-as-Tools


While agent-as-tools is commonly considered as a multi-agent pattern and it might look similar 
to handoff at first glance, there are fundamental differences between the two:
Control Flow: In handoff orchestration, control is explicitly passed between agents based on 
defined rules. Each agent can decide to hand off the entire task to another agent. There is 
no central authority managing the workflow. In contrast, agent-as-tools involves a primary 
agent that delegates sub tasks to other agents and once the agent completes the sub task, 
control returns to the primary agent.
Task Ownership: In handoff, the agent receiving the handoff takes full ownership of the
task. In agent-as-tools, the primary agent retains overall responsibility for the task, while 
other agents are treated as tools to assist in specific subtasks.
Context Management: In handoff orchestration, the conversation is handed off to another 
agent entirely. The receiving agent has full context of what has been done so far. In agent-
as-tools, the primary agent manages the overall context and might provide only relevant 
information to the tool agents as needed.

How to create specialized agents for different domains
How to configure handoff rules between agents
How to build interactive workflows with dynamic agent routing 
How to handle multi-turn conversations with agent switching 
How to implement tool approval for sensitive operations (HITL) 
How to use checkpointing for durable handoff workflows
In handoff orchestration, agents can transfer control to one another based on context, allowing 
for dynamic routing and specialized expertise handling.

C#

What You'll Learn

Set Up the Azure OpenAI Client

using System;
using System.Collections.Generic; 
using System.Threading.Tasks;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI.Workflows; 
using Microsoft.Extensions.AI;
using Microsoft.Agents.AI;
// 1) Set up the Azure OpenAI client


Create domain-specific agents and a triage agent for routing:

C#

var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ?? 
    throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini"; 
var client = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Define Your Specialized Agents

// 2) Create specialized agents
ChatClientAgent historyTutor = client.AsAIAgent(new ChatClientAgentOptions
{
    Id = "history-tutor",
    Name = "history_tutor",
    Description = "Specialist agent for historical questions", 
    ChatOptions = new()
    {
        Instructions = "You provide assistance with historical queries. Explain 
important events and context clearly. Only respond about history."
    } 
});
ChatClientAgent mathTutor = client.AsAIAgent(new ChatClientAgentOptions
{
    Id = "math-tutor",
    Name = "math_tutor",
    Description = "Specialist agent for math questions", 
    ChatOptions = new()
    {
        Instructions = "You provide help with math problems. Explain your reasoning at 
each step and include examples. Only respond about math."
    } 
});
ChatClientAgent triageAgent = client.AsAIAgent(new ChatClientAgentOptions


Define which agents can hand off to which other agents:

C#

Handle multi-turn conversations with dynamic agent switching:

C#

{
    Id = "triage-agent",
    Name = "triage_agent",
    Description = "Routes messages to the appropriate specialist agent", 
    ChatOptions = new()
    {
        Instructions = "You determine which agent to use based on the user's homework 
question. ALWAYS handoff to another agent."
    } 
});

７ Note
If a Handoff workflow is checkpointed and later rebuilt, reuse the same unique Id (and, if 
set, the same Name) for every participating agent. Stable IDs are especially important when 
agents are scoped or reconstructed for each request because Handoff routing and 
checkpoint compatibility depend on the inner agent identities. For more information, see 
Rehydrating from Checkpoints.
Configure Handoff Rules

// 3) Build handoff workflow with routing rules
var workflow = AgentWorkflowBuilder.CreateHandoffBuilderWith(triageAgent)
    .WithHandoffs(triageAgent, [mathTutor, historyTutor]) // Triage can route to 
either specialist
    .WithHandoffs([mathTutor, historyTutor], triageAgent) // Both specialists can 
return to triage
    .Build();
Run Interactive Handoff Workflow

// 4) Process multi-turn conversations 
List<ChatMessage> messages = new();
while (true)
{
    Console.Write("Q: ");


plaintext

    string userInput = Console.ReadLine()!; 
    messages.Add(new(ChatRole.User, userInput));
    // Execute workflow and process events 
    await using StreamingRun run = await 
InProcessExecution.RunStreamingAsync(workflow, messages);
    await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
    string? lastExecutorId = null;
    List<ChatMessage> newMessages = new();
    await foreach (WorkflowEvent evt in run.WatchStreamAsync()) 
    {
        if (evt is AgentResponseUpdateEvent e) 
        {
            if (e.ExecutorId != lastExecutorId)
            {
                lastExecutorId = e.ExecutorId;
                Console.WriteLine();
                Console.WriteLine(e.ExecutorId);
            }
            Console.Write(e.Update.Text);
        }
        else if (evt is WorkflowOutputEvent outputEvt) 
        {
            newMessages = outputEvt.As<List<ChatMessage>>()!; 
            break;
        }
    }
    // Add new messages to conversation history 
    messages.AddRange(newMessages.Skip(messages.Count));
}
Sample Interaction

Q: What is the derivative of x^2?
triage_agent: This is a math question. I'll hand this off to the math tutor. 
math_tutor: The derivative of x^2 is 2x. Using the power rule, we bring down the 
exponent (2) and multiply it by the coefficient (1), then reduce the exponent by 1: 
d/dx(x^2) = 2x^(2-1) = 2x.
Q: Tell me about World War 2
triage_agent: This is a history question. I'll hand this off to the history tutor. 
history_tutor: World War 2 was a global conflict from 1939 to 1945. It began when 
Germany invaded Poland and involved most of the world's nations. Key events included 
the Holocaust, Pearl Harbor attack, D-Day invasion, and ended with atomic bombs on 
Japan.
Q: Can you help me with calculus integration?
triage_agent: This is another math question. I'll route this to the math tutor.


By default, handoff orchestration is interactive: when an agent responds without handing off, the 
workflow returns control to you for the next user input. Enable autonomous mode to let an 
agent keep working without waiting for user input. When an agent does not hand off, the 
workflow feeds it a continuation prompt and invokes it again, until the agent hands off, a 
termination condition is met, or the per-agent turn limit is reached.
Enable it by calling WithAutonomousMode() on the handoff builder:

C#

By default, each agent runs up to 50 autonomous turns, and each continuation uses the prompt 
"User did not respond. Continue assisting autonomously.". Override the turn limit and prompt
as needed:

C#

Pass a list of agents to the agents parameter to enable autonomous mode for only a subset of 
participants. Agents not in the list always return control after a single response:

C#

math_tutor: I'd be happy to help with calculus integration! Integration is the reverse 
of differentiation. The basic power rule for integration is: ∫x^n dx = x^(n+1)/(n+1) + 
C, where C is the constant of integration.
Autonomous Mode

var workflow = AgentWorkflowBuilder.CreateHandoffBuilderWith(triageAgent)
    .WithHandoffs(triageAgent, [mathTutor, historyTutor]) 
    .WithHandoffs([mathTutor, historyTutor], triageAgent) 
    .WithAutonomousMode()
    .Build();

var workflow = AgentWorkflowBuilder.CreateHandoffBuilderWith(triageAgent)
    .WithHandoffs(triageAgent, [mathTutor, historyTutor]) 
    .WithAutonomousMode(turnLimit: 10, continuationPrompt: "Continue assisting the 
user.") 
    .Build();

var workflow = AgentWorkflowBuilder.CreateHandoffBuilderWith(triageAgent)
    .WithHandoffs(triageAgent, [mathTutor, historyTutor])
    .WithAutonomousMode(agents: [triageAgent]) // Only triageAgent runs autonomously 
    .Build();


Combine autonomous mode with a termination condition to stop the loop when the 
conversation reaches a certain state:

C#

Agents in a handoff workflow can use tools that require human approval before they run; useful 
for sensitive operations such as processing refunds, making purchases, or executing irreversible 
actions. Wrap the sensitive function with ApprovalRequiredAIFunction. When the agent tries to 
call it, the workflow pauses and emits a RequestInfoEvent containing a
ToolApprovalRequestContent.

C#

Two things can pause a handoff workflow: an agent finishing its turn and waiting for the next user 
message, and an approval-required tool call. Handle both in the same event loop; respond to a
RequestInfoEvent approval with SendResponseAsync, and supply the next user message when the 
workflow returns control:

C#

var workflow = AgentWorkflowBuilder.CreateHandoffBuilderWith(triageAgent)
    .WithHandoffs(triageAgent, [mathTutor, historyTutor]) 
    .WithAutonomousMode(turnLimit: 10) 
    .WithTerminationCondition(conversation => conversation.Any(m => 
m.Text?.Contains("RESOLVED") == true))
    .Build();
Advanced: Tool Approval in Handoff Workflows

Define Agents with Approval-Required Tools

ChatClientAgent triageAgent = new(client,
    "You are frontline support. Route the customer to the right specialist.",
    "triage_agent",
    "Routes customers to specialists");
ChatClientAgent refundAgent = new(client,
    "You process refund requests.",
    "refund_agent",
    "Handles refund requests",
    [new ApprovalRequiredAIFunction(AIFunctionFactory.Create(ProcessRefund))]);
Handle User Input and Tool Approval Requests


var workflow = AgentWorkflowBuilder.CreateHandoffBuilderWith(triageAgent)
    .WithHandoffs(triageAgent, [refundAgent]) 
    .WithHandoffs([refundAgent], triageAgent) 
    .Build();
List<ChatMessage> messages = [];
while (true)
{
    Console.Write("You: ");
    string userInput = Console.ReadLine()!;
    if (userInput.Equals("exit", StringComparison.OrdinalIgnoreCase)) 
    {
        break;
    }
    messages.Add(new(ChatRole.User, userInput));
    await using StreamingRun run = await 
InProcessExecution.RunStreamingAsync(workflow, messages);
    await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
    List<ChatMessage> newMessages = [];
    await foreach (WorkflowEvent evt in run.WatchStreamAsync()) 
    {
        // An approval-required tool call pauses the workflow and emits a 
RequestInfoEvent.
        if (evt is RequestInfoEvent requestEvt &&
            requestEvt.Request.TryGetDataAs(out ToolApprovalRequestContent? approval))
        {
            var toolCall = (FunctionCallContent)approval.ToolCall; 
            Console.Write($"Approve {toolCall.Name}? (y/n): ");
            bool approved = (Console.ReadLine() ?? "n").Trim().Equals("y", 
StringComparison.OrdinalIgnoreCase);
            await 
run.SendResponseAsync(requestEvt.Request.CreateResponse(approval.CreateResponse(approv 
ed)));
        }
        else if (evt is AgentResponseUpdateEvent update) 
        {
            Console.Write(update.Update.Text);
        }
        else if (evt is WorkflowOutputEvent outputEvt) 
        {
            newMessages = outputEvt.As<List<ChatMessage>>()!; 
            break;
        }
    }
    // Control returns here after the agent responds without handing off. Merge the 
new
    // messages into the conversation and loop to collect the next user input.


Agents in Agent Framework relies on agent sessions (AgentSession) to manage context. In a 
Handoff orchestration, agents do not share the same session instance, participants are 
responsible for ensuring context consistency. To achieve this, participants are designed to 
broadcast their responses or user inputs received to all others in the workflow whenever they 
generate a response, making sure all participants have the latest context for their next turn.

    messages.AddRange(newMessages.Skip(messages.Count));
}

７ Note
Tool approval works with CreateHandoffBuilderWith() out of the box; no extra builder 
configuration is needed. When an agent calls a tool wrapped with
ApprovalRequiredAIFunction, the workflow automatically pauses and emits a 
RequestInfoEvent. The same RequestInfoEvent handling pattern is used across
orchestrations; see the GroupChatToolApproval sample for a complete runnable project.
Context Synchronization

７ Note


After broadcasting the response, the participant then checks whether it needs to handoff the 
conversation to another agent. If so, it sends a request to the selected agent to take over the 
conversation. Otherwise, it requests user input or continues autonomously based on the
workflow configuration.

Dynamic Routing: Agents can decide which agent should handle the next interaction based 
on context
AgentWorkflowBuilder.CreateHandoffBuilderWith(): Defines the initial agent that starts the 
workflow
WithHandoff() and WithHandoffs(): Configures handoff rules between specific agents 
Context Preservation: Full conversation history is maintained across all handoffs
Multi-turn Support: Supports ongoing conversations with seamless agent switching 
Specialized Expertise: Each agent focuses on their domain while collaborating through 
handoffs
WithAutonomousMode(): Lets agents continue without waiting for user input, up to a per-
agent turn limit or until a termination condition is met
Tool Approval (HITL): Wrap sensitive tools with ApprovalRequiredAIFunction; the workflow 
pauses and emits a RequestInfoEvent with ToolApprovalRequestContent, which you answer 
via SendResponseAsync

Unlike standard workflows where agents are wrapped in a general-purpose Agent Executor, 
handoff orchestration uses a specialized HandoffAgentExecutor. This executor extends the base 
agent executor with handoff-specific capabilities:

Tool related contents, including handoff tool calls, are not broadcasted to other agents. Only 
user and agent messages are synchronized across all participants.

 Tip
Agents do not share the same session instance because different agent types may have 
different implementations of the AgentSession abstraction. Sharing the same session 
instance could lead to inconsistencies in how each agent processes and maintains context.

Key Concepts

The Handoff Agent Executor


Handoff tool injection — automatically registers handoff tools on each agent based on the 
configured handoff rules, so the agent can invoke a tool to transfer control.
Handoff function detection — inspects the agent's response for handoff tool calls and 
routes control to the target agent.
Tool call filtering — filters out handoff-related function calls and tool results from the 
conversation history before forwarding to the next agent, preventing internal workflow 
mechanics from confusing the model.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/15/2026

Next steps
Group Chat Orchestration


Microsoft Agent Framework Workflows 
Orchestrations - Group Chat
Group chat orchestration models a collaborative conversation among multiple agents, 
coordinated by an orchestrator that determines speaker selection and conversation flow. This 
pattern is ideal for scenarios requiring iterative refinement, collaborative problem-solving, or 
multi-perspective analysis.
Internally, the group chat orchestration assembles agents in a star topology, with an orchestrator 
in the middle. The orchestrator can implement various strategies for selecting which agent speaks 
next, such as round-robin, prompt-based selection, or custom logic based on conversation 
context, making it a flexible and powerful pattern for multi-agent collaboration.

Group chat orchestration has distinct characteristics compared to other multi-agent patterns:
Centralized Coordination: Unlike handoff patterns where agents directly transfer control, 
group chat uses an orchestrator to coordinate who speaks next
Iterative Refinement: Agents can review and build upon each other's responses in multiple 
rounds

Differences Between Group Chat and Other Patterns


Flexible Speaker Selection: The orchestrator can use various strategies (round-robin, 
prompt-based, custom logic) to select speakers
Shared Context: All agents see the full conversation history, enabling collaborative 
refinement

How to create specialized agents for group collaboration
How to configure speaker selection strategies
How to build workflows with iterative agent refinement
How to customize conversation flow with custom orchestrators

C#

What You'll Learn

Set Up the Azure OpenAI Client

using System;
using System.Collections.Generic; 
using System.Threading.Tasks;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI.Workflows; 
using Microsoft.Extensions.AI;
using Microsoft.Agents.AI;
// Set up the Azure OpenAI client
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ??
    throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini"; 
var client = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Define Your Agents


Create specialized agents for different roles in the group conversation:

C#

Build the group chat workflow using AgentWorkflowBuilder:

C#

Execute the workflow and observe the iterative conversation:

C#

// Create a copywriter agent 
ChatClientAgent writer = new(client,
    "You are a creative copywriter. Generate catchy slogans and marketing copy. Be 
concise and impactful.",
    "CopyWriter",
    "A creative copywriter agent");
// Create a reviewer agent 
ChatClientAgent reviewer = new(client,
    "You are a marketing reviewer. Evaluate slogans for clarity, impact, and brand 
alignment. " +
    "Provide constructive feedback or approval.", 
    "Reviewer",
    "A marketing review agent");
Configure Group Chat with Round-Robin Orchestrator

// Build group chat with round-robin speaker selection
// The manager factory receives the list of agents and returns a configured manager 
var workflow = AgentWorkflowBuilder
    .CreateGroupChatBuilderWith(agents =>
        new RoundRobinGroupChatManager(agents)
        {
            MaximumIterationCount = 5  // Maximum number of turns 
        })
    .AddParticipants(writer, reviewer) 
    .Build();
Run the Group Chat Workflow

// Start the group chat
var messages = new List<ChatMessage> {
    new(ChatRole.User, "Create a slogan for an eco-friendly electric vehicle.")
};
await using StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, 


plaintext

messages);
await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
await foreach (WorkflowEvent evt in run.WatchStreamAsync().ConfigureAwait(false))
{
    if (evt is AgentResponseUpdateEvent update) 
    {
        // Process streaming agent responses
        AgentResponse response = update.AsResponse(); 
        foreach (ChatMessage message in response.Messages) 
        {
            Console.WriteLine($"[{update.ExecutorId}]: {message.Text}"); 
        }
    }
    else if (evt is WorkflowOutputEvent output) 
    {
        // Workflow completed
        var conversationHistory = output.As<List<ChatMessage>>(); 
        Console.WriteLine("\n=== Final Conversation ==="); 
        foreach (var message in conversationHistory)
        {
            Console.WriteLine($"{message.AuthorName}: {message.Text}"); 
        }
        break;
    }
}
Sample Interaction

[CopyWriter]: "Green Dreams, Zero Emissions" - Drive the future with style and 
sustainability.
[Reviewer]: The slogan is good, but "Green Dreams" might be a bit abstract. Consider 
something
more direct like "Pure Power, Zero Impact" to emphasize both performance and 
environmental benefit.
[CopyWriter]: "Pure Power, Zero Impact" - Experience electric excellence without 
compromise.
[Reviewer]: Excellent! This slogan is clear, impactful, and directly communicates the 
key benefits.
The tagline reinforces the message perfectly. Approved for use.
[CopyWriter]: Thank you! The final slogan is: "Pure Power, Zero Impact" - Experience 
electric
excellence without compromise.
Key Concepts


Centralized Manager: Group chat uses a manager to coordinate speaker selection and flow 
AgentWorkflowBuilder.CreateGroupChatBuilderWith(): Creates workflows with a manager 
factory function
RoundRobinGroupChatManager: Built-in manager that alternates speakers in round-robin 
fashion
MaximumIterationCount: Controls the maximum number of agent turns before termination 
Custom Managers: Extend RoundRobinGroupChatManager or implement custom logic
Iterative Refinement: Agents review and improve each other's contributions
Shared Context: All participants see the full conversation history

You can implement custom manager logic by creating a custom group chat manager:

C#

Advanced: Custom Speaker Selection

public class ApprovalBasedManager : RoundRobinGroupChatManager
{
    private readonly string _approverName;
    public ApprovalBasedManager(IReadOnlyList<AIAgent> agents, string approverName)
        : base(agents)
    {
        _approverName = approverName;
    }
    // Override to add custom termination logic
    protected override ValueTask<bool> ShouldTerminateAsync(
        IReadOnlyList<ChatMessage> history, 
        CancellationToken cancellationToken = default)
    {
        var last = history.LastOrDefault();
        bool shouldTerminate = last?.AuthorName == _approverName && 
            last.Text?.Contains("approve", StringComparison.OrdinalIgnoreCase) == 
true;
        return ValueTask.FromResult(shouldTerminate); 
    }
}
// Use custom manager in workflow 
var workflow = AgentWorkflowBuilder
    .CreateGroupChatBuilderWith(agents =>
        new ApprovalBasedManager(agents, "Reviewer")
        {
            MaximumIterationCount = 10
        })


As mentioned at the beginning of this guide, all agents in a group chat see the synchronized 
conversation history.
Agents in Agent Framework rely on agent sessions (AgentSession) to manage context. In a group 
chat orchestration, agents don't share the same session instance, but the orchestrator 
synchronizes each agent's session with the conversation history before each turn. The 
orchestrator broadcasts the response to all other agents after each agent's turn, ensuring all 
participants have the latest context for their next turn.

After broadcasting the response, the orchestrator decides the next speaker and sends a request 
to the selected agent, which now has the updated conversation history to generate its response.

    .AddParticipants(writer, reviewer) 
    .Build();
Context Synchronization

 Tip
Agents do not share the same session instance because different agent types may have 
different implementations of the AgentSession abstraction. Sharing the same session 
instance could lead to inconsistencies in how each agent processes and maintains context.

When to Use Group Chat


Group chat orchestration is ideal for:
Iterative Refinement: Multiple rounds of review and improvement
Collaborative Problem-Solving: Agents with complementary expertise working together 
Content Creation: Writer-reviewer workflows for document creation
Multi-Perspective Analysis: Getting diverse viewpoints on the same input
Quality Assurance: Automated review and approval processes
Consider alternatives when:
You need strict sequential processing (use Sequential orchestration)
Agents should work completely independently (use Concurrent orchestration) 
Direct agent-to-agent handoffs are needed (use Handoff orchestration) 
Complex dynamic planning is required (use Magentic orchestration)

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

Next steps
Magentic Orchestration


Microsoft Agent Framework Workflows 
Orchestrations - Magentic
Magentic orchestration is designed based on the Magentic-One system invented by AutoGen. 
It is a flexible, general-purpose multi-agent pattern designed for complex, open-ended tasks that 
require dynamic collaboration. In this pattern, a dedicated Magentic manager coordinates a team 
of specialized agents, selecting which agent should act next based on the evolving context, task 
progress, and agent capabilities.
The Magentic manager maintains a shared context, tracks progress, and adapts the workflow in 
real time. This enables the system to break down complex problems, delegate subtasks, and 
iteratively refine solutions through agent collaboration. The orchestration is especially well-suited 
for scenarios where the solution path is not known in advance and might require multiple rounds 
of reasoning, research, and computation.

 Tip


How to set up a Magentic manager to coordinate multiple specialized agents 
How to handle streaming events with WorkflowEvent
How to implement human-in-the-loop plan review
How to track agent collaboration and progress through complex tasks

In Magentic orchestration, you define specialized agents that the manager can dynamically select 
based on task requirements:

C#

The Magentic orchestration has the same architecture as the Group Chat orchestration 
pattern, with a very powerful manager that uses planning to coordinate agent collaboration. 
If your scenario requires simpler coordination without complex planning, consider using the 
Group Chat pattern instead.

７ Note
In the Magentic-One paper, 4 highly specialized agents are designed to solve a very 
specific set of tasks. In the Magentic orchestration in Agent Framework, you can define your 
own specialized agents to suit your specific application needs. However, it is untested how 
well the Magentic orchestration will perform outside of the original Magentic-One design.
What You'll Learn

Define Your Specialized Agents

#pragma warning disable MAAIW001  // Magentic types are experimental
#pragma warning disable OPENAI001 // HostedCodeInterpreterTool is experimental
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Workflows;
using Microsoft.Agents.AI.Workflows.Specialized.Magentic; 
using Microsoft.Extensions.AI;
string endpoint = Environment.GetEnvironmentVariable("AZURE_AI_PROJECT_ENDPOINT")
    ?? throw new InvalidOperationException("AZURE_AI_PROJECT_ENDPOINT is not set.");
string deploymentName = 
Environment.GetEnvironmentVariable("AZURE_AI_MODEL_DEPLOYMENT_NAME") ?? "gpt-5.4-
mini";
AIProjectClient projectClient = new(new Uri(endpoint), new DefaultAzureCredential());


Use the Magentic workflow builder to configure the workflow with a manager and a set of 
participants. The builder also exposes the inner-loop limits (max coordination rounds, max 
consecutive stalls before replanning, max plan resets) and a flag for human-in-the-loop plan
review.

C#

AIAgent researcherAgent = projectClient.AsAIAgent(
    deploymentName,
    name: "ResearcherAgent",
    description: "Specialist in research and information gathering.", 
    instructions: "You are a researcher. Find relevant information without doing 
additional computation or quantitative analysis.");
AIAgent coderAgent = projectClient.AsAIAgent(
    deploymentName,
    name: "CoderAgent",
    description: "A helpful assistant that writes and executes code to analyze data.", 
    instructions: "You solve quantitative questions by writing and running code. Show 
the analysis and the computation process clearly.",
    tools: [new HostedCodeInterpreterTool()]);
AIAgent managerAgent = projectClient.AsAIAgent(
    deploymentName,
    name: "MagenticManager",
    description: "Orchestrator that coordinates the research and coding workflow.", 
    instructions: "You coordinate the team to complete complex tasks efficiently.");
Build the Magentic Workflow

Workflow workflow = new MagenticWorkflowBuilder(managerAgent)
    .AddParticipants([researcherAgent, coderAgent])
    .WithName("Magentic Orchestration Workflow")
    .WithDescription("Coordinates a researcher and coder to solve a complex analytical 
task.") 
    .RequirePlanSignoff(false)
    .WithMaxRounds(10) 
    .WithMaxStalls(3) 
    .WithMaxResets(2) 
    .Build();
Intermediate Outputs
７ Note


Execute a complex task and handle events for streaming output and orchestration updates. The 
terminal workflow output contains the manager's synthesized final answer.

C#

This section currently applies to the Python pivot only.
Run the Workflow with Event Streaming

const string TaskPrompt =
    "I am preparing a report on the energy efficiency of different machine learning 
model architectures. " +
    "Compare the estimated training and inference energy consumption of ResNet-50, 
BERT-base, and GPT-2 " +
    "on standard datasets (for example, ImageNet for ResNet, GLUE for BERT, WebText 
for GPT-2). " +
    "Then, estimate the CO2 emissions associated with each, assuming training on an 
Azure Standard_NC6s_v3 " +
    "VM for 24 hours. Provide tables for clarity, and recommend the most energy-
efficient model " +
    "per task type (image classification, text classification, and text generation).";
await using StreamingRun run = await InProcessExecution.RunStreamingAsync(
    workflow,
    new List<ChatMessage> { new(ChatRole.User, TaskPrompt) });
await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
string? lastResponseId = null; 
WorkflowOutputEvent? finalOutput = null;
await foreach (WorkflowEvent workflowEvent in run.WatchStreamAsync())
{
    switch (workflowEvent) 
    {
        case AgentResponseUpdateEvent updateEvent:
            // Stream per-participant deltas. Group by ResponseId / MessageId / 
ExecutorId so
            // each new contiguous response prints its executor header once.
            string responseId = updateEvent.Update.ResponseId
                ?? updateEvent.Update.MessageId
                ?? updateEvent.ExecutorId;
            if (!string.Equals(responseId, lastResponseId, StringComparison.Ordinal)) 
            {
                if (lastResponseId is not null)
                {
                    Console.WriteLine();
                }
                Console.Write($"- {updateEvent.ExecutorId}: ");
                lastResponseId = responseId;
            }


Magentic surfaces three orchestrator events that mark planning and progress milestones:

            Console.Write(updateEvent.Update.Text); 
            break;
        case MagenticPlanCreatedEvent planCreated: 
            Console.WriteLine($"\n[Magentic Initial 
Plan]\n{planCreated.FullTaskLedger.Text}");
            break;
        case MagenticReplannedEvent replanned:
            Console.WriteLine($"\n[Magentic 
Replanned]\n{replanned.FullTaskLedger.Text}");
            break;
        case MagenticProgressLedgerUpdatedEvent progressUpdated: 
            MagenticProgressLedger ledger = progressUpdated.ProgressLedger;
            Console.WriteLine(
                $"\n[Magentic Progress Ledger] satisfied={ledger.IsRequestSatisfied}, 
" +
                $"inLoop={ledger.IsInLoop}, progressing={ledger.IsProgressBeingMade}, 
" +
                $"nextSpeaker={ledger.NextSpeaker}, instruction= 
{ledger.InstructionOrQuestion}");
            break;
        case WorkflowOutputEvent outputEvent when outputEvent.Is<List<ChatMessage>>():
            finalOutput = outputEvent;
            break;
        case WorkflowErrorEvent workflowError: 
            Console.Error.WriteLine(workflowError.Exception?.ToString() ?? "Unknown 
workflow error."); 
            break;
        case ExecutorFailedEvent executorFailed:
            Console.Error.WriteLine(
                $"Executor '{executorFailed.ExecutorId}' failed: " + 
                (executorFailed.Data?.ToString() ?? "unknown error"));
            break;
    }
}
if (finalOutput?.As<List<ChatMessage>>() is { } transcript)
{
    Console.WriteLine("\n\n=== Final Conversation Transcript ===\n"); 
    foreach (ChatMessage message in transcript)
    {
        Console.WriteLine($"{message.AuthorName ?? message.Role.ToString()}: 
{message.Text}");
    }
}


Initial plan created — the manager has produced the initial task plan.
Replanned — a new plan was produced, either because of stall detection or because a 
human revised the plan via plan review.
Progress ledger updated — emitted once per coordination round; carries the current 
progress ledger (whether the request is satisfied, whether the team is in a loop, whether 
progress is being made, the next speaker, and the instruction to send to them).
In Python these are carried inside a single MagenticOrchestratorEvent whose event_type enum 
distinguishes PLAN_CREATED, REPLANNED, and PROGRESS_LEDGER_UPDATED. In .NET they are emitted as 
three distinct types — MagenticPlanCreatedEvent, MagenticReplannedEvent, and
MagenticProgressLedgerUpdatedEvent — all of which derive from MagenticOrchestratorEvent.

Enable human-in-the-loop (HITL) to allow users to review and approve the manager's proposed 
plan before execution. This is useful for ensuring that the plan aligns with user expectations and 
requirements.
There are two options for plan review:
1. Revise: The user provides feedback to revise the plan, which triggers the manager to replan
based on the feedback.
2. Approve: The user approves the plan as-is, allowing the workflow to proceed.
Enable plan review when building the Magentic workflow. The defaults differ between languages: 
in Python, plan review is off by default ( enable_plan_review=False) and you opt in explicitly; in 
.NET, plan review is on by default ( RequirePlanSignoff defaults to true), and the basic example 
earlier in this page opted out so it could run end-to-end without interaction. The code below 
shows how to opt in and handle the resulting review requests.
Plan review pauses are surfaced through the workflow's request/response mechanism with 
MagenticPlanReviewRequest data. You handle these in the event stream and resume the workflow
with a MagenticPlanReviewResponse once the human has approved or revised the plan.

C#

Advanced: Human-in-the-Loop Plan Review

 Tip
Learn more about requests and responses in the Requests and Responses guide.


Workflow workflow = new MagenticWorkflowBuilder(managerAgent)
    .AddParticipants([researcherAgent, coderAgent]) 
    .RequirePlanSignoff(true)
    .WithMaxRounds(10)
    .WithMaxStalls(1)
    .WithMaxResets(2)
    .Build();
CheckpointManager checkpointManager = CheckpointManager.CreateInMemory(); 
InProcessExecutionEnvironment environment = ExecutionEnvironment.InProcess_Lockstep
    .ToWorkflowExecutionEnvironment() 
    .WithCheckpointing(checkpointManager);
await using StreamingRun run = await environment.OpenStreamingAsync(workflow);
await run.TrySendMessageAsync(new List<ChatMessage> { new(ChatRole.User, TaskPrompt) 
});
await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
ExternalRequest? pendingRequest = null; 
CheckpointInfo? lastCheckpoint = null; 
WorkflowOutputEvent? finalOutput = null;
async Task<WorkflowOutputEvent?> DrainAsync(StreamingRun activeRun)
{
    WorkflowOutputEvent? output = null; 
    await foreach (WorkflowEvent evt in 
activeRun.WatchStreamAsync(blockOnPendingRequest: false))
    {
        switch (evt)
        {
            case AgentResponseUpdateEvent updateEvent: 
                Console.Write(updateEvent.Update.Text);
                break;
            case RequestInfoEvent requestInfo
                when requestInfo.Request.Data.As<MagenticPlanReviewRequest>() is not 
null:
                pendingRequest = requestInfo.Request;
                break;
            case SuperStepCompletedEvent stepCompleted:
                lastCheckpoint = stepCompleted.CompletionInfo?.Checkpoint ?? 
lastCheckpoint;
                break;
            case WorkflowOutputEvent outputEvent when 
outputEvent.Is<List<ChatMessage>>():
                output = outputEvent;
                break;
        }
    }
    return output;
}
finalOutput = await DrainAsync(run);
// Loop until the workflow finishes or the user accepts a plan that runs to 


A MagenticPlanReviewRequest carries the proposed plan, the current progress ledger ( null / None 
on the initial review and populated on stall-triggered replans), and a flag indicating whether the 
replan was triggered by stall detection. Build the response by calling either approve() to accept 
the plan as-is, or revise(...) with feedback to ask the manager to replan.

completion.
while (finalOutput is null && pendingRequest is not null)
{
    MagenticPlanReviewRequest reviewRequest = 
pendingRequest.Data.As<MagenticPlanReviewRequest>()!;
    Console.WriteLine("\n\n[Magentic Plan Review Request]"); 
    if (reviewRequest.CurrentProgress is { } progress)
    {
        Console.WriteLine(
            $"Current progress: satisfied={progress.IsRequestSatisfied}, " + 
            $"inLoop={progress.IsInLoop}, progressing=
{progress.IsProgressBeingMade}");
    }
    if (reviewRequest.IsStalled) 
    {
        Console.WriteLine("(Replan triggered by stall detection.)");
    }
    Console.WriteLine($"Proposed plan:\n{reviewRequest.Plan.Text}\n"); 
    Console.Write("Press Enter to approve, or type feedback to request a revision: ");
    string reply = Console.ReadLine() ?? string.Empty; 
    MagenticPlanReviewResponse reviewResponse = string.IsNullOrWhiteSpace(reply)
        ? reviewRequest.Approve()
        : reviewRequest.Revise(reply);
    ExternalResponse response = pendingRequest.CreateResponse(reviewResponse); 
    pendingRequest = null;
    await using StreamingRun resumed = await 
environment.ResumeStreamingAsync(workflow, lastCheckpoint!);
    await resumed.SendResponseAsync(response); 
    finalOutput = await DrainAsync(resumed);
}
if (finalOutput?.As<List<ChatMessage>>() is { } transcript)
{
    Console.WriteLine("\n\n=== Final Conversation Transcript ===\n"); 
    foreach (ChatMessage message in transcript)
    {
        Console.WriteLine($"{message.AuthorName ?? message.Role.ToString()}: 
{message.Text}");
    }
}

Key Concepts


Dynamic Coordination: The Magentic manager dynamically selects which agent should act 
next based on the evolving context.
Terminal Output: The terminal workflow output carries the manager's synthesized final 
answer (an AgentResponse in Python; a WorkflowOutputEvent with a List<ChatMessage> 
payload in .NET).
Orchestrator Events: Plan-created, replanned, and progress-ledger-updated milestones are 
surfaced through MagenticOrchestratorEvent (one event with an event_type enum in 
Python; three derived types in .NET). Per-participant streaming deltas are delivered through 
the framework's standard agent-response update events.
Iterative Refinement: The system can break down complex problems and iteratively refine 
solutions through multiple rounds.
Progress Tracking & Stall Detection: The progress ledger tracks whether the request is 
satisfied, whether the team is in a loop, and whether progress is being made. Consecutive 
non-progressing rounds increment a stall counter, and exceeding the configured maximum 
triggers an automatic reset and replan.
Flexible Collaboration: Agents can be called multiple times in any order as determined by 
the manager.
Human Oversight: Optional human-in-the-loop plan review via MagenticPlanReviewRequest 
/ MagenticPlanReviewResponse.
Intermediate Outputs (Python only, for now): Designate participants whose yield_output 
calls should surface as "intermediate" events alongside the manager's terminal output.

The Magentic orchestration follows this execution pattern:
1. Planning Phase: The manager analyzes the task and creates an initial plan
2. Optional Plan Review: If enabled, humans can review and approve/modify the plan
3. Agent Selection: The manager selects the most appropriate agent for each subtask
4. Execution: The selected agent executes their portion of the task
5. Progress Assessment: The manager evaluates progress and updates the plan
6. Stall Detection: If progress stalls, auto-replan with an optional human review process 
7. Iteration: Steps 3-6 repeat until the task is complete or limits are reached
8. Final Synthesis: The manager synthesizes all agent outputs into a final result

See complete samples in the Agent Framework Samples repository .

Workflow Execution Flow

Complete Example


）Note: The author created this article with assistance from AI. Learn more

Last updated on 09/21/2026

Next steps
Handoff Orchestration


Agent Framework Integrations
Microsoft Agent Framework has integrations with many different services, tools and protocols.

Provider Integration areas
Microsoft 
Foundry

Models, managed agents, tools, RAG, memory, evaluation, observability, local models, 
and hosted agents
Microsoft Azure Azure OpenAI, Azure AI Search, Azure Cosmos DB, Azure Content Understanding,
Microsoft Purview, Azure Monitor, and Azure Functions
OpenAI Model inference, hosted tools, ChatKit, and OpenAI-compatible endpoints 
Anthropic Claude models, the Claude Agent SDK, Foundry, Bedrock, and Vertex AI 
Amazon Web
Services

Amazon Bedrock and Anthropic Claude on Bedrock

Google Google Gemini and Anthropic Claude on Vertex AI
Ollama Local model inference through native and OpenAI-compatible clients 
Mistral Mistral chat and text embeddings
TypeSafe AI Typed decisions and constrained tool selection with System One models

See all provider ecosystems.

Model providers 
Agent services

 Tip
A compatible coding agent can use the agent-framework-builder-python skill to select and 
configure Python integrations. The builder skill is developer tooling, not a runtime provider 
or component integration.
Browse by provider
ﾉ Expand table

Browse by component


Tools
Context providers
Vector stores
Middleware
Evaluation
UI: AG-UI, ChatKit, and DevUI 
All component categories 
Context provider concepts

Community-maintained integrations are listed separately from Microsoft-owned guidance. 
Browse community projects for project descriptions, scenarios, repositories, and issue trackers.

UI Framework Release Status
AG-UI Preview
ChatKit Preview
DevUI Preview

Microsoft Purview

Microsoft Foundry

）Note: The author created this article with assistance from AI. Learn more

Community projects

UI Framework integrations

ﾉ Expand table

Middleware integrations

Evaluation integrations

Next steps
Browse integrations by component


Last updated on 10/26/2026


Integrations by provider
Provider pages collect related Agent Framework guidance across model inference, managed 
agents, context providers, UI, evaluation, and hosting. Use them when you already know the 
external ecosystem you want to build with.

Provider Documented integration areas 
Microsoft
Foundry

Models, managed agents, hosted tools, RAG, memory, evaluation, observability, and 
hosting
Microsoft Azure Azure OpenAI, Azure AI Search, Azure Cosmos DB, Azure Content Understanding,
Microsoft Purview, Azure Monitor, and Azure Functions
OpenAI OpenAI model inference, hosted tools, ChatKit, and OpenAI-compatible hosting 
Anthropic Claude model inference, the Claude Agent SDK, and Claude through Foundry, Bedrock,
or Vertex AI
Amazon Web 
Services

Amazon Bedrock inference and Anthropic Claude on Bedrock

Google Google Gemini and Anthropic Claude on Vertex AI
Ollama Local model inference through native and OpenAI-compatible clients 
Mistral Mistral chat and text embeddings
TypeSafe AI Typed decisions and constrained tool selection with System One models

Additional provider pages can be added as integration coverage grows.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 09/29/2026

ﾉ Expand table

Next steps
Browse integrations by component


Microsoft Foundry integrations
Microsoft Foundry supports several Agent Framework scenarios across model inference, 
managed agents, tools, data grounding, memory, evaluation, observability, and hosting. Use this 
page to find the guide for the capability you want. Each linked page remains the source of truth 
for setup, SDK availability, and samples.

Scenario Guide
Use models deployed to a Foundry project while your application owns the 
agent definition and orchestration.

Microsoft Foundry model 
provider

Connect to a Prompt Agent or Hosted Agent managed by Microsoft Foundry 
Agent Service.

Microsoft Foundry Agent 
Service
Use a standalone Azure OpenAI resource for model inference. Azure OpenAI 
Run supported Microsoft Foundry models on your local machine. Foundry Local 
Configure provider-hosted tools and grounding tools. Microsoft Foundry tools
Reuse named, versioned bundles of hosted tool configurations. Microsoft Foundry Toolbox 
Use Anthropic Claude models deployed through a Foundry resource. Anthropic on Foundry 
Ground an agent with Foundry files, vector stores, and file search. Microsoft Foundry context
providers
Store and retrieve service-managed semantic memory. Microsoft Foundry context
providers
Evaluate agents, workflows, traces, and responses with the managed 
evaluation service.

Microsoft Foundry 
evaluation

Export Agent Framework telemetry to Azure Monitor through a Foundry 
project.

Microsoft Foundry 
observability
Deploy an Agent Framework application as a containerized managed agent. Foundry Hosted Agents

Choose a Microsoft Foundry integration

ﾉ Expand table

Related platform


Microsoft Azure integrations

Last updated on 08/25/2026

Next steps
Choose a Microsoft Foundry model provider


Microsoft Azure integrations
Microsoft Azure services extend Agent Framework with model inference, retrieval, memory, 
conversation storage, content processing, observability, and durable hosting. Use this page to 
find the dedicated guide for each Azure service.

Scenario Guide
Use Azure OpenAI models through the Responses or Chat Completions API. Azure OpenAI 
Retrieve grounding data from an Azure AI Search index. Azure AI Search
Add extracted, searchable long-term memory backed by Azure Cosmos DB. Azure Cosmos DB 
Persist complete conversation history in Azure Cosmos DB. Azure Cosmos DB 
Analyze documents, images, audio, and video before sending content to an
agent.

Azure Content 
Understanding
Apply Microsoft Purview policy checks through Agent Framework middleware. Microsoft Purview 
Run durable agents and workflows with the Durable Extension in Azure
Functions or self-hosted environments.

Durable Extension

Export Agent Framework traces, metrics, and logs to Azure Monitor. Agent observability 
Use Microsoft Foundry projects, managed agents, hosted tools, and related
services.

Microsoft Foundry 
integrations

Last updated on 10/16/2026

Choose a Microsoft Azure integration

ﾉ Expand table

Next steps
Use Azure OpenAI


OpenAI integrations
OpenAI integrations cover direct model inference, provider-hosted tools, application UI, and 
OpenAI-compatible hosting surfaces.

Scenario Guide
Build an application-owned agent with OpenAI Responses or Chat 
Completions.

OpenAI model provider

Use code interpreter, file search, web search, image generation, shell, or 
hosted MCP tools.

OpenAI tools

Connect a ChatKit interface to an Agent Framework backend. ChatKit
Expose or consume an OpenAI-compatible endpoint. OpenAI-compatible self-
hosting
Use models deployed in an Azure OpenAI resource. Azure OpenAI

Last updated on 08/25/2026

ﾉ Expand table

Next steps
Use the OpenAI model provider


Anthropic integrations
Anthropic support includes application-owned agents backed by Claude models and the separate 
Claude Agent SDK managed runtime.

Scenario Guide
Use Claude through the Anthropic API with an application-owned Agent 
Framework agent.

Anthropic model provider

Use Claude's coding-agent runtime, sessions, permissions, built-in tools, and 
MCP support.

Anthropic Claude Agent 
SDK
Use Claude models deployed through Microsoft Foundry. Anthropic on Foundry 
Use Claude through Amazon Bedrock. Anthropic on Amazon
Bedrock
Use Claude through Google Vertex AI. Anthropic on Google
Vertex AI

Last updated on 08/25/2026

ﾉ Expand table

Next steps
Choose between Anthropic models and the Claude Agent SDK


Amazon Web Services integrations
Agent Framework integrates with Amazon Web Services through Amazon Bedrock and provider-
specific clients that route supported model families through Bedrock.

Scenario Guide
Use foundation models and embeddings through Amazon Bedrock. Amazon Bedrock model provider 
Use Anthropic Claude through Amazon Bedrock. Anthropic on Amazon Bedrock

Last updated on 08/25/2026

ﾉ Expand table

Next steps
Use Amazon Bedrock


Google integrations
Google integrations cover Gemini through the Gemini Developer API or Vertex AI and Anthropic 
Claude models hosted on Vertex AI.

Scenario Guide
Use Google Gemini models and Google-hosted grounding tools. Google Gemini model provider 
Use Anthropic Claude through Google Vertex AI. Anthropic on Google Vertex AI

Last updated on 08/25/2026

ﾉ Expand table

Next steps
Use Google Gemini


Ollama integrations
Ollama runs open-source models locally and can connect to Agent Framework through the native 
Ollama client or its OpenAI-compatible API.

Scenario Guide
Use the native Ollama client or connect through Ollama's OpenAI-compatible 
endpoint.

Ollama model provider

Connect Agent Framework to a self-hosted OpenAI-compatible server such as 
Ollama.

OpenAI-compatible 
endpoints

Last updated on 08/25/2026

ﾉ Expand table

Next steps
Use Ollama


Mistral integrations
The Agent Framework Mistral integration for Python supports chat agents and text embeddings. 
Chat features include streaming, function tools, structured output, image and PDF inputs, and 
reasoning content on supported models.

Scenario Guide
Create a Mistral chat agent and use supported chat capabilities. Mistral model provider 
Generate embeddings with Mistral AI or a compatible Mistral endpoint. Mistral model provider 
Use embeddings and retrieval in an Agent Framework agent. RAG capabilities

）Note: The author created this article with assistance from AI. Learn more

Last updated on 08/31/2026

ﾉ Expand table

Next steps
Use Mistral models


NVIDIA NIM embeddings
The alpha agent-framework-nvidia package provides text embeddings through NVIDIA NIM. Use 
the hosted endpoint or set a base URL for a self-hosted NIM container.

The agent-framework-nvidia integration documented on this page is available for Python. Use 
another .NET embedding generator for C# applications.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.

Next steps
Vector stores


TypeSafe AI
The alpha TypeSafe AI integration adapts System One models, including Jev, to Agent Framework 
Python. These models evaluate application state against typed questions and return probabilities 
and scores. They don't generate ordinary free-form chat responses.

Bash

Set the API key before creating the client:

Bash

Constructor values take precedence over environment variables. You can also inject a configured 
TypeSafe AsyncTypeSafeClient. Injected clients remain caller-owned; close clients created by
TypeSafeChatClient with close() or an asynchronous context manager.

Pass a TypeSafe Questions mapping through the Agent Framework response_format option:

Python

Install the package

pip install agent-framework-typesafe --pre 
Configuration

TYPESAFE_API_KEY="<api-key>"
# Optional: 
TYPESAFE_DEFAULT_MODEL="jev-latest" 
TYPESAFE_BASE_URL="<api-root>"

Create a typed decision agent

import asyncio
from agent_framework import Agent
from agent_framework_typesafe import TypeSafeChatClient 
from typesafe_sdk import Choice, Noul

async def main() -> None:
    client = TypeSafeChatClient()


For this connector, response_format is a nonempty TypeSafe Questions mapping containing
Noul, Choice, or Score questions. You can access the complete typed SystemOneResponse 
through response.value.
Use default_questions on the client when an integration has one fixed contract. For example, a 
TypeSafe client with default questions can act as the quarantine client for SecureAgentConfig.

TypeSafeChatClient supports the standard Agent Framework function-invocation loop for 
closed-set schemas. Supported argument shapes include:
Fixed constants.
Enums or Python Literal values.
Boolean values.
Arrays of enum or Literal values without additional array constraints. 
Optional versions of those shapes.

    try:
        agent = Agent(
            client=client,
            name="TicketEvaluator",
            instructions="Evaluate the support request.", 
        )
        response = await agent.run(
            "Our checkout has failed for three days and we are losing sales.",
            options={
                "response_format": {
                    "department": Choice(
                        instructions="Which team should handle this request?",
                        criteria={
                            "billing": None,
                            "technical": None,
                            "sales": None,
                        },
                    ),
                    "urgent": Noul(
                        instructions="Does this request need urgent attention?"
                    ),
                },
            },
        )
        print(response.value)
    finally:
        await client.close()

asyncio.run(main())

Function and MCP tools


The client doesn't support required free-form strings or numbers, nested objects, general arrays, 
required nullable arguments, or schema constraints that the connector can't preserve. If you 
specify an unsupported argument, the client excludes the entire tool in automatic mode or 
rejects the tool when you require it.
MCP tools work through Agent, which discovers MCP functions and expands them into function 
tools before TypeSafe routing. Only functions whose schemas fit the supported subset are 
routable. A request supports at most 32 routable tools, 64 properties per tool, 64 enum members 
per argument, and 128 generated internal questions.
The client defaults to one tool call per run. Configure function_invocation_configuration= 
{"max_function_calls": N} to allow sequential tool round trips.

Capability Support
Typed classification, scoring, and routing TypeSafe Questions and SystemOneResponse
Agent Framework middleware and telemetry Supported
Local function tools Supported for the constrained schema subset
MCP functions Supported for the constrained schema subset
Streaming Not supported
Free-form text generation Not supported
Non-text message content Not supported
Generative options such as temperature Rejected

Use TypeSafeChatClient for the standard framework layers. Use RawTypeSafeChatClient only 
when you intentionally want to compose a custom layer stack or opt out of function execution, 
middleware, and telemetry.

）Note: The author created this article with assistance from AI. Learn more

Capabilities and limits

ﾉ Expand table

Next steps
Use structured outputs


Last updated on 09/29/2026


Integrations by component
Component pages group integrations by the Agent Framework surface they extend. Use them 
when you know the capability you need but haven't selected an external provider.

Component Purpose
Model providers Supply model inference and provider-hosted model capabilities.
Agent services Connect to service-managed or protocol-backed remote agent runtimes. 
Tools Add provider-managed or optional execution tools.
Context providers Add storage, memory, RAG, pre-processing, CodeAct, or other invocation
context.
Vector stores Store and search vectorized data through common .NET or Python
abstractions.
Middleware Integrate external middleware and policy services. 
Evaluation Evaluate agents and workflows with an external service. 
UI: AG-UI, ChatKit, and
DevUI

Connect UI protocols and developer interfaces.

Hosting integrations remain under the dedicated Hosting section.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 09/01/2026

ﾉ Expand table

Next steps
Browse integrations by provider


Model providers
Model providers supply the inference client used by an Agent Framework agent. Your application 
owns the agent definition, instructions, tools, middleware, and session policy while the provider 
supplies model inference and provider-hosted capabilities.
For remote or managed runtimes that own an agent definition, permissions, or service-side 
execution, see Agent Services. For custom framework agent implementations, see Custom agents.

Provider Function
Tools

Structured 
Outputs

Code 
Interpreter

File 
Search

MCP Tools Background
Responses

Azure 
OpenAI

✅ ✅ ✅ ✅ ✅ ✅

OpenAI ✅ ✅ ✅ ✅ ✅ ✅ 
Microsoft
Foundry

✅ ✅ ✅ ✅ ✅ ✅

Anthropic ✅ ✅ ✅ ❌ ✅ ❌ 
Ollama ✅ ✅ ❌ ❌ ❌ ❌ 
Foundry
Local

✅ ❌ ❌ ❌ ❌ ❌

Amazon 
Bedrock

✅ Varies ❌ ❌ ❌ ❌

Google 
Gemini

✅ ✅ ✅ ✅ ✅ ❌

ONNX ❌ ❌ ❌ ❌ ❌ ❌ 
Dapr Varies Varies Varies Varies Varies Varies 
Mistral ✅ ✅ ❌ ❌ ❌ ❌ 
TypeSafe AI
(Python)

Constrained TypeSafe 
questions

❌ ❌ Constrained ❌

This table summarizes capabilities across SDK integrations, not identical support in every 
language. For example, the Go Anthropic provider doesn't expose hosted code interpreter or 
hosted MCP tools. Check each provider's language tab and the Go tool support matrix.

Provider comparison

ﾉ Expand table

７ Note


Any inference service that provides a Microsoft.Extensions.AI.IChatClient implementation can 
back a ChatClientAgent.
Azure OpenAI — Azure-hosted OpenAI inference with Azure identity support.
OpenAI — OpenAI Chat Completions and Responses APIs.
Microsoft Foundry — Model inference through a Microsoft Foundry project.
Anthropic — Claude model inference through Anthropic and supported hosted endpoints. 
Ollama — Local open-source model inference.
Amazon Bedrock — AWS-managed foundation model inference.
Google Gemini — Gemini Developer API or Vertex AI inference.
ONNX — Local ONNX Runtime GenAI inference.
Dapr — Inference routed through the Dapr Conversation building block.

TypeSafe AI is an alpha Python integration for typed decisions rather than free-form 
generation. It supports closed-set local and MCP tool schemas, and its structured result is a 
TypeSafe Questions mapping with a SystemOneResponse, not ordinary JSON-schema output.

） Important
If you use Microsoft Agent Framework to build applications that operate with any third-party 
servers, agents, code, or non-Azure Direct models ("Third-Party Systems"), you do so at your 
own risk. Third-Party Systems are Non-Microsoft Products under the Microsoft Product
Terms and are governed by their own third-party license terms. You are responsible for any 
usage and associated costs.
We recommend reviewing all data being shared with and received from Third-Party Systems 
and being cognizant of third-party practices for handling, sharing, retention and location of 
data. It is your responsibility to manage whether your data will flow outside of your 
organization's Azure compliance and geographic boundaries and any related implications, 
and that appropriate permissions, boundaries and approvals are provisioned.
You are responsible for carefully reviewing and testing applications you build using 
Microsoft Agent Framework in the context of your specific use cases, and making all 
appropriate decisions and customizations. This includes implementing your own responsible 
AI mitigations such as metaprompt, content filters, or other safety systems, and ensuring 
your applications meet appropriate quality, reliability, security, and trustworthiness 
standards. See also: Transparency FAQ
Available providers

Conversation history support


The selected API determines whether the remote service can own conversation history and 
whether the agent can instead use an in-memory or custom ChatHistoryProvider.

Agent connection Service-managed history In-memory or custom history
Microsoft Foundry Prompt or Hosted Agent ✅ ❌
Microsoft Foundry Responses ✅ ✅
Azure OpenAI Responses ✅ ✅
Azure OpenAI Chat Completions ❌ ✅
OpenAI Responses ✅ ✅
OpenAI Chat Completions ❌ ✅
Anthropic ❌ ✅
Any other IChatClient Varies Varies

Service-managed history availability can also depend on the selected service options. See the 
provider page for configuration details.

Several .NET SDKs can connect to Microsoft Foundry, Azure OpenAI, OpenAI, or Anthropic. 
Choose the SDK that matches the service endpoint and authentication model.

AI
service

Client 
SDK

NuGet packages Endpoint or identifier

Microsoft 
Foundry 
project

Azure AI 
Projects

Azure.AI.Projects,
Microsoft.Agents.AI.Foundry

https://<resource>.services.ai.azure.com/api/projects/<pro

Microsoft 
Foundry 
Models 
through 
OpenAI
v1

OpenAI OpenAI,
Microsoft.Agents.AI.OpenAI

https://<resource>.services.ai.azure.com/openai/v1/

Azure 
OpenAI

Azure 
OpenAI

Azure.AI.OpenAI,
Microsoft.Agents.AI.OpenAI

https://<resource>.openai.azure.com/

Azure 
OpenAI 
through

OpenAI OpenAI,
Microsoft.Agents.AI.OpenAI

https://<resource>.openai.azure.com/openai/v1/

ﾉ Expand table

SDK and endpoint selection

ﾉ Expand table


AI
service

Client 
SDK

NuGet packages Endpoint or identifier

OpenAI
v1
OpenAI OpenAI OpenAI,
Microsoft.Agents.AI.OpenAI

Default OpenAI endpoint

Anthropic
on
Microsoft 
Foundry

Anthropic 
Foundry

Anthropic.Foundry,
Microsoft.Agents.AI.Anthropic

Foundry resource name

Anthropic Anthropic Anthropic,
Microsoft.Agents.AI.Anthropic

Default Anthropic endpoint

Use the Microsoft Foundry, Azure OpenAI, OpenAI, or Anthropic page for client construction and 
authentication examples.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/01/2026

Next steps
Azure OpenAI


Azure OpenAI
Microsoft Agent Framework supports two Azure OpenAI client types, each targeting a different 
API surface with different tool capabilities. Responses is the recommended primary client: it 
supports the full set of hosted tools. Use Chat Completion when you need broad model 
compatibility or have an existing Chat Completions integration to keep.

Client Type API Best For
Responses 
(recommended)

Responses API Full-featured agents with hosted tools (code interpreter, file
search, web search, hosted MCP)
Chat Completion Chat Completions
API

Simple agents, broad model support

Add the required NuGet packages to your project.

.NET CLI

All Azure OpenAI client types start by creating an AzureOpenAIClient:

ﾉ Expand table

 Tip
For direct OpenAI equivalents ( OpenAIChatClient, OpenAIChatCompletionClient), see the 
OpenAI provider page. The tool support is identical.

７ Note
The Azure OpenAI Assistants API is deprecated. New code should use the Responses client. If 
you are migrating from an existing Assistants-based app, see the Semantic Kernel migration 
guide.
Getting Started

dotnet add package Azure.AI.OpenAI --prerelease
dotnet add package Azure.Identity
dotnet add package Microsoft.Agents.AI.OpenAI --prerelease


C#

The Responses client is the recommended primary client and provides the richest tool support 
including code interpreter, file search, web search, and hosted MCP.

C#

Supported tools: Function tools, tool approval, code interpreter, file search, web search, hosted 
MCP, local MCP tools.

The Chat Completion client provides a straightforward way to create agents using the Chat 
Completions API. Use it when you need broad model compatibility or have an existing Chat 
Completions integration.

using System;
using Azure.AI.OpenAI; 
using Azure.Identity;
using Microsoft.Agents.AI;
AzureOpenAIClient client = new AzureOpenAIClient(
    new Uri("https://<myresource>.openai.azure.com"),
    new DefaultAzureCredential());

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Responses Client

var responsesClient = client.GetResponsesClient();
AIAgent agent = responsesClient.AsAIAgent(
    model: "gpt-4o-mini",
    instructions: "You are a helpful coding assistant.", 
    name: "CodeHelper");
Console.WriteLine(await agent.RunAsync("Write a Python function to sort a list."));

Chat Completion Client


C#

Supported tools: Function tools, web search, local MCP tools.

You can provide custom function tools to any Azure OpenAI agent:

C#

var chatClient = client.GetChatClient("gpt-4o-mini");
AIAgent agent = chatClient.AsAIAgent(
    instructions: "You are good at telling jokes.",
    name: "Joker");
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate."));

Assistants Client
７ Note
The Azure OpenAI Assistants API is deprecated. The Agent Framework no longer documents 
an Assistants client — use the Responses client above for new code. For migrating an 
existing app, see the Semantic Kernel migration guide.
Function Tools

using System.ComponentModel; 
using Microsoft.Extensions.AI;
[Description("Get the weather for a given location.")]
static string GetWeather([Description("The location to get the weather for.")] string 
location)
    => $"The weather in {location} is cloudy with a high of 15°C.";
AIAgent agent = new AzureOpenAIClient(
    new Uri(endpoint),
    new DefaultAzureCredential())
     .GetChatClient(deploymentName)
     .AsAIAgent(instructions: "You are a helpful assistant", tools: 
[AIFunctionFactory.Create(GetWeather)]);
Console.WriteLine(await agent.RunAsync("What is the weather like in Amsterdam?"));
Streaming Responses


C#

Both client types produce a standard AIAgent that supports the same agent operations 
(streaming, threads, middleware).
For more information, see the Get Started tutorials.

The Azure OpenAI .NET clients share their tool surface with the matching OpenAI clients. See the 
OpenAI provider page for the full per-client matrix — the Responses and Chat Completion Azure 
variants mirror their direct-OpenAI equivalents.

Tool Responses Chat Completion
Function Tools ✅ ✅
Tool Approval ✅ ✅
Code Interpreter ✅ ❌
File Search ✅ ❌
Web Search ✅ ✅
Hosted MCP Tools ✅ ❌
Local MCP Tools ✅ ✅

await foreach (var update in agent.RunStreamingAsync("Tell me a joke about a 
pirate."))
{
    Console.Write(update);
}

 Tip
See the .NET samples for complete runnable examples.
Using the Agent

Tools

ﾉ Expand table

７ Note


Last updated on 08/25/2026

Tool Approval is provided by the framework's function-invoking chat client, so it works with 
any function-tool call regardless of the underlying API.
Next steps
OpenAI Provider


OpenAI
Microsoft Agent Framework supports OpenAI agents in C#, Python, and Go. C# and Python 
support two OpenAI client types — Responses and Chat Completion — while Go currently uses 
the Chat Completions provider. Responses is the recommended primary client when available: it 
targets the newer OpenAI Responses API and supports the full set of hosted tools (code 
interpreter, file search, web search, hosted MCP, and image generation). Use Chat Completion 
when you need broad model compatibility, Go support, or have an existing Chat Completions 
integration to keep.

Client Type API Best For
Responses 
(recommended)

Responses API Full-featured agents with hosted tools (code interpreter, file
search, web search, hosted MCP)
Chat Completion Chat Completions
API

Simple agents, broad model support

Add the required NuGet packages to your project.

.NET CLI

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.

ﾉ Expand table

７ Note
The OpenAI Assistants API is deprecated by OpenAI. New code should use the Responses 
client. If you are migrating from an existing Assistants-based app, see the Semantic Kernel 
migration guide.
Getting Started


The Responses client is the recommended primary client and provides the richest tool support 
including code interpreter, file search, web search, and hosted MCP.

C#

Supported tools: Function tools, tool approval, code interpreter, file search, web search, hosted 
MCP, local MCP tools.

The Chat Completion client provides a straightforward way to create agents using the Chat 
Completions API. Use it when you need broad model compatibility or have an existing Chat 
Completions integration.

C#

Supported tools: Function tools, web search, local MCP tools.

dotnet add package Microsoft.Agents.AI.OpenAI --prerelease 
Responses Client

using Microsoft.Agents.AI; 
using OpenAI;
OpenAIClient client = new OpenAIClient("<your_api_key>"); 
var responsesClient = client.GetResponsesClient();
AIAgent agent = responsesClient.AsAIAgent(
    model: "gpt-4o-mini",
    instructions: "You are a helpful coding assistant.", 
    name: "CodeHelper");
Console.WriteLine(await agent.RunAsync("Write a Python function to sort a list."));

Chat Completion Client

using Microsoft.Agents.AI; 
using OpenAI;
OpenAIClient client = new OpenAIClient("<your_api_key>"); 
var chatClient = client.GetChatClient("gpt-4o-mini");
AIAgent agent = chatClient.AsAIAgent(
    instructions: "You are good at telling jokes.",
    name: "Joker");
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate."));


Both client types produce a standard AIAgent that supports the same agent operations 
(streaming, threads, middleware).
For more information, see the Get Started tutorials.

The OpenAI .NET clients expose different tool surfaces depending on which API they target. The 
same matrix applies to the matching Azure OpenAI clients on the Azure OpenAI provider page.

Tool Responses Chat Completion
Function Tools ✅ ✅
Tool Approval ✅ ✅
Code Interpreter ✅ ❌
File Search ✅ ❌
Web Search ✅ ✅
Hosted MCP Tools ✅ ❌
Local MCP Tools ✅ ✅

Assistants Client
７ Note
The OpenAI Assistants API is deprecated by OpenAI . The Agent Framework no longer 
documents an Assistants client — use the Responses client above for new code. For 
migrating an existing app, see the Semantic Kernel migration guide.
Using the Agent

Tools

ﾉ Expand table

７ Note
Tool Approval is provided by the framework's function-invoking chat client, so it works with 
any function-tool call regardless of the underlying API.


）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

Next steps
Microsoft Foundry


Microsoft Foundry model provider
Microsoft Agent Framework supports direct model inference from Microsoft Foundry project 
endpoints while your application owns the agent definition, tools, and orchestration.

For service-managed Prompt and Hosted Agents, see Microsoft Foundry Agent Service.

Add the required NuGet package to your project.

.NET CLI

The Microsoft Foundry integration exposes two distinct usage patterns:

Pattern Produced type Description Use when
Responses 
Agent

ChatClientAgent Your app programmatically provides a model,
instructions, and tools at runtime via 
AIProjectClient.AsAIAgent(...). No server-side
agent resource is created.

You own the agent 
definition and want a 
simple, flexible
setup. This is the 
pattern used in most 
samples.

Foundry 
Agent 
(Prompt or 
Hosted)

FoundryAgent Server-managed — Prompt Agents are named
and versioned definitions; Hosted Agents are 
deployed applications reached through an 
agent-specific endpoint.

Foundry owns the 
agent definition or 
hosted runtime. See

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.

Getting Started

dotnet add package Microsoft.Agents.AI.Foundry --prerelease 
Two integration patterns

ﾉ Expand table


Pattern Produced type Description Use when
Microsoft Foundry 
Agent Service.

Use AsAIAgent on AIProjectClient directly with a model and instructions. This is the 
recommended starting point for most scenarios.

C#

This path is code-first and does not create a server-managed agent resource.

The Responses Agent is a standard AIAgent and supports sessions, tools, middleware, and 
streaming.

C#

Responses Agent (direct inference)

using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            name: "Joker",
            instructions: "You are good at telling jokes.");
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate."));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

Using the agent

AgentSession session = await agent.CreateSessionAsync(); 
Console.WriteLine(await agent.RunAsync("Tell me a joke.", session));


For more information on how to run and interact with agents, see the Agent getting started 
tutorials.

Foundry Responses Agents created from AIProjectClient.AsAIAgent(...) support the standard 
Agent Framework tool surface. See the Tools overview for the complete feature matrix.

Tool Notes
Function Tools Supported.
Tool Approval Supported. Provided by the framework's function-invoking chat client. 
Code Interpreter Supported.
File Search Supported.
Hosted MCP Tools Supported.
Local MCP Tools Supported.
Microsoft Foundry Toolbox Supported.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

Console.WriteLine(await agent.RunAsync("Now make it funnier.", session));

Tools

ﾉ Expand table

Next steps
Foundry Local


Foundry Local
Foundry Local lets you run supported Microsoft Foundry models on your local machine while still 
using the standard Agent Framework Python Agent experience.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.

７ Note
Foundry Local is not currently supported in .NET.
Next steps
Anthropic


Anthropic
The Microsoft Agent Framework supports creating agents that use Anthropic's Claude models .

Anthropic support in Agent Framework has two distinct forms.

Integration Type Agent loop and tools Use when
Direct model 
inference (this 
page)

AnthropicClient and 
provider-hosted variants,
wrapped with
Agent(client=...)

Your application owns the 
Agent Framework loop, 
sessions, middleware, function 
tools, and supported 
Anthropic hosted tools.

You want Claude as the 
model behind a standard 
application-owned
Agent Framework agent.

Anthropic 
Claude Agent 
SDK

ClaudeAgent, constructed 
directly

Claude's coding-agent runtime 
owns sessions, permissions, 
built-in file and shell tools, and 
MCP behavior.

You want Claude's 
managed coding-agent 
runtime and permission 
model.

Add the required NuGet packages to your project.

PowerShell

If you're using Microsoft Foundry, also add:

PowerShell

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.
Direct model inference vs. the Claude Agent SDK

ﾉ Expand table

Getting Started

dotnet add package Microsoft.Agents.AI.Anthropic --prerelease


Set up the required environment variables for Anthropic authentication:

PowerShell

You can get an API key from the Anthropic Console .

PowerShell

PowerShell

dotnet add package Anthropic.Foundry --prerelease 
Configuration
Environment Variables

# Required for Anthropic API access 
$env:ANTHROPIC_API_KEY="your-anthropic-api-key" 
$env:ANTHROPIC_CHAT_MODEL_NAME="claude-haiku-4-5"  # or your preferred model

For Microsoft Foundry with API Key

$env:ANTHROPIC_RESOURCE="your-foundry-resource-name"  # Subdomain before 
.services.ai.azure.com
$env:ANTHROPIC_API_KEY="your-anthropic-api-key" 
$env:ANTHROPIC_CHAT_MODEL_NAME="claude-haiku-4-5"
For Microsoft Foundry with Azure CLI

$env:ANTHROPIC_RESOURCE="your-foundry-resource-name"  # Subdomain before 
.services.ai.azure.com
$env:ANTHROPIC_CHAT_MODEL_NAME="claude-haiku-4-5"

７ Note
When using Microsoft Foundry with Azure CLI, make sure you're logged in with az login 
and have access to the Foundry resource. For more information, see the Azure CLI 
documentation.
Creating an Anthropic Agent


The simplest way to create an Anthropic agent using the public API:

C#

After you've set up Anthropic on Microsoft Foundry, you can use it with API key authentication:

C#

For environments where Azure Credentials are preferred:

Basic Agent Creation (Anthropic Public API)

var apiKey = Environment.GetEnvironmentVariable("ANTHROPIC_API_KEY");
var deploymentName = Environment.GetEnvironmentVariable("ANTHROPIC_CHAT_MODEL_NAME") 
?? "claude-haiku-4-5";
AnthropicClient client = new() { ApiKey = apiKey };
AIAgent agent = client.AsAIAgent(
    model: deploymentName,
    name: "HelpfulAssistant",
    instructions: "You are a helpful assistant.");
// Invoke the agent and output the text result.
Console.WriteLine(await agent.RunAsync("Hello, how can you help me?"));
Using Anthropic on Foundry

API key authentication

var resource = Environment.GetEnvironmentVariable("ANTHROPIC_RESOURCE");
var apiKey = Environment.GetEnvironmentVariable("ANTHROPIC_API_KEY");
var deploymentName = Environment.GetEnvironmentVariable("ANTHROPIC_CHAT_MODEL_NAME") 
?? "claude-haiku-4-5";
AnthropicClient client = new AnthropicFoundryClient(
    new AnthropicFoundryApiKeyCredentials(apiKey, resource));
AIAgent agent = client.AsAIAgent(
    model: deploymentName,
    name: "FoundryAgent",
    instructions: "You are a helpful assistant using Anthropic on Microsoft 
Foundry.");
Console.WriteLine(await agent.RunAsync("How do I use Anthropic on Foundry?"));
Azure credential authentication


C#

Tool Status Notes
Function Tools ✅ Standard AIFunction instances via AIFunctionFactory.Create(...).
Tool Approval ✅ Provided by the function-invoking chat client; works with any function-tool
call.
Code Interpreter ❌ Not supported by the .NET Anthropic client today. 
File Search ❌ Not supported.

var resource = Environment.GetEnvironmentVariable("ANTHROPIC_RESOURCE");
var deploymentName = Environment.GetEnvironmentVariable("ANTHROPIC_CHAT_MODEL_NAME") 
?? "claude-haiku-4-5";
AnthropicClient client = new AnthropicFoundryClient(
    new AnthropicFoundryIdentityTokenCredentials(
        new DefaultAzureCredential(), 
        resource,
        ["https://ai.azure.com/.default"]));
AIAgent agent = client.AsAIAgent(
    model: deploymentName,
    name: "FoundryAgent",
    instructions: "You are a helpful assistant using Anthropic on Microsoft 
Foundry.");
Console.WriteLine(await agent.RunAsync("How do I use Anthropic on Foundry?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

 Tip
See the .NET samples for complete runnable examples.
Tools

ﾉ Expand table


Tool Status Notes
Web Search ❌ Not supported by the .NET Anthropic client today. 
Hosted MCP
Tools

✅ Supported.

Local MCP Tools ✅ Supported.

Configure Anthropic reasoning through the raw message representation and consume
TextReasoningContent from regular or streaming responses.

C#

Extended thinking

var apiKey = Environment.GetEnvironmentVariable("ANTHROPIC_API_KEY") ?? throw new 
InvalidOperationException("ANTHROPIC_API_KEY is not set.");
var model = Environment.GetEnvironmentVariable("ANTHROPIC_CHAT_MODEL_NAME") ?? 
"claude-haiku-4-5";
var maxTokens = 4096;
var thinkingTokens = 2048;
var agent = new AnthropicClient(new ClientOptions { ApiKey = apiKey })
    .AsAIAgent(
        model: model,
        clientFactory: (chatClient) => chatClient
            .AsBuilder()
            .ConfigureOptions(
                options => options.RawRepresentationFactory = (_) => new 
MessageCreateParams()
                {
                    Model = options.ModelId ?? model,
                    MaxTokens = options.MaxOutputTokens ?? maxTokens,
                    Messages = [],
                    Thinking = new ThinkingConfigParam(new 
ThinkingConfigEnabled(budgetTokens: thinkingTokens))
                })
            .Build());
Console.WriteLine("1. Non-streaming:");
var response = await agent.RunAsync("Solve this problem step by step: If a train 
travels 60 miles per hour and needs to cover 180 miles, how long will the journey 
take? Show your reasoning.");
Console.WriteLine("#### Start Thinking ####"); 
Console.WriteLine($"\e[92m{string.Join("\n", response.Messages.SelectMany(m => 
m.Contents.OfType<TextReasoningContent>().Select(c => c.Text)))}\e[0m"); 
Console.WriteLine("#### End Thinking ####");
Console.WriteLine("\n#### Final Answer ####");


Anthropic-managed skills can create files through the hosted code-execution environment. The 
sample lists available skills, configures the PowerPoint skill, and downloads the generated file.

C#

Console.WriteLine(response.Text);
Console.WriteLine("Token usage:");
Console.WriteLine($"Input: {response.Usage?.InputTokenCount}, Output: 
{response.Usage?.OutputTokenCount}, {string.Join(", ", 
response.Usage?.AdditionalCounts ?? [])}");
Console.WriteLine();
Console.WriteLine("2. Streaming");
await foreach (var update in agent.RunStreamingAsync("Explain the theory of 
relativity in simple terms."))
{
    foreach (var item in update.Contents) 
    {
        if (item is TextReasoningContent reasoningContent) 
        {
            Console.WriteLine($"\e[92m{reasoningContent.Text}\e[0m"); 
        }
        else if (item is TextContent textContent) 
        {
            Console.WriteLine(textContent.Text);
        }
    }
}
Anthropic Skills

using Microsoft.Extensions.AI;
string apiKey = Environment.GetEnvironmentVariable("ANTHROPIC_API_KEY") ?? throw new 
InvalidOperationException("ANTHROPIC_API_KEY is not set.");
// Skills require Claude 4.5 models (Sonnet 4.5, Haiku 4.5, or Opus 4.5)
string model = Environment.GetEnvironmentVariable("ANTHROPIC_CHAT_MODEL_NAME") ?? 
"claude-sonnet-4-5-20250929";
// Create the Anthropic client
AnthropicClient anthropicClient = new() { ApiKey = apiKey };
// List available Anthropic-managed skills (optional - API may not be available in all 
regions)
Console.WriteLine("Available Anthropic-managed skills:");
try
{
    SkillListPage skills = await anthropicClient.Beta.Skills.List(
        new SkillListParams { Source = "anthropic", Betas = 
[AnthropicBeta.Skills2025_10_02] });


    foreach (var skill in skills.Items) 
    {
        Console.WriteLine($"  {skill.Source}: {skill.ID} (version: 
{skill.LatestVersionID})");
    }
}
catch (Exception ex)
{
    Console.WriteLine($"  (Skills listing not available: {ex.Message})");
}
Console.WriteLine();
// Define the pptx skill - the SDK handles all beta flags and container configuration 
automatically
// when using AsAITool(), so no manual RawRepresentationFactory configuration is 
needed.
BetaSkillParams pptxSkill = new()
{
    Type = BetaSkillParamsType.Anthropic, 
    SkillID = "pptx",
    Version = "latest"
};
// Create an agent with the pptx skill enabled.
// Skills require extended thinking and higher max tokens for complex file generation. 
// The SDK's AsAITool() handles beta flags and container config automatically. 
ChatClientAgent agent = anthropicClient.Beta.AsAIAgent(
    model: model,
    instructions: "You are a helpful agent for creating PowerPoint presentations.", 
    tools: [pptxSkill.AsAITool()],
    clientFactory: (chatClient) => chatClient
        .AsBuilder()
        .ConfigureOptions(options => 
        {
            options.RawRepresentationFactory = (_) => new MessageCreateParams() 
            {
                Model = model,
                MaxTokens = 20000,
                Messages = [],
                Thinking = new BetaThinkingConfigParam(
                    new BetaThinkingConfigEnabled(budgetTokens: 10000))
            };
        })
        .Build());
Console.WriteLine("Creating a presentation about renewable energy...\n");
}
// Collect generated files from CodeInterpreterToolResultContent outputs 
List<HostedFileContent> hostedFiles = response.Messages
    .SelectMany(m => m.Contents.OfType<CodeInterpreterToolResultContent>()) 
    .Where(c => c.Outputs is not null)
    .SelectMany(c => c.Outputs!.OfType<HostedFileContent>())


The agent is a standard AIAgent and supports all standard agent operations.
See the Agent getting started tutorials for more information on how to run and interact with 
agents.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/01/2026

    .ToList();
if (hostedFiles.Count > 0)
{
    Console.WriteLine("\n#### Generated Files ####"); 
    foreach (HostedFileContent file in hostedFiles)
    {
        Console.WriteLine($"  FileId: {file.FileId}");
        // Download the file using the Anthropic Files API
        using HttpResponse fileResponse = await anthropicClient.Beta.Files.Download(
            file.FileId,
            new FileDownloadParams { Betas = ["files-api-2025-04-14"] });
        // Save the file to disk
        string fileName = $"presentation_{file.FileId.Substring(0, 8)}.pptx"; 
        using FileStream fileStream = File.Create(fileName);
        Stream contentStream = await fileResponse.ReadAsStream();
        await contentStream.CopyToAsync(fileStream);
Using the Agent

Next steps
Ollama


Ollama
Ollama allows you to run open-source models locally and use them with Agent Framework. This 
is ideal for development, testing, and scenarios where you need to keep data on-premises.

Install and start Ollama .
Download a model, such as ollama pull llama3.2.

Bash

Bash

C#

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.
Prerequisites

Installation

dotnet add package OllamaSharp
dotnet add package Microsoft.Agents.AI --prerelease
Configuration

OLLAMA_ENDPOINT="http://localhost:11434" 
OLLAMA_MODEL_NAME="llama3.2"
Create an Ollama agent

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI; 
using OllamaSharp;
var endpoint = Environment.GetEnvironmentVariable("OLLAMA_ENDPOINT") ?? throw new 


）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

InvalidOperationException("OLLAMA_ENDPOINT is not set.");
var modelName = Environment.GetEnvironmentVariable("OLLAMA_MODEL_NAME") ?? throw new 
InvalidOperationException("OLLAMA_MODEL_NAME is not set.");
// Get a chat client for Ollama and use it to construct an AIAgent. 
AIAgent agent = new OllamaApiClient(new Uri(endpoint), modelName)
    .AsAIAgent(instructions: "You are good at telling jokes.", name: "Joker");
// Invoke the agent and output the text result.
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate."));
Next steps
GitHub Copilot


Amazon Bedrock
Amazon Bedrock provides managed inference for foundation models through AWS. Agent 
Framework can wrap a Bedrock IChatClient or use the Python BedrockChatClient while keeping 
the standard agent, session, middleware, and tool APIs.

Bash

Bash

Authentication uses the standard AWS credential chain, including environment variables, shared 
profiles, workload identity, and IAM roles.
Create the AWS Bedrock runtime client, convert it to IChatClient, and then create an Agent 
Framework agent.

C#

） Important
Amazon Bedrock is a third-party system. Review AWS service terms, data handling, regional 
availability, model access, and usage costs before sending application data.
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.
Install the packages

dotnet add package AWSSDK.Extensions.Bedrock.MEAI 
dotnet add package Microsoft.Agents.AI --prerelease
Configuration

AWS_REGION="us-east-1" 
BEDROCK_MODEL_ID="anthropic.claude-3-5-sonnet-20241022-v2:0"

var awsRegion = Environment.GetEnvironmentVariable("AWS_REGION") ?? "us-east-1"; 
var modelId = Environment.GetEnvironmentVariable("BEDROCK_MODEL_ID") ?? 


C#

AWS credentials follow the standard AWS credential chain. Grant only the Bedrock model actions 
the application needs.

Bedrock supports locally invoked Agent Framework tools but doesn't expose provider-hosted 
tool factories.

Tool C# Python Notes
Function Tools ✅ ✅ Model support varies by the selected Bedrock model.
Tool Approval ✅ ✅ Applied by the Agent Framework function-invocation loop. 
Code Interpreter ❌ ❌ No Bedrock-hosted code interpreter integration.
File Search ❌ ❌ No Bedrock-hosted file-search integration.
Web Search ❌ ❌ No Bedrock-hosted web-search integration.
Hosted MCP Tools ❌ ❌ No Bedrock-hosted MCP integration.
Local MCP Tools ✅ ✅ Runs in the application process.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

"anthropic.claude-3-5-sonnet-20241022-v2:0";
// Create the Bedrock runtime client.
var bedrockRuntime = new 
AmazonBedrockRuntimeClient(RegionEndpoint.GetBySystemName(awsRegion)); 
IChatClient chatClient = bedrockRuntime.AsIChatClient(modelId);

AIAgent agent = chatClient.AsAIAgent( 
    instructions: "You are a helpful assistant.",
    name: "BedrockAgent");

Tools

ﾉ Expand table

Next steps
Google Gemini


Google Gemini
Google Gemini can back an Agent Framework agent through the Gemini Developer API or 
Gemini Enterprise Agent Platform (formerly Vertex AI). The provider-specific client handles 
authentication and Gemini request options while Agent Framework owns the agent definition
and orchestration.

The .NET sample demonstrates the official Google GenAI client and the community
Mscc.GenerativeAI.Microsoft implementation.

Bash

Bash

C#

） Important
Google Gemini and Vertex AI are third-party systems. Review service terms, data handling, 
regional boundaries, model access, and usage costs before sending application data.
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.
Install a Gemini IChatClient

dotnet add package Google.GenAI
dotnet add package Mscc.GenerativeAI.Microsoft 
dotnet add package Microsoft.Agents.AI --prerelease
Configuration

GOOGLE_GENAI_API_KEY="<google-ai-studio-api-key>" 
GOOGLE_GENAI_MODEL="gemini-2.5-flash"

const string JokerInstructions = "You are good at telling jokes."; 
const string JokerName = "JokerAgent";


Choose one IChatClient implementation and configure its Gemini Developer API or Vertex AI 
authentication.

Tool C# Python Go Notes
Function Tools ✅ ✅ ✅ Standard model function calling. 
Tool Approval ✅ ✅ ✅ Applied by the framework tool loop. 
Code Interpreter ❌ ✅ ✅
File Search ❌ ✅ ✅
Web Search ❌ ✅ ✅
Google Maps grounding ❌ ✅ ❌ GeminiChatClient.get_maps_grounding_tool().
Hosted MCP Tools ❌ ✅ ❌ GeminiChatClient.get_mcp_tool().
Local MCP Tools ✅ ✅ ✅ Runs in the application process.

string apiKey = Environment.GetEnvironmentVariable("GOOGLE_GENAI_API_KEY") ?? throw 
new InvalidOperationException("Please set the GOOGLE_GENAI_API_KEY environment 
variable.");
string model = Environment.GetEnvironmentVariable("GOOGLE_GENAI_MODEL") ?? "gemini-
2.5-flash";
// Using a Google GenAI IChatClient implementation
ChatClientAgent agentGenAI = new(
    new Client(vertexAI: false, apiKey: apiKey).AsIChatClient(model),
    name: JokerName,
    instructions: JokerInstructions);
AgentResponse response = await agentGenAI.RunAsync("Tell me a joke about a pirate."); 
Console.WriteLine($"Google GenAI client based agent response:\n{response}");
// Using a community driven Mscc.GenerativeAI.Microsoft package
ChatClientAgent agentCommunity = new(
    new GeminiChatClient(apiKey: apiKey, model: model),
    name: JokerName,
    instructions: JokerInstructions);
response = await agentCommunity.RunAsync("Tell me a joke about a pirate."); 
Console.WriteLine($"Community client based agent response:\n{response}");

Tools

ﾉ Expand table


）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

Next steps
ONNX


ONNX
ONNX Runtime GenAI lets a .NET Agent Framework application run a compatible model locally. 
Use it for offline development, on-device inference, or deployments where model execution must 
stay on the host.

.NET 8 or later.
A model exported for ONNX Runtime GenAI.
Sufficient local memory and a compatible execution provider for the selected model.

Bash

Bash

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.

７ Note
The current ONNX client doesn't support function calling. Function tools passed to the agent 
are ignored.
Prerequisites

Install the packages

dotnet add package Microsoft.ML.OnnxRuntimeGenAI 
dotnet add package Microsoft.Agents.AI --prerelease
Configuration

ONNX_MODEL_PATH="<path-to-onnx-runtime-genai-model-directory>"


Download a model exported for ONNX Runtime GenAI and point ONNX_MODEL_PATH to the model 
directory.

C#

The model files, execution provider, quantization, and available memory determine hardware 
compatibility and performance. Review the model license before redistributing it.

The current ONNX client doesn't support function calling or provider-hosted tools.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

Create an ONNX-backed agent

// E.g. C:\repos\Phi-4-mini-instruct-onnx\cpu_and_mobile\cpu-int4-rtn-block-32-acc-
level-4
var modelPath = Environment.GetEnvironmentVariable("ONNX_MODEL_PATH") ?? throw new 
InvalidOperationException("ONNX_MODEL_PATH is not set.");
// Get a chat client for ONNX and use it to construct an AIAgent.
using OnnxRuntimeGenAIChatClient chatClient = new(modelPath);
AIAgent agent = chatClient.AsAIAgent(instructions: "You are good at telling jokes.", 
name: "Joker");
// Invoke the agent and output the text result.
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate."));

Tools

Next steps
Dapr


Dapr
The Dapr Conversation building block routes model inference through a Dapr sidecar and 
exposes an IChatClient that can back an Agent Framework .NET agent. The model provider and 
credentials are configured in the Dapr Conversation component rather than directly in the agent 
process.

.NET 10 or later.
Docker and the Dapr CLI.
A configured Dapr Conversation component, such as an Ollama-backed component.

Bash

Bash

DAPR_GRPC_ENDPOINT is optional and defaults to http://localhost:3501. Set 
ConversationComponentName in application code to the name of the Dapr Conversation
component, such as ollama.

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.
Prerequisites

Install the packages

dotnet add package Dapr.AI.Microsoft.Extensions 
dotnet add package Microsoft.Agents.AI --prerelease
Configuration

DAPR_GRPC_ENDPOINT="http://localhost:3501"

Create a Dapr-backed agent


Configure the Dapr sidecar endpoint and Conversation component through dependency 
injection, resolve the IChatClient, and convert it to an agent.

C#

Provider capabilities depend on the Dapr Conversation component and the model behind it.

Tool support is inherited from the configured Dapr Conversation component and model.

Tool Status Notes
Function Tools Varies Requires function-calling support from the configured component and
model.
Tool Approval Varies Available when the model produces function-tool calls.

// the sidecar (see this sample's README). Override it with the DAPR_GRPC_ENDPOINT 
environment
// variable if you run the sidecar on a different port.
var daprGrpcEndpoint = Environment.GetEnvironmentVariable("DAPR_GRPC_ENDPOINT") ?? 
"http://localhost:3501";
// Register the Dapr Conversation client with dependency injection. 
var app = Host.CreateDefaultBuilder()
    .ConfigureServices(services => 
    {
        // Configure the gRPC endpoint for the Dapr sidecar. 
        services.AddDaprConversationClient((_, builder) => 
builder.UseGrpcEndpoint(daprGrpcEndpoint));
        // Provide the name of the Conversation component loaded in the sidecar to 
use.
        services.AddDaprChatClient(opt => opt.ConversationComponentName = "ollama");
    }).Build();
// Get an instance of the Dapr chat client from the dependency injection container. 
using var scope = app.Services.CreateScope();
var daprChatClient = scope.ServiceProvider.GetRequiredService<IChatClient>();
// Use this chat client to construct an AIAgent.
AIAgent agent = daprChatClient.AsAIAgent(instructions: "You are good at telling 
jokes.", name: "Joker");
// Invoke the agent and output the text result.
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate."));

Tools

ﾉ Expand table


Tool Status Notes
Provider-hosted 
tools

❌ Dapr doesn't add a separate Agent Framework hosted-tool surface.

Local MCP Tools ✅ Runs in the application process.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

Next steps
Model Providers overview


Mistral
The Mistral integration provides MistralChatClient for chat agents and MistralEmbeddingClient 
for text embeddings in Agent Framework Python.

Bash

Bash

You can also pass api_key, model, and server_url directly to either client.
Configure transport settings on the client. Agent Framework rejects server_url, http_headers, 
retries, and timeout_ms when you pass them per call through options or additional keyword
arguments. Generation options remain available per call.

Create an Agent with MistralChatClient. The client reads the API key and chat model from the 
environment variables shown in the previous section.

Python

２ Warning
Treat model or embedding output, and model-generated tool calls when supported, as 
untrusted application input. Validate them before code performs side effects or renders 
content. If you configure a custom endpoint, verify that you trust its URL and operator.
Install the package

pip install agent-framework-mistral --pre 
Configuration

MISTRAL_API_KEY="<api-key>" 
MISTRAL_CHAT_MODEL="mistral-small-latest" 
MISTRAL_EMBEDDING_MODEL="mistral-embed"
# Optional compatible endpoint: 
MISTRAL_SERVER_URL="<server-url>"

Create a chat agent


The selected Mistral model determines which model-level capabilities are available.

MistralChatClient supports the following Agent Framework features:

Capability Usage
Streaming Call agent.run(..., stream=True) to iterate over response updates.
Function tools Add Agent Framework function tools to Agent(tools=...).
Structured 
output

Pass a Pydantic model, JSON schema mapping, or JSON object mode through
response_format.

Multimodal 
input

Send image data or URLs and PDF document URLs in user messages.

Reasoning Set reasoning_effort for supported models and read returned thinking as
text_reasoning content.

For a runnable function-tool and streaming example, see the Mistral agent sample .

import asyncio
from agent_framework import Agent
from agent_framework.mistral import MistralChatClient

async def main() -> None:
    client = MistralChatClient()
    try:
        agent = Agent(
            client=client,
            instructions="You are a helpful assistant.", 
        )
        response = await agent.run("How many days are in a week?") 
        print(response.text)
    finally:
        await client.close()

asyncio.run(main())

Chat capabilities

ﾉ Expand table

Generate embeddings


Create the client and call get_embeddings().

Python

Use MistralEmbeddingOptions to request a supported output dimension. You can also set
MISTRAL_SERVER_URL when the application uses a custom compatible endpoint.

async def basic_embedding_example() -> None: 
    """Generate embeddings for a list of texts."""
    print("=== Basic Embedding Generation ===")
    # 1. Create the embedding client using environment-based configuration. 
    client = MistralEmbeddingClient()
    # 2. Generate embeddings for multiple texts.
    texts = ["Hello, world!", "How are you?", "Agent Framework with Mistral AI"] 
    try:
        result = await client.get_embeddings(texts)
        # 3. Print the generated vectors and usage metadata. 
        print(f"Generated {len(result)} embeddings")
        for i, embedding in enumerate(result):
            print(f"  Text {i + 1}: dimensions={embedding.dimensions}, vector= 
{embedding.vector[:5]}...")
        if result.usage:
            print(
                f"  Usage: {result.usage['input_token_count']} input tokens, " 
                f"{result.usage['total_token_count']} total tokens"
            )
    finally:
        await client.close()

async def embedding_with_options_example() -> None: 
    """Generate embeddings with custom dimensions."""
    print("\n=== Embedding with Custom Dimensions ===")
    from agent_framework.mistral import MistralEmbeddingOptions
    # Only some models support a custom output dimension (e.g. codestral-embed; 
mistral-embed does not).
    client = MistralEmbeddingClient(model="codestral-embed")
    options: MistralEmbeddingOptions = {"dimensions": 256}

） Important


MistralChatClient supports locally invoked function tools and the Agent Framework function-
invocation loop. The selected model must support function calling.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

Mistral AI is a third-party system. Review its service terms, data handling, regional 
boundaries, model licensing, and usage costs before sending application data.
Tools

Next steps
RAG


Agent services
Agent services provide a remote or managed agent runtime rather than only model inference. 
The service can own the agent definition, hosted tools, permissions, sessions, or execution 
lifecycle while Agent Framework exposes a consistent run interface to your application.
For inference clients where your application owns the agent definition and orchestration, see 
Model Providers.

Agent service C# Python Go What the service owns 
Microsoft
Foundry

✅ ✅ ✅ Prompt or Hosted Agent definition, versions, hosted tools,
conversations, and service-side execution
GitHub Copilot ✅ ✅ ✅ Coding-agent runtime, sessions, permissions, built-in shell/file/URL
capabilities, and MCP connections
Copilot Studio ✅ ✅ ❌ Published agent topics, knowledge, actions, plugins, and remote
execution
Anthropic 
Claude

❌ ✅ ❌ Claude Agent SDK runtime, sessions, permissions, built-in tools, and
MCP connections
A2A ✅ ✅ ✅ Remote A2A-compliant agent definition, tools, sessions, tasks, and
execution

Go invokes existing Foundry agents through foundryprovider.ServerAgent. It doesn't provide the 
Foundry-hosted deployment helpers available in the other SDKs.

Model Providers for model inference clients.
Foundry Hosted Agents for deploying an Agent Framework application as a managed 
container.

Available agent services

ﾉ Expand table

Related integrations

Next steps


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Microsoft Foundry


Microsoft Foundry Agent Service
FoundryAgent connects Agent Framework to an agent definition managed by Microsoft Foundry 
Agent Service. The agent's model, instructions, hosted tools, and version are configured in 
Foundry; your application connects to that definition and uses the standard Agent Framework 
run, streaming, and session APIs.
Use this integration for:
Prompt Agents, which are named and versioned server-side agent definitions.
Hosted Agents, which are deployed agent applications reached through an agent-specific 
endpoint.
For direct model inference where your application owns the agent definition, see Microsoft 
Foundry model provider. To deploy an Agent Framework application as a Hosted Agent, see 
Foundry Hosted Agents.

Bash

Create an AIProjectClient for the Foundry project and wrap an AgentReference as a 
FoundryAgent. Pin the version when the application must use a specific Prompt Agent definition.

C#

Install the package

dotnet add package Microsoft.Agents.AI.Foundry --prerelease 
Connect to a Prompt Agent

using Azure.AI.Extensions.OpenAI; 
using Azure.AI.Projects;
using Azure.AI.Projects.Agents; 
using Azure.Identity;
using Microsoft.Agents.AI.Foundry;
var projectClient = new AIProjectClient(
    new Uri(Environment.GetEnvironmentVariable("FOUNDRY_PROJECT_ENDPOINT")!),
    new DefaultAzureCredential());
FoundryAgent agent = projectClient.AsAIAgent(
    new AgentReference(


You can also retrieve a ProjectsAgentRecord to use its latest version or a ProjectsAgentVersion to 
use an explicitly retrieved version, then pass that object to projectClient.AsAIAgent(...).

Use AgentAdministrationClient when the application should resolve the latest registered version 
by name.

C#

Hosted Agents expose an agent-specific OpenAI endpoint. Build the endpoint from the project 
endpoint and registered agent name, then pass it to AIProjectClient.AsAIAgent(...).

C#

        Environment.GetEnvironmentVariable("FOUNDRY_AGENT_NAME")!, 
        Environment.GetEnvironmentVariable("FOUNDRY_AGENT_VERSION")!));
Console.WriteLine(await agent.RunAsync("What can you help me with?"));

Retrieve the latest Prompt Agent version

ProjectsAgentRecord agentRecord =
    await projectClient.AgentAdministrationClient.GetAgentAsync(
        Environment.GetEnvironmentVariable("FOUNDRY_AGENT_NAME")!);
FoundryAgent latestAgent = projectClient.AsAIAgent(agentRecord); 
Console.WriteLine(await latestAgent.RunAsync("What can you help me with?"));

） Important
A FoundryAgent uses the model, instructions, and hosted tools stored in its Foundry 
definition. Configure those capabilities in Foundry; the client can't replace them at run time.

２ Warning
DefaultAzureCredential is convenient for development. In production, prefer a specific 
credential such as ManagedIdentityCredential to avoid unintended credential probing.
Connect to a Hosted Agent

Env.TraversePath().Load();
// Port the Hosted-* samples listen on when run locally with `dotnet run`.


The endpoint's administrator-controlled version selector determines the active Hosted Agent 
version.

After connecting, use the same APIs as other Agent Framework agents:
Run a request with RunAsync or run.
Stream updates with RunStreamingAsync or run(..., stream=True).
Reuse an AgentSession to continue a conversation.
Use Foundry server-side conversation APIs when the conversation must be visible and 
persisted in the Foundry project.
Keep Foundry agent names, versions, endpoints, and conversation identifiers in trusted server-
side state. Authorize the caller before resuming any existing conversation.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

const int LocalAgentPort = 8088;
// AZURE_AI_AGENT_NAME is the registered server-side agent name.
string agentName = Environment.GetEnvironmentVariable("AZURE_AI_AGENT_NAME")
    ?? throw new InvalidOperationException("AZURE_AI_AGENT_NAME is not set.");
// Pick the server to talk to. `--local` and `--remote` mirror the flag `azd ai agent 
invoke`
// exposes; with neither, ask at startup.
    ══════════════════════════════════════════════════════════
    """);
Console.ResetColor(); 
Console.WriteLine();

Run, stream, and continue conversations

Next steps
Review Microsoft Foundry model provider


GitHub Copilot
Microsoft Agent Framework supports creating agents that use the GitHub Copilot SDK as their 
backend. GitHub Copilot agents provide access to powerful coding-oriented AI capabilities, 
including shell command execution, file operations, URL fetching, and Model Context Protocol 
(MCP) server integration.

Add the required NuGet packages to your project.

.NET CLI

As a first step, create a CopilotClient and start it. Then use the AsAIAgent extension method to 
create an agent.

C#

） Important
GitHub Copilot agents require an authenticated GitHub Copilot runtime. Some SDKs use an 
installed CLI, while the Go SDK uses the bundled runtime by default. For security, it is 
recommended to run agents with shell or file permissions in a containerized environment 
(Docker/Dev Container).
Getting Started

dotnet add package Microsoft.Agents.AI.GitHub.Copilot 
Create a GitHub Copilot Agent

using GitHub.Copilot;
using Microsoft.Agents.AI;
await using CopilotClient copilotClient = new(); 
await copilotClient.StartAsync();
AIAgent agent = copilotClient.AsAIAgent(sessionConfig: null);
Console.WriteLine(await agent.RunAsync("What is Microsoft Agent Framework?"));


You can provide function tools and custom instructions when creating the agent:

C#

Get responses as they are generated:

C#

Maintain conversation context across multiple interactions using sessions:

With Tools and Instructions

using GitHub.Copilot;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIFunction weatherTool = AIFunctionFactory.Create((string location) =>
{
    return $"The weather in {location} is sunny with a high of 25C."; 
}, "GetWeather", "Get the weather for a given location.");
await using CopilotClient copilotClient = new(); 
await copilotClient.StartAsync();
AIAgent agent = copilotClient.AsAIAgent(
    tools: [weatherTool],
    instructions: "You are a helpful weather agent.");
Console.WriteLine(await agent.RunAsync("What's the weather like in Seattle?"));
Agent Features
Streaming Responses

await using CopilotClient copilotClient = new(); 
await copilotClient.StartAsync();
AIAgent agent = copilotClient.AsAIAgent(sessionConfig: null);
await foreach (AgentResponseUpdate update in agent.RunStreamingAsync("Tell me a short 
story."))
{
    Console.Write(update);
}
Console.WriteLine();
Session Management


C#

By default, the agent cannot execute shell commands, read/write files, or fetch URLs. To enable 
these capabilities, provide a permission handler via SessionConfig:

C#

await using CopilotClient copilotClient = new(); 
await copilotClient.StartAsync();
await using GitHubCopilotAgent agent = new(
    copilotClient,
    instructions: "You are a helpful assistant. Keep your answers short.");
AgentSession session = await agent.CreateSessionAsync();
// First turn
await agent.RunAsync("My name is Alice.", session);
// Second turn - agent remembers the context
AgentResponse response = await agent.RunAsync("What is my name?", session); 
Console.WriteLine(response); // Should mention "Alice"
Permissions

static Task<PermissionDecision> PromptPermission( 
    PermissionRequest request, PermissionInvocation invocation)
{
    Console.WriteLine($"\n[Permission Request: {request.Kind}]"); 
    Console.Write("Approve? (y/n): ");
    string? input = Console.ReadLine()?.Trim().ToUpperInvariant(); 
    PermissionDecision decision = input is "Y" or "YES"
        ? PermissionDecision.ApproveOnce() 
        : PermissionDecision.Reject();
    return Task.FromResult(decision);
}
await using CopilotClient copilotClient = new(); 
await copilotClient.StartAsync();
SessionConfig sessionConfig = new()
{
    OnPermissionRequest = PromptPermission,
};
AIAgent agent = copilotClient.AsAIAgent(sessionConfig);
Console.WriteLine(await agent.RunAsync("List all files in the current directory"));


Because the GitHub Copilot SDK owns the tool-calling loop, approval for custom function tools is 
enforced through the SDK's native pre-execution hook rather than the standard Agent 
Framework approval round-trip. When you register a tool wrapped in
ApprovalRequiredAIFunction, the agent installs a default OnPreToolUse hook that returns "ask" 
for that tool and routes the decision to your OnPermissionRequest handler:

C#

Tool Approval

using GitHub.Copilot;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIFunction deleteFile = AIFunctionFactory.Create(
    (string path) => $"Deleted {path}.", 
    "DeleteFile",
    "Deletes a file.");
await using CopilotClient copilotClient = new(); 
await copilotClient.StartAsync();
SessionConfig sessionConfig = new()
{
    // Wrapping the tool marks it approval-required; the agent turns this into an 
"ask" at OnPreToolUse.
    Tools = [new ApprovalRequiredAIFunction(deleteFile)],
    // OnPermissionRequest decides the "asked" tools (and Copilot's built-in 
shell/file/URL prompts).
    OnPermissionRequest = PromptPermission,
};
AIAgent agent = copilotClient.AsAIAgent(sessionConfig);
Console.WriteLine(await agent.RunAsync("Delete the file temp.txt"));

２ Warning
If you provide your own OnPreToolUse hook via SessionConfig.Hooks, it takes precedence 
and the agent does not install its default approval hook. You are then fully responsible for 
enforcing approval for any ApprovalRequiredAIFunction you register (for example, by 
returning a "deny" or "ask" decision). The agent logs a warning naming any approval-
required tool your hook must handle.


Connect to local (stdio) or remote (HTTP) MCP servers for extended capabilities:

C#

Tool Status Notes
Function Tools ✅ Standard AIFunction instances.

MCP Servers

await using CopilotClient copilotClient = new(); 
await copilotClient.StartAsync();
SessionConfig sessionConfig = new()
{
    OnPermissionRequest = PromptPermission,
    McpServers = new Dictionary<string, McpServerConfig> 
    {
        // Local stdio server
        ["filesystem"] = new McpStdioServerConfig 
        {
            Command = "npx",
            Args = ["-y", "@modelcontextprotocol/server-filesystem", "."], 
            Tools = ["*"],
        },
        // Remote HTTP server
        ["microsoft-learn"] = new McpHttpServerConfig 
        {
            Url = "https://learn.microsoft.com/api/mcp", 
            Tools = ["*"],
        },
    },
};
AIAgent agent = copilotClient.AsAIAgent(sessionConfig);
Console.WriteLine(await agent.RunAsync("Search Microsoft Learn for 'Azure Functions' 
and summarize the top result"));

 Tip
See the .NET samples for complete runnable examples.
Tools

ﾉ Expand table


Tool Status Notes
Tool Approval ✅ Provided by the framework's function-invoking chat client; works with
any function-tool call.
Code Interpreter ❌ Not a Copilot CLI capability. 
File Search ❌ Not a Copilot CLI capability.
Web Search ❌ Not exposed as a hosted tool. 
Shell / file system / URL
fetching

✅ Built into the Copilot CLI runtime and gated by the Permissions handler
you supply.
Hosted MCP Tools ✅ Remote (HTTP) MCP servers configured via SessionConfig.McpServers.
See MCP Servers.
Local MCP Tools ✅ Local (stdio) MCP servers configured via SessionConfig.McpServers.
See MCP Servers.

The agent is a standard AIAgent and supports all standard AIAgent operations.
For more information on how to run and interact with agents, see the Agent getting started 
tutorials.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

Using the Agent

Next steps
Copilot Studio


Copilot Studio
Copilot Studio integration enables you to use Copilot Studio agents within the Agent Framework.
The following example shows how to create an agent using Copilot Studio:

C#

Copilot Studio agents run remotely: the agent definition (topics, knowledge sources, generative 
actions, plugins, MCP servers) is authored in the Copilot Studio portal. The Agent Framework 
Copilot Studio client invokes the published agent and surfaces its responses — it does not 
expose Agent Framework tool types (function tools, code interpreter, file search, hosted/local 
MCP, etc.) at the client. To extend the agent's capabilities, configure those capabilities on the 
Copilot Studio agent itself.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/23/2026

using System;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Agents.AI.CopilotStudio;
// Create a Copilot Studio agent using the IChatClient pattern
// Requires: dotnet add package Microsoft.Agents.AI.CopilotStudio --prerelease 
var copilotClient = new CopilotStudioChatClient(
    environmentId: "<your-environment-id>", 
    agentIdentifier: "<your-agent-id>", 
    credential: new AzureCliCredential());
AIAgent agent = copilotClient.AsAIAgent(
    instructions: "You are a helpful enterprise assistant.");
Console.WriteLine(await agent.RunAsync("What are our company policies on remote 
work?"));
Tools

Next steps
Custom Provider


Anthropic Claude
agent-framework-claude wraps the Claude Agent SDK as ClaudeAgent. It uses Claude's managed 
agent runtime, sessions, permission model, built-in tools, and MCP support while exposing the 
Agent Framework run and streaming interfaces.
This integration is distinct from the Anthropic model provider, which uses Claude as the model 
behind an application-owned Agent Framework agent.

Install and configure the Claude Code CLI.
Choose a Claude model and permission mode.
Run the agent in a constrained working directory when enabling file or shell tools.

Bash

Variable Purpose
CLAUDE_AGENT_MODEL Claude model used by the managed runtime.
CLAUDE_AGENT_PERMISSION_MODE Default permission mode for built-in and MCP tools.
CLAUDE_AGENT_CLI_PATH Optional explicit path to the Claude Code CLI.
CLAUDE_AGENT_CWD Working directory exposed to the runtime.
CLAUDE_AGENT_MAX_TURNS Optional maximum number of agent turns.
CLAUDE_AGENT_MAX_BUDGET_USD Optional cost budget for a run.

Explicit zero values for max_turns and max_budget_usd are forwarded to the Claude Agent SDK. 
Only unset ( None) values are omitted.

Prerequisites

Install the package

pip install agent-framework-claude --pre 
Configuration

ﾉ Expand table


ClaudeAgent supports regular and streaming runs and can expose Agent Framework function 
tools.

Python

When you inject an existing ClaudeSDKClient, the agent borrows it and skips CLI-path, working-
directory, permission, and other client-construction settings. Configure and close the injected 
client in your application.
Additional samples demonstrate:
Claude built-in file and shell tools.

Create a ClaudeAgent

async def non_streaming_example() -> None: 
    """Example of non-streaming response."""
    print("=== Non-streaming Example ===")
    agent = ClaudeAgent( 
        name="BasicAgent",
        instructions="You are a helpful assistant. Keep responses concise.", 
        tools=[get_weather],
    )
    async with agent:
        query = "What's the weather in Seattle?"
        print(f"User: {query}")
        result = await agent.run(query) 
        print(f"Agent: {result.text}\n")

async def streaming_example() -> None: 
    """Example of streaming response."""
    print("=== Streaming Example ===")
    agent = ClaudeAgent( 
        name="StreamingAgent",
        instructions="You are a helpful assistant.", 
        tools=[get_weather],
    )
    async with agent:
        query = "What's the weather in Paris?"
        print(f"User: {query}")
        print("Agent: ", end="", flush=True)
        async for chunk in agent.run(query, stream=True):
            if chunk.text:
                print(chunk.text, end="", flush=True)
        print("\n")


Interactive permission handling.
Local and remote MCP servers.
Session persistence and resumption.
Sequential workflows that pass prior messages between Claude agents. 
URL fetching and multiple permission rules.
When ClaudeAgent receives multiple messages, it sends one prompt that frames them as 
conversation history and labels each message by role. This approach preserves role boundaries 
during agent handoffs, but it doesn't replay native Claude multi-role history or share a Claude 
session. A single user message remains unchanged.

Start with the least-permissive Claude Agent SDK permission mode that supports the task. 
Require explicit approval for shell, file, network, or other side-effecting operations.
Don't expose credentials through environment variables or readable files in the agent 
working directory.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

Permission considerations

Next steps
A2A agent service


A2A agent service
The A2AAgent enables your application to connect to remote agents that are exposed via the 
Agent-to-Agent (A2A) protocol . It wraps any A2A-compliant endpoint as a standard AIAgent, 
so you can use familiar methods like RunAsync and RunStreamingAsync to interact with remote 
agents regardless of what framework or technology they were built with.
To expose an Agent Framework agent as an A2A server, see Host agents with A2A.

Add the required NuGet package to your project:

.NET CLI

Before communicating with a remote A2A agent, you need to discover it and create an AIAgent 
instance. The A2A protocol defines three discovery strategies , each supported by the Agent 
Framework.

A2A agents can make their Agent Card discoverable at a standardized path: 
https://{domain}/.well-known/agent-card.json. Use the A2ACardResolver to fetch the card and
create an agent in a single call:

C#

Getting Started

dotnet add package Microsoft.Agents.AI.A2A --prerelease 
Agent Discovery

Well-Known URI

using A2A;
using Microsoft.Agents.AI;
// Initialize a resolver pointing at the remote agent's host. 
A2ACardResolver resolver = new(new Uri("https://a2a-agent.example.com"));
// Resolve the agent card and create an AIAgent in one step. 
AIAgent agent = await resolver.GetAIAgentAsync();


In enterprise environments or public marketplaces, Agent Cards are often managed by a central 
registry. If you already have an AgentCard obtained from such a registry, convert it directly to an
AIAgent:

C#

For tightly coupled systems or development scenarios where the agent endpoint is known ahead 
of time, create an A2AClient directly and convert it to an AIAgent:

C#

// Use the agent.
Console.WriteLine(await agent.RunAsync("Hello!"));

 Tip
GetAIAgentAsync also accepts an optional A2AClientOptions parameter for protocol 
selection.
Catalog-Based Discovery

using A2A;
using Microsoft.Agents.AI;
// Assume agentCard was retrieved from a registry or catalog.
AgentCard agentCard = await GetAgentCardFromRegistryAsync("travel-planner");
AIAgent agent = agentCard.AsAIAgent();
Console.WriteLine(await agent.RunAsync("Plan a trip to Paris."));
Direct Configuration

using A2A;
using Microsoft.Agents.AI;
// Create a client pointing at the known agent endpoint.
A2AClient a2aClient = new(new Uri("https://a2a-agent.example.com"));
AIAgent agent = a2aClient.AsAIAgent(name: "my-agent", description: "A helpful 
assistant.");
Console.WriteLine(await agent.RunAsync("What can you help me with?"));


A2A agents can expose multiple protocol bindings such as HTTP+JSON and JSON-RPC. By 
default, HTTP+JSON is preferred over JSON-RPC. Use A2AClientOptions.PreferredBindings to 
explicitly control which protocol binding is used:

C#

A2A supports streaming responses via Server-Sent Events. Use RunStreamingAsync to receive 
updates in real time as the remote agent processes the request:

C#

Protocol Selection

７ Note
The remote A2A agent must be available at an endpoint that supports the selected protocol 
binding.

using A2A;
using Microsoft.Agents.AI;
A2ACardResolver agentCardResolver = new(new Uri("https://a2a-agent.example.com"));
AgentCard agentCard = await agentCardResolver.GetAgentCardAsync();
// Prefer HTTP+JSON protocol binding. For JSON-RPC, set PreferredBindings = 
[ProtocolBindingNames.JsonRpc]
A2AClientOptions options = new()
{
    PreferredBindings = [ProtocolBindingNames.HttpJson]
};
AIAgent agent = agentCard.AsAIAgent(options: options);
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate."));
Streaming

using A2A;
using Microsoft.Agents.AI;
A2ACardResolver resolver = new(new Uri("https://a2a-agent.example.com")); 
AIAgent agent = await resolver.GetAIAgentAsync();
await foreach (var update in agent.RunStreamingAsync("Write a short story about a 
robot."))


A2A agents support background responses for handling long-running operations. When a 
remote A2A agent returns a task instead of an immediate message, the Agent Framework 
provides a continuation token that you can use to poll for results or reconnect to interrupted 
streams.

For non-streaming scenarios, use AllowBackgroundResponses to receive a continuation token and 
poll until the task completes:

C#

{
    if (!string.IsNullOrEmpty(update.Text)) 
    {
        Console.Write(update.Text); 
    }
}
Background Responses

Polling for Task Completion

using A2A;
using Microsoft.Agents.AI;
A2ACardResolver resolver = new(new Uri("https://a2a-agent.example.com")); 
AIAgent agent = await resolver.GetAIAgentAsync();
AgentSession session = await agent.CreateSessionAsync();
// AllowBackgroundResponses must be true so the server returns immediately with a 
continuation token
// instead of blocking until the task is complete.
AgentRunOptions options = new() { AllowBackgroundResponses = true };
// Start the initial run with a long-running task. 
AgentResponse response = await agent.RunAsync(
    "Conduct a comprehensive analysis of quantum computing applications in 
cryptography.",
    session,
    options: options);
// Poll until the response is complete.
while (response.ContinuationToken is { } token)
{
    // Wait before polling again.
    await Task.Delay(TimeSpan.FromSeconds(2));
    // Continue with the token.
    response = await agent.RunAsync(session, options: new AgentRunOptions { 


In streaming scenarios, each update may include a continuation token. If the stream is 
interrupted, use the token to reconnect and obtain the response stream from the beginning:

C#

ContinuationToken = token });
}
Console.WriteLine(response);
Stream Reconnection

using A2A;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
A2ACardResolver resolver = new(new Uri("https://a2a-agent.example.com")); 
AIAgent agent = await resolver.GetAIAgentAsync();
AgentSession session = await agent.CreateSessionAsync();
ResponseContinuationToken? continuationToken = null;
await foreach (var update in agent.RunStreamingAsync(
    "Conduct a comprehensive analysis of quantum computing applications in 
cryptography.",
    session))
{
    // Save the continuation token to reconnect later if the stream is interrupted.
    // Continuation tokens are only returned for long-running tasks. If the A2A agent 
    // returns a message instead of a task, the continuation token will not be 
initialized.
    if (update.ContinuationToken is { } token)
    {
        continuationToken = token;
    }
}
// If the stream was interrupted and a continuation token was captured, 
// reconnect to the response stream using the saved continuation token. 
if (continuationToken is not null)
{
    await foreach (var update in agent.RunStreamingAsync(
        session,
        options: new() { ContinuationToken = continuationToken })) 
    {
        if (!string.IsNullOrEmpty(update.Text)) 
        {
            Console.WriteLine(update.Text);
        }


A2AAgent is a transport-level wrapper around a remote A2A agent. Whatever tools the remote 
agent uses live on the remote side and are invisible to your code. Agent Framework tool types 
(function tools, code interpreter, file search, hosted/local MCP, etc.) are not configured on the
A2AAgent itself — to extend the remote agent's capabilities, change the remote agent's 
configuration.

Go deeper:
Custom agents
A2A protocol specification
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/23/2026

    }
}

７ Note
A2A agents support stream reconnection (obtaining the same response stream from the 
beginning), not stream resumption from a specific point in the stream.
Tools

Next steps
Host agents with A2A


Tool integrations
Tool integrations add execution capabilities that aren't part of the core function-tool abstraction. 
They can expose provider-managed tool collections, local execution environments, or optional 
tool packages.

Tool integration Purpose
Microsoft Foundry Toolbox Reuse named, versioned bundles of Foundry-hosted tool configurations. 
Shell tools Run local or containerized shell commands and inject environment details.

For built-in function tools, approval, hosted tools, and MCP concepts, see Agent tools.

Last updated on 08/25/2026

Available tool integrations

ﾉ Expand table

Next steps
Use shell tools


Microsoft Foundry Toolbox
A Microsoft Foundry Toolbox is a named, versioned server-side bundle of hosted tool 
configurations, such as code interpreter, file search, image generation, MCP, and web search. 
Toolboxes let you manage tool configuration once in Foundry and reuse it across agents.
Agent Framework covers Toolbox consumption. Create and update Toolbox versions through the 
Foundry portal or the azure-ai-projects SDK.

For a service-managed FoundryAgent, attach the Toolbox to the agent definition in Foundry.
For a hosted agent built with Microsoft Agent Framework, use AddFoundryToolboxes from
Microsoft.Agents.AI.Foundry.Hosting, as shown in the following example.
Use a .NET 10 web project with implicit usings enabled, matching versions of 
Microsoft.Agents.AI.Foundry and Microsoft.Agents.AI.Foundry.Hosting, and DotNetEnv. Set
TOOLBOX_NAME to an existing toolbox and FOUNDRY_MODEL to your model deployment. Foundry 
supplies FOUNDRY_PROJECT_ENDPOINT to the deployed host. For local model access, set
FOUNDRY_PROJECT_ENDPOINT and sign in with Azure CLI. Hosted deployments fall back to the azd-
managed AZURE_AI_MODEL_DEPLOYMENT_NAME. The hosting integration loads toolbox tools when
FOUNDRY_PROJECT_ENDPOINT is available.

C#

） Important
FoundryToolbox is provided by the beta agent-framework-foundry-hosting package and can 
change before stable release.

using DotNetEnv;
using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Foundry.Hosting;
// Load .env file if present (for local development) 
Env.TraversePath().Load();
string endpoint = 
System.Environment.GetEnvironmentVariable("FOUNDRY_PROJECT_ENDPOINT")
    ?? throw new InvalidOperationException("FOUNDRY_PROJECT_ENDPOINT is not set."); 
string deploymentName = FirstNonBlank(
    System.Environment.GetEnvironmentVariable("FOUNDRY_MODEL"), 
    System.Environment.GetEnvironmentVariable("AZURE_AI_MODEL_DEPLOYMENT_NAME"),


The same hosting registration supports tools configured for per-user OAuth consent on their 
toolbox connections. Users still need the required permissions and consent; no separate host-
registration block is needed.
For the project files and deployment instructions, see Hosted-Toolbox . For per-user consent 
setup, see Hosted-Toolbox-AuthPaths .

Microsoft Foundry model provider

    "gpt-4o")!;
string toolboxName = FirstNonBlank( 
    System.Environment.GetEnvironmentVariable("TOOLBOX_NAME"),
    "my-toolset")!;
// WARNING: DefaultAzureCredential is convenient for development but requires careful 
consideration in production.
// In production, consider using a specific credential (e.g., 
ManagedIdentityCredential) to avoid
// latency issues, unintended credential probing, and potential security risks from 
fallback mechanisms.
// Use a chained credential: try a temporary dev token first (for local Docker 
debugging),
// then fall back to DefaultAzureCredential (for local dev via dotnet run / managed 
identity in production).
    .AsAIAgent(
        model: deploymentName,
            Use the available tools to answer user questions.
            If a tool is not available for a request, let the user know clearly. 
            """,
        name: System.Environment.GetEnvironmentVariable("AGENT_NAME") ?? "hosted-
toolbox-agent",
        description: "Hosted agent backed by Foundry Toolbox MCP tools");
// ── Build the host ────────────────────────────────────────────────────────────
var builder = WebApplication.CreateBuilder(args);
// Register the agent and response handler
// Register Foundry Toolbox: each response opens its own connection to the MCP proxy 
under the
// caller's identity and makes the toolbox tools available to that response.
// The toolbox name must match a toolbox registered in your Foundry project.
// When FOUNDRY_PROJECT_ENDPOINT is absent (e.g., in local development without Foundry 
// infrastructure), startup succeeds without error and no toolbox tools are loaded. 
builder.Services.AddFoundryToolboxes(credential, toolboxName);
#endif
var app = builder.Build(); 
app.MapFoundryResponses();

Related guidance


Microsoft Foundry Agent Service 
Local MCP tools
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026


Shell tools
The beta agent-framework-tools Python package provides shell execution and environment-
awareness tools through the agent_framework.tools namespace.

Tool Use it when
LocalShellTool Commands are trusted or individually approved and should run in the agent
process's host environment.
DockerShellTool Model-generated shell commands need OCI-container isolation. 
ShellEnvironmentProvider The model needs the active shell family, operating system, working directory,
and installed CLI versions.
ShellPolicy You want an allow-list or deny-list pre-filter before approval or execution.

Bash

LocalShellExecutor supports stateless and persistent modes. ShellEnvironmentProvider probes 
the active environment and adds authoritative shell guidance to the agent context.

C#

ﾉ Expand table

２ Warning
Model-generated shell commands are untrusted. Validate and approve them before 
execution. Use the least-privileged execution tier that supports the task.
Install the package

dotnet add package Microsoft.Agents.AI.Tools.Shell --prerelease 
Use local shell and environment awareness

using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Tools.Shell;


using Microsoft.Extensions.AI;
var endpoint = Environment.GetEnvironmentVariable("FOUNDRY_PROJECT_ENDPOINT") ?? throw 
new InvalidOperationException("FOUNDRY_PROJECT_ENDPOINT is not set.");
var deploymentName = Environment.GetEnvironmentVariable("FOUNDRY_MODEL") ?? "gpt-5.4-
mini";
// WARNING: DefaultAzureCredential is convenient for development but requires careful 
consideration in production.
// In production, consider using a specific credential (e.g., 
ManagedIdentityCredential) to avoid
// latency issues, unintended credential probing, and potential security risks from 
fallback mechanisms.
var aiProjectClient = new AIProjectClient(new Uri(endpoint), new 
DefaultAzureCredential());
const string Instructions = """
    You are an agent with a single tool: run_shell. Use it to satisfy the
    user's request. Do not describe what you would do — actually run the 
    commands. Reply with the final answer derived from real output.
    """;
// --------------------------------------------------------------------
// 1. Stateless mode — each call gets a fresh shell.
// --------------------------------------------------------------------
Console.WriteLine("### Stateless mode\n");
await using (var statelessShell = new LocalShellExecutor(new() { Mode = 
ShellMode.Stateless, AcknowledgeUnsafe = true }))
{
    var envProvider = new ShellEnvironmentProvider(statelessShell);
    var statelessAgent = aiProjectClient.AsAIAgent(new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            ModelId = deploymentName,
            Instructions = Instructions,
            Tools = [statelessShell.AsAIFunction(requireApproval: false)], 
        },
        AIContextProviders = [envProvider], 
    });
// --------------------------------------------------------------------
// 2. Persistent mode — one shell, reused across calls. State carries. 
// --------------------------------------------------------------------
Console.WriteLine("\n### Persistent mode\n");
await using (var persistentShell = new LocalShellExecutor(new() { Mode = 
ShellMode.Persistent, AcknowledgeUnsafe = true }))
{
    var envProvider = new ShellEnvironmentProvider(persistentShell);
    var persistentAgent = aiProjectClient.AsAIAgent(new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            ModelId = deploymentName,
            Instructions = Instructions,
            Tools = [persistentShell.AsAIFunction(requireApproval: false)],


ShellPolicy is also available for command pre-filtering. A dedicated runnable 
DockerShellExecutor sample isn't currently published.

Plain agents and HarnessAgent use the same two-part shell setup: register the executor's function 
as a tool, and add ShellEnvironmentProvider when the model should receive shell, operating-
system, working-directory, and CLI-version context. HarnessAgent doesn't create or own a shell 
executor:

C#

        },
        AIContextProviders = [envProvider], 
    });
    var persistentSession = await persistentAgent.CreateSessionAsync();
    // State carries across calls in persistent mode: cd into temp, then
    // verify the next call sees the new CWD.
    Console.WriteLine(await persistentAgent.RunAsync("Change directory into the system 
temp folder, then print the current working directory.", persistentSession));
    Console.WriteLine();
    Console.WriteLine(await persistentAgent.RunAsync("In a NEW shell call, print the 
current working directory again. Tell me whether it still matches the temp folder.", 
persistentSession));
    Console.WriteLine();
    // Same idea with an exported variable: set in one call, read in the next. 
    Console.WriteLine(await persistentAgent.RunAsync("Set the environment variable 
DEMO_TOKEN to the value 'hello-world'.", persistentSession));
    Console.WriteLine();
    Console.WriteLine(await persistentAgent.RunAsync("Print the current value of 
DEMO_TOKEN. Tell me exactly what value the shell reports.", persistentSession));
    Console.WriteLine();
    PrintSnapshot(envProvider.CurrentSnapshot!);
}

Use shell tools with Harness Agent

using System.IO;
using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Tools.Shell; 
using Microsoft.Extensions.AI;
await using var shell = new LocalShellExecutor(new LocalShellExecutorOptions
{
    WorkingDirectory = Directory.GetCurrentDirectory(), 
    Timeout = LocalShellExecutor.DefaultTimeout,
});


AsAIFunction defaults to the name run_shell and requireApproval: true. LocalShellExecutor 
defaults to persistent mode, a 64-KiB cap per output stream, and no timeout; the example 
explicitly uses the recommended 30-second LocalShellExecutor.DefaultTimeout.
ShellEnvironmentProviderOptions defaults to probing git, dotnet, node, python, and docker, 
with a five-second timeout per probe.
Create one persistent executor per user session and dispose it when the session ends. Don't share 
it across users or concurrent conversations because working directory, environment, shell history, 
background jobs, and the command queue are shared. ShellPolicy is only a pre-filter; keep 
approval enabled, use least-privileged credentials, and prefer DockerShellExecutor when 
commands require a stronger isolation boundary.
Shell tools are available from the prerelease Microsoft.Agents.AI.Tools.Shell package.
HarnessAgent is available from Microsoft.Agents.AI.Harness.

Tool approval 
