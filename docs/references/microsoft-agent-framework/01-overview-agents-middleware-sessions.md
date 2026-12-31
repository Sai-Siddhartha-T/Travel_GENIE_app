Microsoft Agent Framework
Agent Framework brings together four primary areas:

Description
Agents Individual agents that use LLMs to process inputs, call tools and MCP servers, and generate
responses. Supports Microsoft Foundry, Anthropic, Azure OpenAI, OpenAI, Ollama, and 
more.
Harness 
Agent

An opinionated agent with batteries-included capabilities for long, multi-step tasks —
planning and todo tracking, context compaction, file access and memory, don't-ask-again 
tool approval, and observability.
Workflows Functional and graph-based workflows that connect agents and functions through explicit
execution paths.
Integrations Connections to model providers, agent services, tools, context providers, middleware,
evaluation services, and UI frameworks, organized by provider and component.

The framework also provides foundational building blocks, including model clients (chat 
completions and responses), an agent session for state management, context providers for agent 
memory, middleware for intercepting agent actions, and MCP clients for tool integration. 
Together, these components give you the flexibility and power to build interactive, robust, and 
safe AI applications.

.NET CLI

C#

ﾉ Expand table

Get started

dotnet add package Microsoft.Agents.AI.Foundry --prerelease

using System;
using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
AIAgent agent = new AIProjectClient(
        new Uri("https://your-foundry-service.services.ai.azure.com/api/projects/your-
foundry-project"),


That's it — an agent that calls an LLM and returns a response. From here you can add tools, 
multi-turn conversations, middleware, and workflows to build production applications.

Use an agent when… Use a workflow when…
The task is open-ended or conversational The process has well-defined steps
You need autonomous tool use and planning You need explicit control over execution order 
A single LLM call (possibly with tools) suffices Multiple agents or functions must coordinate

If you can write a function to handle the task, do that instead of using an AI agent.

Agent Framework combines AutoGen's simple agent abstractions with Semantic Kernel's 
enterprise features — session-based state management, type safety, middleware, telemetry —
and adds graph-based workflows for explicit multi-agent orchestration.
Semantic Kernel and AutoGen pioneered the concepts of AI agents and multi-agent 
orchestration. The Agent Framework is the direct successor, created by the same teams. It 
combines AutoGen's simple abstractions for single- and multi-agent patterns with Semantic 
Kernel's enterprise-grade features such as session-based state management, type safety, filters, 
telemetry, and extensive model and embedding support. Beyond merging the two, Agent 
Framework introduces workflows that give developers explicit control over multi-agent execution 
paths, plus a robust state management system for long-running and human-in-the-loop 
scenarios. In short, Agent Framework is the next generation of both Semantic Kernel and 
AutoGen.

        new AzureCliCredential()) 
    .AsAIAgent(
        model: "gpt-5.4-mini",
        instructions: "You are a friendly assistant. Keep your answers brief.");
Console.WriteLine(await agent.RunAsync("What is the largest city in France?"));

Get Started — full tutorial
When to use agents vs workflows

ﾉ Expand table

Why Agent Framework?


To learn more about migrating from either Semantic Kernel or AutoGen, see the Migration Guide 
from Semantic Kernel and Migration Guide from AutoGen.
Both Semantic Kernel and AutoGen have benefited significantly from the open-source 
community, and the same is expected for Agent Framework. Microsoft Agent Framework 
welcomes contributions and will keep improving with new features and capabilities.

Go deeper:
Agents — runtime and execution, agent types, conversations, middleware, and safety 
Agent Harness — architecture, capability composition, and customization for long-running 
work
Workflows — functional and graph APIs, execution, state, and advanced composition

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
Next steps
Step 1: Your First Agent


Integrations — providers and components for models, agent services, tools, context, 
middleware, evaluation, and UI
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026


Get started with Agent Framework
This tutorial walks you through building an AI agent from scratch, adding one concept at a time. 
Each step builds on the previous one.

Step What you'll learn
Step 1: Your First Agent Create an agent, invoke it, and stream the response 
Step 2: Add Tools Give the agent a function tool it can call
Step 3: Multi-Turn Conversations Maintain conversation state with sessions 
Step 4: Memory & Persistence Inject persistent context via context providers 
Step 5: Workflows Compose a multi-step workflow
Step 6: Agent Harness Create a harness agent that plans and tracks multi-step tasks 
Step 7: Host Your Agent Expose the agent via hosting infrastructure

 Tip
Building with a compatible coding agent? Install the Microsoft-maintained agent-
framework-builder-python skill to help GitHub Copilot, Claude Code, Cursor, Codex, or 
another compatible client choose current Python Agent Framework patterns and APIs.

ﾉ Expand table

） Important
Agent Framework for Go is in public preview and requires Go 1.26 or later. The Go tutorials 
include the agent harness, and Go supports RAG and semantic chat-history memory. 
Declarative agents, CodeAct, and functional workflows aren't implemented in Go. Report 
issues in the Go repository .
Next steps
Step 1: Your First Agent


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026


Build Agent Framework apps with a 
coding agent
The Microsoft Agent Framework builder skill for .NET, agent-framework-builder-dotnet, gives 
compatible coding agents Microsoft-maintained guidance for building .NET (C#) Agent 
Framework solutions. It helps the coding agent choose an appropriate pattern and progressively 
load focused guidance for the task.
The skill can guide work with:
Plain agents, model providers, tools, sessions, history, context providers, and middleware. 
Harness agents with todos, modes, memory, approvals, skills, background agents, shell 
tools, compaction, and loops.
Workflows and built-in orchestrations, and declarative definitions.
Evaluation, observability, custom clients, custom agents, and integrations.
Hosting and deployment.
The skill provides development guidance to an external coding agent. It isn't a NuGet package 
and doesn't run inside your Agent Framework application.

） Important
This coding-agent skill is different from runtime Agent Skills. Runtime skills are loaded by 
an Agent Framework agent while your application runs. The builder skill helps a coding 
agent create or modify your application source code.

 Tip
Pair the builder skill with the Microsoft Learn MCP Server. The skill gives the coding agent 
focused Agent Framework workflow and implementation guidance, while the Learn MCP 
Server lets it search current Microsoft documentation, fetch complete articles, and find code 
samples during the task. Configure this public, unauthenticated Streamable HTTP endpoint 
in a compatible coding agent:

text


A coding agent that supports the open Agent Skills specification .
GitHub CLI with the preview gh skill commands, or Node.js 22.20 or later if you use the 
cross-agent skills CLI.
A currently supported .NET SDK for new Agent Framework applications.
GitHub CLI skill management is in preview and subject to change.

The .NET builder skill isn't in a tagged release yet, so you need to specify the @main ref. Preview 
the skill before installing it:

Bash

Install the skill:

Bash

The default installation is project-scoped and targets GitHub Copilot in non-interactive use. 
Select another supported coding agent or user scope when needed:

Bash

For current client and scope options, see gh skill install .

https://learn.microsoft.com/api/mcp

Prerequisites

Review and install with GitHub CLI

gh skill preview microsoft/agent-framework agent-framework-builder-dotnet@main

gh skill install microsoft/agent-framework agent-framework-builder-dotnet@main

gh skill install microsoft/agent-framework agent-framework-builder-dotnet@main \
  --agent claude-code \ 
  --scope user
gh skill install microsoft/agent-framework agent-framework-builder-dotnet@main \
  --agent cursor
gh skill install microsoft/agent-framework agent-framework-builder-dotnet@main \
  --agent codex


As an alternative, install the skill with the cross-agent skills CLI:

Bash

Review the CLI's supported coding agents and runtime requirements before installation.

Prompt the coding agent naturally. Compatible clients discover and activate the skill from its 
metadata; don't assume a universal slash command.
Example prompts:
Build a .NET Agent Framework agent with Microsoft Foundry, function tools, sessions, 
and tests.
Add approval-required tools and persistent conversation history to this Agent 
Framework application.
Convert this multi-agent design into an Agent Framework workflow and add 
checkpointing.
Create a harness agent with todos, file access, and safe shell tooling. 
Review this .NET Agent Framework application for current APIs and package
requirements.
Prepare this Agent Framework agent for hosting in ASP.NET Core and add an evaluation
plan.
Include constraints such as the model provider, hosting target, persistence requirements, security 
boundary, and target .NET version when you know them.

The skill instructs a coding agent to:
Inspect the existing solution, including target frameworks, SDK version, package 
management, and installed Microsoft.Agents.AI.* packages.
Choose the smallest suitable pattern, such as a plain agent, harness, workflow, 
orchestration, or declarative definition.

Install with the cross-agent skills CLI

npx skills add microsoft/agent-framework --skill agent-framework-builder-dotnet

Use the skill

What the coding agent should do


Load only the relevant focused references.
Add only the narrow set of packages the application needs, and check each package's 
maturity before depending on it, because some packages are prerelease.
Read endpoints, models, and keys from configuration, and prefer token credentials over 
hard-coded API keys.
Validate the generated application with the repository's existing tests and runnable samples.
The skill doesn't guarantee that generated code is production-ready. Review the coding agent's 
plan, package choices, security boundaries, commands, and generated changes before approval.

The skill is a public, installable, Microsoft-maintained consumer skill. Its skill metadata version is
0.1.
Use the @main ref until a tagged release includes the skill.
Preview skill content before installation and review updates before trusting new scripts or 
instructions.
For the source and focused references, see:
Builder skill source
Agent Framework skill catalog 
Builder skill pull request

Go deeper:
.NET Agent Framework samples
Agent Skills loaded at runtime
Agent Harness
Hosting Agent Framework applications
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

Versioning and trust

Next steps
Create your first agent


Step 1: Your First Agent
Create an agent and get a response — in just a few lines of code.

.NET CLI

Create the agent:

C#

Run it:

C#

Or stream the response:

dotnet add package Microsoft.Agents.AI.Foundry --prerelease

using System;
using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("Set AZURE_OPENAI_ENDPOINT");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(
        model: deploymentName,
        instructions: "You are a friendly assistant. Keep your answers brief.", 
        name: "HelloAgent");

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

Console.WriteLine(await agent.RunAsync("What is the largest city in France?"));


C#

Go deeper:
Agents — understand agent architecture 
Providers — see all supported providers
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

await foreach (var update in agent.RunStreamingAsync("Tell me a one-sentence fun 
fact."))
{
    Console.Write(update);
}

 Tip
See here for a full runnable sample application.
Next steps
Step 2: Add Tools


Step 2: Add Tools
Tools let your agent call custom functions — like fetching weather data, querying a database, or 
calling an API.
Before you add tools, review the tool approval security best practices to decide which operations 
need human confirmation.
Define a tool as any method with a [Description] attribute:

C#

Create an agent with the tool:

C#

using System.ComponentModel;
[Description("Get the weather for a given location.")]
static string GetWeather([Description("The location to get the weather for.")] string 
location)
    => $"The weather in {location} is cloudy with a high of 15°C.";

using System;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("Set AZURE_OPENAI_ENDPOINT");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(
        model: deploymentName,
        instructions: "You are a helpful assistant.", 
        tools: [AIFunctionFactory.Create(GetWeather)]);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,


The agent will automatically call your tool when relevant:

C#

Go deeper:
Tools overview — learn about all available tool types 
Function tools — advanced function tool patterns 
Tool approval — human-in-the-loop for tool calls
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/07/2026

ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

Console.WriteLine(await agent.RunAsync("What is the weather like in Amsterdam?"));

 Tip
See here for a full runnable sample application.
Next steps
Step 3: Multi-Turn Conversations


Step 3: Multi-Turn Conversations
Use a session to maintain conversation context so the agent remembers what was said earlier.
Use AgentSession to maintain context across multiple calls:

C#
using System;
using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("Set AZURE_OPENAI_ENDPOINT");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(
        model: deploymentName,
        instructions: "You are a friendly assistant. Keep your answers brief.", 
        name: "ConversationAgent");
// Create a session to maintain conversation history 
AgentSession session = await agent.CreateSessionAsync();
// First turn
Console.WriteLine(await agent.RunAsync("My name is Alice and I love hiking.", 
session));
// Second turn — the agent remembers the user's name and hobby 
Console.WriteLine(await agent.RunAsync("What do you remember about me?", session));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

 Tip


Go deeper:
Multi-turn conversations — advanced conversation patterns 
Middleware — intercept and modify agent interactions
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/07/2026

See here for a full runnable sample application.
Next steps
Step 4: Memory & Persistence


Step 4: Memory & Persistence
Add context to your agent so it can remember user preferences, past interactions, or external 
knowledge.
By default, agents will store chat history in an InMemoryChatHistoryProvider or in the underlying 
AI service, depending on what the underlying service requires.
The following agent uses OpenAI Chat Completion, which neither supports nor requires in-service 
chat history storage so therefore automatically creates and uses an InMemoryChatHistoryProvider.

C#

To use a custom ChatHistoryProvider you can pass one to the agent options:

C#

using System;
using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("Set AZURE_OPENAI_ENDPOINT");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(
        model: deploymentName,
        instructions: "You are a friendly assistant. Keep your answers brief.", 
        name: "MemoryAgent");

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

using System;
using Azure.AI.Projects; 
using Azure.Identity;


Use a session to share context across runs:

C#

Go deeper:
Persistent storage — store conversations in databases 
Chat history — manage chat history and memory
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

using Microsoft.Agents.AI;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("Set AZURE_OPENAI_ENDPOINT");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(model: deploymentName, options: new ChatClientAgentOptions() 
    {
        ChatOptions = new() { Instructions = "You are a helpful assistant." }, 
        ChatHistoryProvider = new CustomChatHistoryProvider()
    });

AgentSession session = await agent.CreateSessionAsync();
Console.WriteLine(await agent.RunAsync("Hello! What's the square root of 9?", 
session));
Console.WriteLine(await agent.RunAsync("My name is Alice", session)); 
Console.WriteLine(await agent.RunAsync("What is my name?", session));

 Tip
See here for a full runnable sample application.
Next steps
Step 5: Workflows


Step 5: Workflows
Workflows let you chain multiple steps together — each step processes data and passes it to the 
next.
Define workflow steps (executors):

C#

Build and run the workflow:

C#

using Microsoft.Agents.AI.Workflows;
// Step 1: Convert text to uppercase
Func<string, string> uppercaseFunc = s => s.ToUpperInvariant(); 
var uppercase = uppercaseFunc.BindAsExecutor("UppercaseExecutor");
// Step 2: Reverse the string and yield output
class ReverseTextExecutor() : Executor<string, string>("ReverseTextExecutor")
{
    public override ValueTask<string> HandleAsync(string message, IWorkflowContext 
context, CancellationToken cancellationToken = default)
    {
        return ValueTask.FromResult(string.Concat(message.Reverse()));
    }
}
ReverseTextExecutor reverse = new();

WorkflowBuilder builder = new(uppercase); 
builder.AddEdge(uppercase, reverse).WithOutputFrom(reverse); 
var workflow = builder.Build();
await using Run run = await InProcessExecution.RunAsync(workflow, "Hello, World!"); 
foreach (WorkflowEvent evt in run.NewEvents)
{
    if (evt is ExecutorCompletedEvent executorComplete) 
    {
        Console.WriteLine($"{executorComplete.ExecutorId}: {executorComplete.Data}"); 
    }
}

 Tip


Go deeper:
Workflows — understand workflow architecture 
Sequential workflows — linear step-by-step patterns 
Agents in workflows — using agents as workflow steps
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/07/2026

See here for a full runnable sample application.
Next steps
Step 6: Agent Harness


Step 6: Agent Harness
A harness wraps a chat client with the scaffolding an agent needs to work through long, multi-
step tasks — planning / execution modes, a todo list to plan against, context compaction, file 
memory, file access, and don't-ask-again tool approval. Instead of assembling those pieces 
yourself, you create a harness agent and get them out of the box.
Create a harness agent from any IChatClient with the AsHarnessAgent extension method. 
Because a harness works through tasks interactively over many steps, you typically drive it from a 
conversation loop: keep an AgentSession so the harness state (plan, todos, and history) persists 
across turns, read the user's next instruction, and stream the agent's output as it's produced.

C#
using System;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
// chatClient is any IChatClient implementation (Foundry, Azure OpenAI, OpenAI, 
Anthropic, ...).
AIAgent agent = chatClient.AsHarnessAgent();
// A session carries the harness state (plan, todos, history) across turns. 
AgentSession session = await agent.CreateSessionAsync();
Console.WriteLine("Harness agent ready. Type 'exit' to quit."); 
while (true)
{
    Console.Write("> ");
    string? input = Console.ReadLine();
    if (string.IsNullOrWhiteSpace(input) || input.Equals("exit", 
StringComparison.OrdinalIgnoreCase))
    {
        break;
    }
    // Stream this turn's output as the harness plans and works through the request. 
    await foreach (var update in agent.RunStreamingAsync(input, session))
    {
        Console.Write(update);
    }
    Console.WriteLine();
}


The harness handles planning, todo tracking, and history persistence for you across the whole 
conversation. For a full-featured console — with tool-approval prompts, todo/mode rendering, 
and slash commands — see the sample terminal UX.

Go deeper:
Agent Harnesses — compaction, looping, shell, and the sample terminal UX 
Agent Skills — progressively load skills from the file system
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

 Tip
See the .NET harness samples for full runnable applications.
Next steps
Step 7: Host Your Agent


Step 7: Host Your Agent
For a comparison of Microsoft-managed Foundry Hosted Agents, self-hosting, and durable 
execution with the Durable Extension, see Hosting Agent Framework applications.

The Agent Framework provides hosting libraries that enable you to integrate AI agents into 
ASP.NET Core applications. These libraries simplify registering, configuring, and exposing agents 
through various protocols.
As described in Agents, AIAgent is the fundamental agent abstraction in Agent Framework. It 
defines an "LLM wrapper" that processes user inputs, makes decisions, calls tools, and performs 
additional work to execute actions and generate responses. Exposing AI agents from your 
ASP.NET Core application is not trivial. The hosting libraries solve this by registering AI agents in
a dependency injection container, allowing you to resolve and use them in your application 
services. They also enable you to manage agent dependencies, such as tools and session storage, 
from the same container. Agents can be hosted alongside your application infrastructure, 
independent of the protocols they use. Similarly, workflows can be hosted and leverage your 
application's common infrastructure.

The Microsoft.Agents.AI.Hosting library is the foundation for hosting AI agents in ASP.NET Core. 
It provides extensions for IHostApplicationBuilder to register and configure AI agents and 
workflows. In ASP.NET Core, IHostApplicationBuilder is the fundamental type that represents
the builder for hosted applications and services, managing configuration, logging, lifetime, and 
more.
Before configuring agents or workflows, register an IChatClient in the dependency injection 
container. In the examples below, it is registered as a keyed singleton under the name chat-
model:

C#

Hosting in ASP.NET Core

Core Hosting Library

// endpoint is your Microsoft Foundry project endpoint 
// deploymentName is 'gpt-4o-mini' for example
IChatClient chatClient = new AIProjectClient(


Register an AI agent with dependency injection:

C#

The AddAIAgent() method returns an IHostedAgentBuilder, which provides extension methods 
for configuring the agent. For example, you can add tools to the agent:

C#

You can also configure the session store (storage for conversation data):

C#

        new Uri(endpoint),
        new DefaultAzureCredential()) 
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName);
builder.Services.AddSingleton(chatClient);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

AddAIAgent

var pirateAgent = builder.AddAIAgent(
    "pirate",
    instructions: "You are a pirate. Speak like a pirate", 
    description: "An agent that speaks like a pirate.", 
    chatClientServiceKey: "chat-model");

var pirateAgent = builder.AddAIAgent("pirate", instructions: "You are a pirate. Speak 
like a pirate")
    .WithAITool(new MyTool()); // MyTool is a custom type derived from AITool

var pirateAgent = builder.AddAIAgent("pirate", instructions: "You are a pirate. Speak 
like a pirate")
    .WithInMemorySessionStore();
AddWorkflow


Register workflows that coordinate multiple agents. A workflow is essentially a "graph" where 
each node is an AIAgent, and the agents communicate with each other.
In this example, two agents work sequentially. The user input is first sent to agent-1, which 
produces a response and sends it to agent-2. The workflow then outputs the final response. 
There is also a BuildConcurrent method that creates a concurrent agent workflow.

C#

To use protocol integrations (such as A2A or OpenAI) with a workflow, convert it into a 
standalone agent. Currently, workflows do not provide similar integration capabilities on their 
own, so this conversion step is required:

C#

The hosting libraries act as protocol adapters that bridge external communication protocols and 
the Agent Framework's internal AIAgent implementation. When you use a hosting integration 
library, the library retrieves the registered AIAgent from dependency injection, wraps it with 
protocol-specific middleware to translate incoming requests and outgoing responses, and 
invokes the AIAgent to process requests. This architecture keeps your agent implementation 
protocol-agnostic.
For example, using the ASP.NET Core hosting library with the A2A protocol adapter:

C#

builder.AddAIAgent("agent-1", instructions: "you are agent 1!"); 
builder.AddAIAgent("agent-2", instructions: "you are agent 2!");
var workflow = builder.AddWorkflow("my-workflow", (sp, key) =>
{
    var agent1 = sp.GetRequiredKeyedService<AIAgent>("agent-1"); 
    var agent2 = sp.GetRequiredKeyedService<AIAgent>("agent-2"); 
    return AgentWorkflowBuilder.BuildSequential(key, [agent1, agent2]);
});
Expose Workflow as AIAgent

var workflowAsAgent = builder 
    .AddWorkflow("science-workflow", (sp, key) => { ... })
    .AddAsAIAgent();  // Now the workflow can be used as an agent
Implementation Details


Go deeper:
A2A agent service — consume remote A2A agents
A2A hosting — expose Agent Framework agents through A2A
Durable Extension — durable C# and Python agent and workflow hosting
AG-UI Protocol — web-based agent UIs
Hosting overview — choose Foundry Hosted Agents, self-hosting, or durable hosting 
Foundry Hosted Agents — deploy Agent Framework agents to managed hosting 
Foundry Hosted Agents sample (Python) — run the basic Responses sample

Agents 
Workflows
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

// Register the agent
var pirateAgent = builder.AddAIAgent("pirate",
    instructions: "You are a pirate. Speak like a pirate", 
    description: "An agent that speaks like a pirate.");
// Expose via a protocol (e.g. A2A) 
builder.Services.AddA2AServer();
var app = builder.Build(); 
app.MapA2AServer();
app.Run();
Next steps
Agents

See also


Agent Framework concepts
Agent Framework is built around a couple of foundational concepts, Agents and building on that: 
Workflows and Harness Agents.
These pages go into the underlying concepts and link you to relevant pages describing certain 
capabilities. Use them to build the mental model behind the feature-oriented Agent Capabilities 
and Workflow Capabilities guides.

Concept 
area

What it explains

Agents Agent types, runtime execution, sessions, conversations, middleware, and safety. 
Workflows Workflow APIs, graph primitives, execution, state, and advanced composition. 
Agent
Harness

How an opinionated harness assembles agents, providers, middleware, tools, loops, and 
operational capabilities.

Last updated on 08/25/2026

ﾉ Expand table

Next steps
Learn about agents


Agent concepts
An Agent Framework agent combines an agent abstraction, a model or remote-agent 
connection, instructions, tools, middleware, context providers, and session state behind a 
consistent run interface.

Running agents explains regular and streaming runs, run options, responses, messages, and 
content.
Agent pipeline explains how middleware, context providers, model invocation, and tools 
participate in a run.
Runtime model routing explains when a conversation can switch models or inference 
providers without losing context.

Custom agents explains the common agent interface and when to implement an agent 
directly.
Model providers connect application-owned agents to inference services.
Agent services connect to managed or protocol-backed remote agents.

Chat-client agents are application-owned agents backed by a model inference client. They 
support function tools, multi-turn conversations, provider-hosted tools where available, 
structured outputs, streaming, middleware, and local or service-managed conversation history.
Any inference client that implements Microsoft.Extensions.AI.IChatClient can back a
ChatClientAgent:

C#

Runtime and execution

Agent types

Chat-client agents

using Microsoft.Agents.AI;
AIAgent agent = new ChatClientAgent(
    chatClient,
    instructions: "You are a helpful assistant.");


All agent implementations share the AIAgent abstraction, so application code and orchestrations 
can work with chat-client agents, custom agents, and remote-agent proxies through one 
interface.
For provider capabilities, conversation-history support, and SDK endpoint selection, see Model 
providers.

Conversation concepts cover sessions, context providers, storage, compaction, and the built-in 
chat-history memory provider.

Middleware concepts cover definition, scope, ordering, shared state, run-time context, 
termination, errors, and result overrides.

Agent safety describes design patterns for constraining agent behavior and reducing operational 
risk. Security enforcement with FIDES remains an Agent Capability.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/01/2026

Conversations and memory

Middleware

Safety

Next steps
Learn how to run agents


Running Agents
The base Agent abstraction exposes various options for running the agent. Callers can choose to 
supply zero, one, or many input messages. Callers can also choose between streaming and non-
streaming. Let's dig into the different usage scenarios.

Microsoft Agent Framework supports both streaming and non-streaming methods for running an 
agent.
For non-streaming, use the RunAsync method.

C#

For streaming, use the RunStreamingAsync method.

C#

The base agent abstraction does allow passing an options object for each agent run, however the 
ability to customize a run at the abstraction level is quite limited. Agents can vary significantly 
and therefore there aren't really common customization options.
For cases where the caller knows the type of the agent they are working with, it is possible to 
pass type specific options to allow customizing the run.
For example, here the agent is a ChatClientAgent and it is possible to pass a 
ChatClientAgentRunOptions object that inherits from AgentRunOptions. This allows the caller to
provide custom ChatOptions that are merged with any agent level options before being passed 
to the IChatClient that the ChatClientAgent is built on.

Streaming and non-streaming

Console.WriteLine(await agent.RunAsync("What is the weather like in Amsterdam?"));

await foreach (var update in agent.RunStreamingAsync("What is the weather like in 
Amsterdam?"))
{
    Console.Write(update);
}
Agent run options


C#

Both streaming and non-streaming responses from agents contain all content produced by the 
agent. Content might include data that is not the result (that is, the answer to the user question) 
from the agent. Examples of other data returned include function tool calls, results from function 
tool calls, reasoning text, status updates, and many more.
Since not all content returned is the result, it's important to look for specific content types when 
trying to isolate the result from the other content.
To extract the text result from a response, all TextContent items from all ChatMessages items need 
to be aggregated. To simplify this, a Text property is available on all response types that 
aggregates all TextContent.
For the non-streaming case, everything is returned in one AgentResponse object. AgentResponse 
allows access to the produced messages via the Messages property.

C#

For the streaming case, AgentResponseUpdate objects are streamed as they are produced. Each 
update might contain a part of the result from the agent, and also various other content items. 
Similar to the non-streaming case, it is possible to use the Text property to get the portion of 
the result contained in the update, and drill into the detail via the Contents property.

C#

var chatOptions = new ChatOptions() { Tools = [AIFunctionFactory.Create(GetWeather)] 
};
Console.WriteLine(await agent.RunAsync("What is the weather like in Amsterdam?", 
options: new ChatClientAgentRunOptions(chatOptions)));
Response types

var response = await agent.RunAsync("What is the weather like in Amsterdam?"); 
Console.WriteLine(response.Text);
Console.WriteLine(response.Messages.Count);

await foreach (var update in agent.RunStreamingAsync("What is the weather like in 
Amsterdam?"))
{
    Console.WriteLine(update.Text); 
    Console.WriteLine(update.Contents.Count);
}


Input and output from agents are represented as messages. Messages are subdivided into 
content items.
The Microsoft Agent Framework uses the message and content types provided by the 
Microsoft.Extensions.AI abstractions. Messages are represented by the ChatMessage class and all 
content classes inherit from the base AIContent class.
Various AIContent subclasses exist that are used to represent different types of content. Some 
are provided as part of the base Microsoft.Extensions.AI abstractions, but providers can also add 
their own types, where needed.
Here are some popular types from Microsoft.Extensions.AI:

Type Description
TextContent Textual content that can be both input, for example, from a user or developer, and
output from the agent. Typically contains the text result from an agent.
DataContent Binary content that can be both input and output. Can be used to pass image,
audio or video data to and from the agent (where supported).
UriContent A URL that typically points at hosted content such as an image, audio or video. 
FunctionCallContent A request by an inference service to invoke a function tool. 
FunctionResultContent The result of a function tool invocation.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

Message types

ﾉ Expand table

Next steps
Agent Pipeline


Agent pipeline architecture
Agents in Microsoft Agent Framework use a layered pipeline architecture to process requests. 
Understanding this architecture helps you customize agent behavior by adding middleware, 
context providers, or client-level modifications at the appropriate layer.

User

Agent 
Middleware
(optional) 
.Use()
decorators
Message 
AIContextProvider 
can be used
as middleware

ChatClientAgent

Context Layer

ChatHistoryProvider

AIContextProviders[] 
(memory, RAG, etc.)

IChatClient Pipeline

Client 
Middleware
AIContextProvider 
can be used
as middleware

FunctionInvoking 
ChatClient
(tool calling)

Inner 
ChatClient
Azure OpenAI 
OpenAI
Anthropic 
Foundry 
Ollama 
etc.

LLM

The ChatClientAgent builds a pipeline with three main layers:
1. Agent middleware - Optional decorators that wrap the agent via .Use() for logging,
validation, or transformation
2. Context layer - Manages chat history ( ChatHistoryProvider) and injects additional context
( AIContextProviders)
3. Chat client layer - The IChatClient with optional middleware decorators that handle LLM
communication
When you call RunAsync(), your request flows through each layer in sequence.

Agent middleware intercepts every call to the agent's run method, allowing you to inspect or 
modify inputs and outputs.
Add middleware using the agent builder pattern:

C#

ChatClientAgent Pipeline

Agent middleware layer

var middlewareAgent = originalAgent
    .AsBuilder()


You can also use MessageAIContextProvider as agent middleware to inject additional messages 
into the request. This works with any agent type, not just ChatClientAgent:

C#

This layer wraps the entire agent execution, including context resolution and chat client calls. This 
has benefits, in that these decorators can be used with any type of agent, e.g. A2AAgent or
GitHubCopilotAgent, not just ChatClientAgent. This also means that decorators at this level 
cannot necessarily make assumptions about the agent that it is decorating, meaning that it is
restricted to customizing or affecting common functionality.
For detailed middleware and observability patterns, see Agent Middleware and Observability.

The context layer runs before each LLM call to build the full message history and inject additional 
context.
ChatClientAgent has two distinct provider types:
ChatHistoryProvider (single) - Manages conversation history storage and retrieval 
AIContextProviders (list) - Injects additional context like memories, retrieved documents, or
dynamic instructions

C#

The agent calls each provider's InvokingAsync() method before sending messages to the chat 
client with each provider's output passed as input to the next provider.
For detailed context provider patterns, see Context Providers.

    .Use(runFunc: MyAgentMiddleware, runStreamingFunc: MyStreamingMiddleware) 
    .Build();

var contextAgent = originalAgent
    .AsBuilder()
    .UseAIContextProviders(new MyMessageContextProvider()) 
    .Build();

Context layer

var agent = new ChatClientAgent(chatClient, new ChatClientAgentOptions
{
    ChatHistoryProvider = new InMemoryChatHistoryProvider(), 
    AIContextProviders = [new MyMemoryProvider(), new MyRagProvider()],
});


The chat client layer handles the actual communication with the LLM service.
ChatClientAgent uses an IChatClient instance, which can be decorated with additional 
middleware:

C#

You can also use AIContextProvider as chat client middleware to enrich messages, tools, and 
instructions at the client level. This must be used within the context of a running AIAgent:

C#

By default, ChatClientAgent wraps the provided chat client with function-calling support. Set
UseProvidedChatClientAsIs = true in options to skip this default wrapping.

When you invoke an agent, the request flows through the pipeline:
1. Agent middleware executes (if configured)
2. ChatHistoryProvider loads conversation history into the request message list 
3. AIContextProviders add messages, tools, or instructions to the request
4. IChatClient middleware executes (if decorated)

Chat client layer

var chatClient = new AIProjectClient(endpoint, credential)
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName) 
    .AsBuilder()
    .Use(CustomChatClientMiddleware) 
    .Build();
var agent = new ChatClientAgent(chatClient, instructions: "You are helpful.");

var chatClient = new AIProjectClient(endpoint, credential)
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName) 
    .AsBuilder()
    .UseAIContextProviders(new MyContextProvider()) 
    .Build();
var agent = new ChatClientAgent(chatClient, instructions: "You are helpful.");

Execution flow


5. IChatClient sends the request to the LLM
6. Response flows back through the same layers
7. ChatHistoryProvider and AIContextProviders are notified of new messages

Not all agents use the full ChatClientAgent pipeline. Agents like A2AAgent, GitHubCopilotAgent, 
or CopilotStudioAgent communicate with remote services rather than using a local IChatClient. 
However, they still support agent-level middleware.

User

Agent 
Middleware
(optional)
.Use() 
decorators
Message 
AIContextProvider

Other AIAgent

Examples:
A2AAgent 
GitHubCopilotAgent 
CopilotStudioAgent 
Custom AIAgent
etc.

Remote 
Service
(A2A, API, etc.)

Since these agents derive from AIAgent, you can use the same agent middleware patterns:

C#

Other agent types

// Agent middleware works with any AIAgent 
var a2aAgent = originalA2AAgent
    .AsBuilder()
    .Use(runFunc: LoggingMiddleware) 
    .UseAIContextProviders(new MyMessageContextProvider()) 
    .Build();
// Same pattern works for GitHubCopilotAgent 
var copilotAgent = originalCopilotAgent
    .AsBuilder()
    .Use(runFunc: AuditMiddleware) 
    .Build();

７ Note
You cannot add chat client middleware to these agents because they don't use IChatClient.


Middleware - Add cross-cutting behavior to your agents
Context Providers - Detailed patterns for history and context injection 
Running Agents - How to invoke agents
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

Next steps
Understand runtime model routing 
Related content


Switch models and inference providers 
at runtime
Applications can use models from different inference services for different turns of a 
conversation. For example, an application might change models based on user choice, model 
capabilities, availability, or cost.
Changing the destination for the next request is only one part of routing. The new model also 
needs the prior conversation to continue with the same context. Whether it can receive that 
context depends on where the chat history is stored and who controls it.

Inference services support different approaches to conversation state. Some APIs expect the 
caller to provide the relevant message history with every request. Other APIs store the 
conversation in the inference service and let the caller continue it by passing an identifier.

History model Where the messages are stored What the caller sends 
Caller-managed In application-controlled memory
or durable storage

The relevant message history plus any new 
messages with each request

Inference-service-
managed

In storage controlled by the 
inference service

A service-specific conversation or response 
identifier, plus any new messages.

Some inference services support both approaches through different APIs or options. For example, 
OpenAI responses has the store parameter which you can set to true for inference-service-
managed chat history, and to false for caller-managed.

When the caller manages history, it has access to the messages from earlier turns. A router can 
select another model or inference service, and the caller can send those messages with the next 
request.
The history doesn't have to remain in process memory. It can come from application-owned 
durable storage, as long as the application can load it and send it to the selected service. The

Chat history storage determines portability

ﾉ Expand table

Caller-managed history supports routing


destination must also support the message content and features used earlier in the conversation.

When an inference service manages history, it is the source of truth for the conversation. The 
caller typically retains an opaque identifier instead of the messages themselves.
That identifier refers to state held by the originating service. Access can also depend on the 
account or project, endpoint, and credentials used to create the conversation. A client for another 
service can't use the identifier to retrieve the messages. Another client for the same service might 
also be unable to access the conversation if it uses a different scope.
A service might support changing models within one of its own stored conversations. That 
behavior is specific to the service and isn't portable routing. A general router can't transfer the 
service-side conversation to another provider without first retrieving or reconstructing the 
messages.

Routing scenario History model Result 
Switch between models
from one provider

Caller-
managed

The caller can replay the history to the new model. The new 
model must support the message and content types used in 
earlier turns.

Switch between different 
inference providers

Caller-
managed

The caller can replay the history to the new provider. The new 
provider must accept the roles, content types, tool-call 
messages, and tool-result messages used in earlier turns.

Change models within 
one service-side 
conversation

Inference-
service-
managed

The switch works only if the inference service lets the existing 
conversation continue with the new model. The routing client 
can't enable this behavior.

Switch to a different 
inference service

Inference-
service-
managed

The new service can't access the original service's conversation 
identifier. Retrieve or reconstruct the messages, and start the 
new route with caller-managed history.

For more information about these storage models, see Storage.

Agent Framework can provide the caller-managed history needed for portable routing. In this 
routing pattern, a chat history provider is the source of truth for the conversation. It can store 
messages in the agent session or in application-owned storage.

Inference-service–managed history limits routing

ﾉ Expand table

How Agent Framework implements runtime routing


In Agent Framework, caller-managed history includes local session state and custom chat history 
storage. Inference-service-managed history corresponds to service-managed storage.
For a ChatClientAgent, a routing chat client sits in the chat-client layer of the agent pipeline. The 
agent and its session remain the same while the routing client selects one of several named
IChatClient instances for each request.
A routed request follows this sequence:
1. The chat history provider loads the conversation history.
2. The agent combines the history with the input for the current turn. 
3. The routing client selects the active chat client for the session.
4. The selected client receives the complete request.
5. The chat history provider stores the new messages after the run.
Because the selected client receives the history loaded by the provider, the application can 
change routes without manually rebuilding the conversation.
The .NET SDK provides the experimental RoutePersistingRoutingChatClient. Set the initial route 
with RoutePersistingRoutingChatClientOptions.DefaultRoute, inspect a session's route with
GetActiveRoute, and change it with SetActiveRoute. If you don't set a default route, the client 
uses the first route provided at construction.
More routing clients exist in Microsoft.Extensions.AI that allow further routing strategies.
See the multi-model routing sample for a complete C# implementation.

Agent pipeline architecture

） Important
Every chat client registered as a route must use caller-managed history supplied by a chat 
history provider. The provider can store that history in the session or in application-owned 
storage. Don't register a route that uses inference-service-managed conversation history.
Next steps
Create a custom agent 
Related content


Session 
Storage 
Model providers
）Note: The author created this article with assistance from AI. Learn more

Last updated on 09/01/2026


Custom Agents
Microsoft Agent Framework supports building custom agents by inheriting from the AIAgent 
class and implementing the required methods.
This article shows how to build a simple custom agent that parrots back user input in upper case. 
In most cases building your own agent will involve more complex logic and integration with an AI 
service.

Add the required NuGet packages to your project.

.NET CLI

To create a custom agent you also need a session, which is used to keep track of the state of a 
single conversation, including message history, and any other state the agent needs to maintain.
To make it easy to get started, you can inherit from various base classes that implement common 
session storage mechanisms.
1. InMemoryAgentSession - stores the chat history in memory and can be serialized to JSON. 
2. ServiceIdAgentSession - doesn't store any chat history, but allows you to associate an ID
with the session, under which the chat history can be stored externally.
For this example, you'll use the InMemoryAgentSession as the base class for the custom session.

C#

Getting Started

dotnet add package Microsoft.Agents.AI.Abstractions --prerelease 
Create a Custom Agent
The Agent Session

internal sealed class CustomAgentSession : InMemoryAgentSession
{
    internal CustomAgentSession() : base() { }
    internal CustomAgentSession(JsonElement serializedSessionState, 
JsonSerializerOptions? jsonSerializerOptions = null)


Next, create the agent class itself by inheriting from the AIAgent class.

C#

Sessions are always created via two factory methods on the agent class. This allows for the agent 
to control how sessions are created and deserialized. Agents can therefore attach any additional 
state or behaviors needed to the session when constructed.
Two methods are required to be implemented:

C#

The core logic of the agent is to take any input messages, convert their text to upper case, and 
return them as response messages.
Add the following method to contain this logic. The input messages are cloned, since various 
aspects of the input messages have to be modified to be valid response messages. For example, 
the role has to be changed to Assistant.

C#

        : base(serializedSessionState, jsonSerializerOptions) { }
}
The Agent class

internal sealed class UpperCaseParrotAgent : AIAgent
{
}
Constructing sessions

    protected override ValueTask<AgentSession> 
CreateSessionCoreAsync(CancellationToken cancellationToken = default) 
        => new(new CustomAgentSession());
    protected override ValueTask<AgentSession> DeserializeSessionCoreAsync(JsonElement 
serializedState, JsonSerializerOptions? jsonSerializerOptions = null, 
CancellationToken cancellationToken = default)
        => new(new CustomAgentSession(serializedState, jsonSerializerOptions));
Core agent logic


Finally, you need to implement the two core methods that are used to run the agent: one for 
non-streaming and one for streaming.
For both methods, you need to ensure that a session is provided, and if not, create a new session. 
Messages can be retrieved and passed to the ChatHistoryProvider on the session. If you don't do 
this, the user won't be able to have a multi-turn conversation with the agent and each run will be
a fresh interaction.

C#

    private static IEnumerable<ChatMessage> 
CloneAndToUpperCase(IEnumerable<ChatMessage> messages, string agentName) => 
messages.Select(x =>
        {
            var messageClone = x.Clone();
            messageClone.Role = ChatRole.Assistant; 
            messageClone.MessageId = Guid.NewGuid().ToString(); 
            messageClone.AuthorName = agentName;
            messageClone.Contents = x.Contents.Select(c => c is TextContent tc ? new 
TextContent(tc.Text.ToUpperInvariant())
            {
                AdditionalProperties = tc.AdditionalProperties,
                Annotations = tc.Annotations,
                RawRepresentation = tc.RawRepresentation
            } : c).ToList();
            return messageClone;
        });
Agent run methods

    protected override async Task<AgentResponse> 
RunCoreAsync(IEnumerable<ChatMessage> messages, AgentSession? session = null, 
AgentRunOptions? options = null, CancellationToken cancellationToken = default)
    {
        session ??= await this.CreateSessionAsync(cancellationToken);
        // Get existing messages from the store
        var invokingContext = new ChatHistoryProvider.InvokingContext(messages); 
        var storeMessages = await 
typedSession.ChatHistoryProvider.InvokingAsync(invokingContext, cancellationToken);
        List<ChatMessage> responseMessages = CloneAndToUpperCase(messages, 
this.DisplayName).ToList();
        // Notify the session of the input and output messages.
        var invokedContext = new ChatHistoryProvider.InvokedContext(messages, 
storeMessages)
        {
            ResponseMessages = responseMessages


        };
        await typedSession.ChatHistoryProvider.InvokedAsync(invokedContext, 
cancellationToken);
        return new AgentResponse 
        {
            AgentId = this.Id,
            ResponseId = Guid.NewGuid().ToString(), 
            Messages = responseMessages
        };
    }
    protected override async IAsyncEnumerable<AgentResponseUpdate> 
RunCoreStreamingAsync(IEnumerable<ChatMessage> messages, AgentSession? session = null, 
AgentRunOptions? options = null, [EnumeratorCancellation] CancellationToken 
cancellationToken = default)
    {
        session ??= await this.CreateSessionAsync(cancellationToken);
        // Get existing messages from the store
        var invokingContext = new ChatHistoryProvider.InvokingContext(messages); 
        var storeMessages = await 
typedSession.ChatHistoryProvider.InvokingAsync(invokingContext, cancellationToken);
        List<ChatMessage> responseMessages = CloneAndToUpperCase(messages, 
this.DisplayName).ToList();
        // Notify the session of the input and output messages.
        var invokedContext = new ChatHistoryProvider.InvokedContext(messages, 
storeMessages)
        {
            ResponseMessages = responseMessages
        };
        await typedSession.ChatHistoryProvider.InvokedAsync(invokedContext, 
cancellationToken);
        foreach (var message in responseMessages) 
        {
            yield return new AgentResponseUpdate 
            {
                AgentId = this.Id,
                AuthorName = this.DisplayName,
                Role = ChatRole.Assistant,
                Contents = message.Contents,
                ResponseId = Guid.NewGuid().ToString(),
                MessageId = Guid.NewGuid().ToString()
            };
        }
    }

 Tip


A custom AIAgent has whatever tool surface you decide to give it. If you wrap an existing 
IChatClient and pass tools through, you inherit that client's tool support — see, for example,
the OpenAI, Azure OpenAI, or Microsoft Foundry provider pages for what the underlying clients 
support. If your custom agent does not call a chat client (for example, the echo agent above), 
there are no tools to invoke.

If the AIAgent methods are all implemented correctly, the agent would be a standard AIAgent 
and support standard agent operations.
For more information on how to run and interact with agents, see the Agent getting started 
tutorials.

Last updated on 08/25/2026

See the .NET samples for complete runnable examples.
Tools

Using the Agent

Next steps
Running Agents


Conversations & Memory overview
Use AgentSession to keep conversation context between invocations.
When a session uses service-managed storage, it can contain an opaque service-side session ID. 
OpenAI Responses and Conversations IDs are scoped to the backing API key or project by 
default; if a hosted agent uses the same key or project for multiple end users, store those IDs 
server-side and verify the authenticated user or tenant before resuming. For details, see Session.

Most applications follow the same flow:
1. Create a session ( CreateSessionAsync())
2. Pass that session to each RunAsync(...)
3. Rehydrate from serialized state ( DeserializeSessionAsync(...)) 
4. Continue with a service conversation ID (varies by agent, e.g.
myChatClientAgent.CreateSessionAsync("existing-id"))

C#

Page Focus
Session AgentSession structure and serialization
Context Providers Built-in and custom context/history provider patterns 
Context Compaction Efficiently manage conversation growth

Core usage pattern

// Create and reuse a session
AgentSession session = await agent.CreateSessionAsync();
var first = await agent.RunAsync("My name is Alice.", session); 
var second = await agent.RunAsync("What is my name?", session);
// Persist and restore later
var serialized = agent.SerializeSession(session);
AgentSession resumed = await agent.DeserializeSessionAsync(serialized);
Guide map

ﾉ Expand table


Page Focus
Storage Built-in storage modes and external persistence strategies
Chat History Memory Provider Add chat history to agent context and persist new messages

Last updated on 08/25/2026

Next steps
Session


Session
AgentSession is the conversation state container used across agent runs.

Field Purpose
StateBag Arbitrary state container for this session

The C# AgentSession is an abstract base class. Concrete implementations (created via 
CreateSessionAsync()) may add additional state e.g. an id for remote chat history storage, when
service-managed history is used.

When service-managed history is used, a session can contain a service-issued session identifier. 
For example, OpenAI Responses may use a resp_* response ID as previous_response_id, and the 
OpenAI Conversations API may use a conv_* conversation ID as the conversation.
OpenAI scopes these IDs to the backing API key or project by default. This is usually enough
when that key or project already matches the application boundary, such as a single-user app or
a separate key/project per tenant. The risky hosted pattern is using one backing key or project for 
multiple end users, echoing raw service-side IDs to clients, and accepting those IDs back without 
checking ownership. In hosted or multi-user apps that reuse one backing key or project, do not 
treat service_session_id, previous_response_id, or conversation/ conversation_id as end-user 
authorization boundaries. Store service-side IDs in trusted application storage, map client-visible 
session IDs to those service-side IDs, and verify the authenticated user or tenant before resuming 
a conversation.

C#

What AgentSession contains

ﾉ Expand table

Service session ID scoping

Built-in usage pattern

AgentSession session = await agent.CreateSessionAsync();


Harness Agent uses the same AgentSession lifecycle described above. Reuse one session across 
turns so chat history and session-backed harness features—such as todos, operating mode, file 
memory, tool approvals, and background-task state—remain connected. Serialize the session 
when that state must survive a process restart.
HarnessAgent defaults to InMemoryChatHistoryProvider. Replace it via 
HarnessAgentOptions.ChatHistoryProvider when history must use another store. 
AsHarnessAgent(options) is shorthand for constructing new HarnessAgent(chatClient, options).

C#

The harness persists local chat history after each model call inside a tool-calling loop, not only 
after the outer agent run. Continue passing the same session to preserve that in-loop history and 
the state of the default context providers.

Create a new session from an existing conversation id varies by agent type. Here are some 
examples.
When using ChatClientAgent

C#

When using an A2AAgent

var first = await agent.RunAsync("My name is Alice.", session); 
var second = await agent.RunAsync("What is my name?", session);
Use sessions with Harness Agent

HarnessAgent agent = chatClient.AsHarnessAgent(); 
AgentSession session = await agent.CreateSessionAsync();
await agent.RunAsync("Plan the migration.", session);
await agent.RunAsync("Continue with the next step.", session);
var serialized = await agent.SerializeSessionAsync(session); 
AgentSession resumed = await agent.DeserializeSessionAsync(serialized);

Creating a session from an existing service 
conversation ID

AgentSession session = await chatClientAgent.CreateSessionAsync(conversationId);


C#

C#

In a self-hosted application, an AgentSessionStore can load and save sessions by a continuation 
ID as part of request processing. This is distinct from manually persisting a session and from 
configuring a history provider. See Self-host Agent Framework applications.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

AgentSession session = await a2aAgent.CreateSessionAsync(contextId, taskId); 
Serialization and restoration

var serialized = agent.SerializeSession(session);
AgentSession resumed = await agent.DeserializeSessionAsync(serialized);

） Important
Sessions are agent/service-specific. Reusing a session with a different agent configuration or 
provider can lead to invalid context. If the serialized session contains a service-side session 
ID, restore it only for the application user or tenant that owns that ID.
Next steps
Context Providers


Context Providers
Context providers run around each invocation to add context before execution and process data 
after execution.

Configure providers through constructor options when creating an agent. AIContextProvider is 
the built-in extension point for memory/context enrichment.

C#

The manual patterns above attach only the providers you choose. Harness Agent assembles an 
ordered provider set when it is created. Use each SDK's construction options to disable or replace

７ Note
For a list of pre-built context providers you can use with your agent, see Context provider 
integrations.
Built-in pattern

AIAgent agent = new OpenAIClient("<your_api_key>")
    .GetChatClient(modelName)
    .AsAIAgent(new ChatClientAgentOptions() 
    {
        ChatOptions = new() { Instructions = "You are a helpful assistant." }, 
        AIContextProviders = [
            new MyCustomMemoryProvider()
        ],
    });
AgentSession session = await agent.CreateSessionAsync(); 
Console.WriteLine(await agent.RunAsync("Remember my name is Alice.", session));

 Tip
For a list of pre-built AIContextProvider implementations, see Context provider 
integrations.
Use context providers with Harness Agent


defaults and append additional providers.
HarnessAgent enables TodoProvider, AgentModeProvider, FileMemoryProvider, and 
AgentSkillsProvider by default. It appends providers from 
HarnessAgentOptions.AIContextProviders after those built-ins.

C#

Use DisableTodoProvider, DisableAgentModeProvider, DisableFileMemory, and 
DisableAgentSkillsProvider to remove defaults. Configure mode and skills with
AgentModeProviderOptions and AgentSkillsSource; replace file-memory storage with 
FileMemoryStore. File access is opt-in through FileAccessStore and FileAccessProviderOptions,
and background delegation is opt-in through BackgroundAgents and 
BackgroundAgentsProviderOptions. AsHarnessAgent(options) and new HarnessAgent(chatClient,
options) accept the same HarnessAgentOptions.

Use custom context providers when you need to inject dynamic instructions/messages/tools or 
extract state after runs.
The base class for context providers is Microsoft.Agents.AI.AIContextProvider. Context providers 
participate in the agent pipeline, have the ability to contribute to or override agent input 
messages and can extract information from new messages. AIContextProvider has various virtual 
methods that can be overridden to implement your own custom context provider. See the 
different implementation options below for more information on what to override.

An AIContextProvider instance is attached to an agent and the same instance would be used for 
all sessions. This means that the AIContextProvider should not store any session specific state in 
the provider instance. The AIContextProvider may have a reference to a memory service client in 
a field, but shouldn't have an id for the specific set of memories in a field.

HarnessAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    AIContextProviders = [new MyCustomMemoryProvider()], 
    DisableAgentSkillsProvider = true,
});

Custom context provider

AIContextProvider state


Instead, the AIContextProvider can store any session specific values, like memory ids, messages, 
or anything else that is relevant in the AgentSession itself. The virtual methods on
AIContextProvider are all passed a reference to the current AIAgent and AgentSession.
To enable easily storing typed state in the AgentSession, a utility class is provided:

C#

The simplest AIContextProvider implementation would typically override two methods:
AIContextProvider.ProvideAIContextAsync - Load relevant data and return additional 
instructions, messages or tools.
AIContextProvider.StoreAIContextAsync - Extract any relevant data from new messages 
and store.
Here is an example of a simple AIContextProvider that integrates with a memory service.

C#

// First define a type containing the properties to store in state 
internal class MyCustomState
{
    public string? MemoryId { get; set; }
}
// Create the helper
var sessionStateHelper = new ProviderSessionState<MyCustomState>(
    // stateInitializer is called when there is no state in the session for this 
AIContextProvider yet
    stateInitializer: currentSession => new MyCustomState() { MemoryId = 
Guid.NewGuid().ToString() },
    // The key under which to store state in the session for this provider. Make sure 
it does not clash with the keys of other providers.
    stateKey: this.GetType().Name,
    // An optional jsonSerializerOptions to control the serialization/deserialization 
of the custom state object
    jsonSerializerOptions: myJsonSerializerOptions);
// Using the helper you can read state:
MyCustomState state = sessionStateHelper.GetOrInitializeState(session); 
Console.WriteLine(state.MemoryId);
// And write state: 
sessionStateHelper.SaveState(session, state);
Simple AIContextProvider implementation


internal sealed class SimpleServiceMemoryProvider : AIContextProvider
{
    private readonly ProviderSessionState<State> _sessionState; 
    private readonly ServiceClient _client;
    public SimpleServiceMemoryProvider(ServiceClient client, Func<AgentSession?, 
State>? stateInitializer = null)
        : base(null, null)
    {
        this._sessionState = new ProviderSessionState<State>(
            stateInitializer ?? (_ => new State()), 
            this.GetType().Name);
        this._client = client;
    }
    public override string StateKey => this._sessionState.StateKey;
    protected override ValueTask<AIContext> ProvideAIContextAsync(InvokingContext 
context, CancellationToken cancellationToken = default)
    {
        var state = this._sessionState.GetOrInitializeState(context.Session);
        if (state.MemoriesId == null) 
        {
            // No stored memories yet.
            return new ValueTask<AIContext>(new AIContext()); 
        }
        // Find memories that match the current user input.
        var memories = this._client.LoadMemories(state.MemoriesId, string.Join("\n", 
context.AIContext.Messages?.Select(x => x.Text) ?? []));
        // Return a new message that contains the text from any memories that were 
found.
        return new ValueTask<AIContext>(new AIContext 
        {
            Messages = [new ChatMessage(ChatRole.User, "Here are some memories to help 
answer the user question: " + string.Join("\n", memories.Select(x => x.Text)))]
        });
    }
    protected override async ValueTask StoreAIContextAsync(InvokedContext context, 
CancellationToken cancellationToken = default)
    {
        var state = this._sessionState.GetOrInitializeState(context.Session);
        // Create a memory container in the service for this session 
        // and save the returned id in the session.
        state.MemoriesId ??= this._client.CreateMemoryContainer(); 
        this._sessionState.SaveState(context.Session, state);
        // Use the service to extract memories from the user input and agent response. 
        await this._client.StoreMemoriesAsync(state.MemoriesId, 
context.RequestMessages.Concat(context.ResponseMessages ?? []), cancellationToken);
    }


A more advanced implementation could choose to override the following methods:
AIContextProvider.InvokingCoreAsync - Called before the agent invokes the LLM and 
allows the request message list, tools and instructions to be modified. 
AIContextProvider.InvokedCoreAsync - Called after the agent had invoked the LLM and 
allows access to all request and response messages.
AIContextProvider provides base implementations of InvokingCoreAsync and InvokedCoreAsync.
The InvokingCoreAsync base implementation does the following:
filters the input message list to only messages passed into the agent by the caller. Note that 
this filter can be overridden via the provideInputMessageFilter parameter on the
AIContextProvider constructor.
calls ProvideAIContextAsync with the filtered request messages, existing tools and
instructions.
stamps all messages returned by ProvideAIContextAsync with source information, indicating 
that these messages are coming from this context provider.
merges the messages, tools and instructions returned by ProvideAIContextAsync with the 
existing ones, to produce the input that will be used by the agent. Messages, tools and 
instructions are appended to existing ones.
The InvokedCoreAsync base does the following:
checks if the run failed and if so, returns without doing any further processing.
filters the input message list to only messages passed into the agent by the caller. Note that 
this filter can be overridden via the storeInputMessageFilter parameter on the
AIContextProvider constructor.
passes the filtered request messages and all response messages to StoreAIContextAsync for
storage.
It's possible to override these methods to implement an AIContextProvider, however this 
requires the implementer to implement the base functionality themself as appropriate. Here is an

    public class State 
    {
        public string? MemoriesId { get; set; } 
    }
}
Advanced AIContextProvider implementation


example of such an implementation.

C#
internal sealed class AdvancedServiceMemoryProvider : AIContextProvider
{
    private readonly ProviderSessionState<State> _sessionState; 
    private readonly ServiceClient _client;
    public AdvancedServiceMemoryProvider(ServiceClient client, Func<AgentSession?, 
State>? stateInitializer = null)
        : base(null, null)
    {
        this._sessionState = new ProviderSessionState<State>(
            stateInitializer ?? (_ => new State()), 
            this.GetType().Name);
        this._client = client;
    }
    public override string StateKey => this._sessionState.StateKey;
    protected override async ValueTask<AIContext> InvokingCoreAsync(InvokingContext 
context, CancellationToken cancellationToken = default)
    {
        var state = this._sessionState.GetOrInitializeState(context.Session);
        if (state.MemoriesId == null) 
        {
            // No stored memories yet.
            return new AIContext();
        }
        // We only want to search for memories based on user input, and exclude chat 
history or other AI context provider messages.
        var filteredInputMessages = context.AIContext.Messages?.Where(m => 
m.GetAgentRequestMessageSourceType() == AgentRequestMessageSourceType.External);
        // Find memories that match the current user input.
        var memories = this._client.LoadMemories(state.MemoriesId, string.Join("\n", 
filteredInputMessages?.Select(x => x.Text) ?? []));
        // Create a message for the memories, and stamp it to indicate where it came 
from.
        var memoryMessages =
            [new ChatMessage(ChatRole.User, "Here are some memories to help answer the 
user question: " + string.Join("\n", memories.Select(x => x.Text)))]
            .Select(m => 
m.WithAgentRequestMessageSource(AgentRequestMessageSourceType.AIContextProvider, 
this.GetType().FullName!));
        // Return a new merged AIContext. 
        return new AIContext
        {
            Instructions = context.AIContext.Instructions,


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

            Messages = context.AIContext.Messages.Concat(memoryMessages), 
            Tools = context.AIContext.Tools
        };
    }
    protected override async ValueTask InvokedCoreAsync(InvokedContext context, 
CancellationToken cancellationToken = default)
    {
        if (context.InvokeException is not null)
        {
            return;
        }
        var state = this._sessionState.GetOrInitializeState(context.Session); 
        // Create a memory container in the service for this session
        // and save the returned id in the session.
        state.MemoriesId ??= this._client.CreateMemoryContainer(); 
        this._sessionState.SaveState(context.Session, state);
        // We only want to store memories based on user input and agent output, and 
exclude messages from chat history or other AI context providers to avoid feedback 
loops.
        var filteredRequestMessages = context.RequestMessages.Where(m => 
m.GetAgentRequestMessageSourceType() == AgentRequestMessageSourceType.External);
        // Use the service to extract memories from the user input and agent response. 
        await this._client.StoreMemoriesAsync(state.MemoriesId, 
filteredRequestMessages.Concat(context.ResponseMessages ?? []), cancellationToken);
    }
    public class State 
    {
        public string? MemoriesId { get; set; } 
    }
}
Next steps
Browse context provider integrations


Storage
Storage controls where conversation history lives, how much history is loaded, and how reliably 
sessions can be resumed.

Agent Framework supports two regular storage modes:

Mode What is stored Typical usage
Local session 
state

Full chat history in AgentSession.state (for example 
via InMemoryHistoryProvider)

Services that don't require 
server-side conversation 
persistence

Service-
managed 
storage

Conversation state in the service; 
AgentSession.service_session_id points to it

Services with native persistent 
conversation support

When a provider doesn't require server-side chat history, Agent Framework keeps history locally 
in the session and sends relevant messages on each run.

C#

Built-in storage modes

ﾉ Expand table

In-memory chat history storage

AIAgent agent = new OpenAIClient("<your_api_key>")
    .GetChatClient(modelName)
    .AsAIAgent(instructions: "You are a helpful assistant.", name: "Assistant");
AgentSession session = await agent.CreateSessionAsync();
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate.", session));
// When in-memory chat history storage is used, it's possible to access the chat 
history
// that is stored in the session via the provider attached to the agent.
var provider = agent.GetService<InMemoryChatHistoryProvider>(); 
List<ChatMessage>? messages = provider?.GetMessages(session);
Reducing in-memory history size


If history grows too large for model limits, apply a reducer.

C#

When the service manages conversation history, the session stores a remote conversation 
identifier.
For OpenAI Responses and Conversations, service-side IDs such as resp_* and conv_* are 
opaque and scoped to the backing API key or project by default. This is usually sufficient when 
that key or project is already scoped to one application, user, or tenant. If you host an agent for 
multiple end users with the same backing key or project, keep those IDs in trusted server-side 
storage, map them from your own session IDs, and verify ownership before resuming a 
conversation.

C#

AIAgent agent = new OpenAIClient("<your_api_key>")
    .GetChatClient(modelName) 
    .AsAIAgent(new ChatClientAgentOptions 
    {
        Name = "Assistant",
        ChatOptions = new() { Instructions = "You are a helpful assistant." }, 
        ChatHistoryProvider = new InMemoryChatHistoryProvider(new 
InMemoryChatHistoryProviderOptions
        {
            ChatReducer = new MessageCountingChatReducer(20) 
        })
    });

７ Note
Reducer configuration applies to in-memory history providers. For service-managed history, 
reduction behavior is provider/service specific.
Service-managed storage

AIAgent agent = new OpenAIClient("<your_api_key>")
    .GetOpenAIResponseClient(modelName)
    .AsAIAgent(instructions: "You are a helpful assistant.", name: "Assistant");
AgentSession session = await agent.CreateSessionAsync();
Console.WriteLine(await agent.RunAsync("Tell me a joke about a pirate.", session));
// In this case, since we know we are working with a ChatClientAgent, we can cast
// the AgentSession to a ChatClientAgentSession to retrieve the remote conversation


Tool-calling runs can make multiple model calls before a single agent.run() completes. By 
default, local history providers persist once after the full run. If you want local history to mirror 
service-managed conversations more closely, set
require_per_service_call_history_persistence=True so history providers run around each model 
call instead.

For database/Redis/blob-backed history, implement a custom history provider.
Key guidance:
Store messages under a session-scoped key.
Keep returned history within model context limits. 
Persist provider-specific identifiers in the session state.
The base class for history providers is Microsoft.Agents.AI.ChatHistoryProvider. History 
providers participate in the agent pipeline, have the ability to contribute to or override agent 
input messages and can store new messages. ChatHistoryProvider has various virtual methods 
that can be overridden to implement your own custom history provider. See the different 
implementation options below for more information on what to override.

A ChatHistoryProvider instance is attached to an agent and the same instance would be used for 
all sessions. This means that the ChatHistoryProvider should not store any session specific state 
in the provider instance. The ChatHistoryProvider may have a reference to a database client in a 
field, but shouldn't have a database key for the chat history in a field.
Instead, the ChatHistoryProvider can store any session specific values, like database keys, 
messages, or anything else that is relevant in the AgentSession itself. The virtual methods on
ChatHistoryProvider are all passed a reference to the current AIAgent and AgentSession.
To enable easily storing typed state in the AgentSession, a utility class is provided:

// identifier.
ChatClientAgentSession typedSession = (ChatClientAgentSession)session; 
Console.WriteLine(typedSession.ConversationId);
Per-service-call local history persistence

Third-party/Custom storage pattern

ChatHistoryProvider state


C#

The simplest ChatHistoryProvider implementation would typically override two methods:
ChatHistoryProvider.ProvideChatHistoryAsync - Load relevant chat history and return the 
loaded messages.
ChatHistoryProvider.StoreChatHistoryAsync - Store request and response messages, all of 
which should be new.
Here is an example of a simple ChatHistoryProvider that stores the chat history directly in the 
session state.

C#

// First define a type containing the properties to store in state 
internal class MyCustomState
{
    public string? DbKey { get; set; }
}
// Create the helper
var sessionStateHelper = new ProviderSessionState<MyCustomState>(
    // stateInitializer is called when there is no state in the session for this 
ChatHistoryProvider yet
    stateInitializer: currentSession => new MyCustomState() { DbKey = 
Guid.NewGuid().ToString() },
    // The key under which to store state in the session for this provider. Make sure 
it does not clash with the keys of other providers.
    stateKey: this.GetType().Name,
    // An optional jsonSerializerOptions to control the serialization/deserialization 
of the custom state object
    jsonSerializerOptions: myJsonSerializerOptions);
// Using the helper you can read state:
MyCustomState state = sessionStateHelper.GetOrInitializeState(session); 
Console.WriteLine(state.DbKey);
// And write state: 
sessionStateHelper.SaveState(session, state);
Simple ChatHistoryProvider implementation

public sealed class SimpleInMemoryChatHistoryProvider : ChatHistoryProvider
{
    private readonly ProviderSessionState<State> _sessionState;
    public SimpleInMemoryChatHistoryProvider( 
        Func<AgentSession?, State>? stateInitializer = null,
        string? stateKey = null) 
    {


A more advanced implementation could choose to override the following methods:
ChatHistoryProvider.InvokingCoreAsync - Called before the agent invokes the LLM and 
allows the request message list to be modified.
ChatHistoryProvider.InvokedCoreAsync - Called after the agent had invoked the LLM and 
allows access to all request and response messages.
ChatHistoryProvider provides base implementations of InvokingCoreAsync and 
InvokedCoreAsync.
The InvokingCoreAsync base implementation does the following:

        this._sessionState = new ProviderSessionState<State>(
            stateInitializer ?? (_ => new State()), 
            stateKey ?? this.GetType().Name);
    }
    public override string StateKey => this._sessionState.StateKey;
    protected override ValueTask<IEnumerable<ChatMessage>> 
ProvideChatHistoryAsync(InvokingContext context, CancellationToken cancellationToken = 
default) =>
        // return all messages in the session state
        new(this._sessionState.GetOrInitializeState(context.Session).Messages);
    protected override ValueTask StoreChatHistoryAsync(InvokedContext context, 
CancellationToken cancellationToken = default)
    {
        var state = this._sessionState.GetOrInitializeState(context.Session);
        // Add both request and response messages to the session state.
        var allNewMessages = context.RequestMessages.Concat(context.ResponseMessages 
?? []);
        state.Messages.AddRange(allNewMessages);
        this._sessionState.SaveState(context.Session, state);
        return default;
    }
    public sealed class State 
    {
        [JsonPropertyName("messages")]
        public List<ChatMessage> Messages { get; set; } = [];
    }
}
Advanced ChatHistoryProvider implementation


calls ProvideChatHistoryAsync to get the messages that should be used as chat history for 
the run
runs an optional filter Func provideOutputMessageFilter on messages returned by
ProvideChatHistoryAsync. This filter Func can be supplied via the ChatHistoryProvider 
constructor.
merges the filtered messages returned by ProvideChatHistoryAsync with the messages 
passed into the agent by the caller, to produce the agent request messages. Chat history is 
prepended to agent input messages.
stamps all filtered messages returned by ProvideChatHistoryAsync with source information, 
indicating that these messages are coming from chat history.
The InvokedCoreAsync base does the following:
checks if the run failed and if so, returns without doing any further processing. 
filters the agent request messages to exclude messages that were produced by a
ChatHistoryProvider, since we want to only store new messages and not those that were 
produced by the ChatHistoryProvider in the first place. Note that this filter can be 
overridden via the storeInputMessageFilter parameter on the ChatHistoryProvider 
constructor.
passes the filtered request messages and all response messages to StoreChatHistoryAsync 
for storage.
It's possible to override these methods to implement an ChatHistoryProvider, however this 
requires the implementer to implement the base functionality themself as appropriate. Here is an 
example of such an implementation.

C#
public sealed class AdvancedInMemoryChatHistoryProvider : ChatHistoryProvider
{
    private readonly ProviderSessionState<State> _sessionState;
    public AdvancedInMemoryChatHistoryProvider( 
        Func<AgentSession?, State>? stateInitializer = null,
        string? stateKey = null) 
    {
        this._sessionState = new ProviderSessionState<State>(
            stateInitializer ?? (_ => new State()), 
            stateKey ?? this.GetType().Name);
    }
    public override string StateKey => this._sessionState.StateKey;
    protected override ValueTask<IEnumerable<ChatMessage>> 


InvokingCoreAsync(InvokingContext context, CancellationToken cancellationToken = 
default)
    {
        // Retrieve the chat history from the session state.
        var chatHistory = 
this._sessionState.GetOrInitializeState(context.Session).Messages;
        // Stamp the messages with this class as the source, so that they can be 
filtered out later if needed when storing the agent input/output.
        var stampedChatHistory = chatHistory.Select(message => 
message.WithAgentRequestMessageSource(AgentRequestMessageSourceType.ChatHistory, 
this.GetType().FullName!));
        // Merge the original input with the chat history to produce a combined agent 
input.
        return new(stampedChatHistory.Concat(context.RequestMessages)); 
    }
    protected override ValueTask InvokedCoreAsync(InvokedContext context, 
CancellationToken cancellationToken = default)
    {
        if (context.InvokeException is not null)
        {
            return default;
        }
        // Since we are receiving all messages that were contributed earlier, 
including those from chat history, we need to filter out the messages that came from 
chat history
        // so that we don't store message we already have in storage.
        var filteredRequestMessages = context.RequestMessages.Where(m => 
m.GetAgentRequestMessageSourceType() != AgentRequestMessageSourceType.ChatHistory);
        var state = this._sessionState.GetOrInitializeState(context.Session);
        // Add both request and response messages to the state.
        var allNewMessages = filteredRequestMessages.Concat(context.ResponseMessages 
?? []);
        state.Messages.AddRange(allNewMessages);
        this._sessionState.SaveState(context.Session, state);
        return default;
    }
    public sealed class State 
    {
        [JsonPropertyName("messages")]
        public List<ChatMessage> Messages { get; set; } = [];
    }
}
Persisting sessions across restarts


Persist the full session object, not only message text.

C#

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

JsonElement serialized = agent.SerializeSession(session);
// Store serialized payload in durable storage.
AgentSession resumed = await agent.DeserializeSessionAsync(serialized);

） Important
Treat AgentSession as an opaque state object and restore it with the same agent/provider 
configuration that created it. Store serialized sessions and any service-side session IDs as 
trusted application state. In hosted or multi-tenant apps, bind each stored session to the 
authenticated user or tenant before allowing it to resume.
Next steps
Compaction


Compaction
As conversations grow, the token count of the chat history can exceed model context windows or 
drive up costs. Compaction strategies reduce the size of conversation history while preserving 
important context, so agents can continue functioning over long-running interactions.

Every call to an LLM includes the full conversation history. Without compaction:
Token limits — Conversations eventually exceed the model's context window, causing 
errors.
Cost — Larger prompts consume more tokens, increasing API costs.
Latency — More input tokens means slower response times.
Compaction solves these problems by selectively removing, collapsing, or summarizing older 
portions of the conversation.

Compaction applies only to agents that manage their own conversation history in memory. 
Agents that rely on service-managed context or conversation state do not benefit from 
compaction because the service already handles context management. Examples of service-
managed agents include:
Foundry Agents — context is managed server-side by the Microsoft Foundry service. 
Responses API with store enabled (the default) — conversation state is stored and 
managed by the OpenAI service.
Copilot Studio agents — conversation context is maintained by the Copilot Studio service.

） Important
The compaction framework is currently experimental. To use it, you will need to add #pragma 
warning disable MAAI001.
Why compaction matters

Core concepts
Applicability: In-memory history agents only


For these agent types, configuring a compaction strategy has no effect. Compaction is only 
relevant when the agent maintains its own in-memory message list and passes the full history to 
the model on each call.
Compaction operates on a MessageIndex — a structured view of the flat message list that groups 
messages into atomic units called MessageGroup instances. Each group tracks its message count, 
byte count, and estimated token count.

A MessageGroup represents logically related messages that must be kept or removed together. 
For example, an assistant message containing tool calls and its corresponding tool result 
messages form an atomic group — removing one without the other would cause LLM API errors.
Each group has a MessageGroupKind:

Kind Description
System One or more system messages. Always preserved during compaction.
User A single user message that starts a new turn.
AssistantText A plain assistant text response (no tool calls).
ToolCall An assistant message with tool calls and the corresponding tool result messages, treated as
an atomic unit.
Summary A condensed message produced by summarization compaction.

A CompactionTrigger is a delegate that evaluates whether compaction should proceed based on 
current MessageIndex metrics:

C#

The CompactionTriggers class provides common factory methods:

Message groups

ﾉ Expand table

Triggers

public delegate bool CompactionTrigger(MessageIndex index);

ﾉ Expand table


Trigger Fires when
CompactionTriggers.Always Every time (unconditionally).
CompactionTriggers.Never Never (disables compaction).
CompactionTriggers.TokensExceed(maxTokens) Included token count exceeds the threshold.
CompactionTriggers.MessagesExceed(maxMessages) Included message count exceeds the threshold. 
CompactionTriggers.TurnsExceed(maxTurns) Included user turn count exceeds the threshold.
CompactionTriggers.GroupsExceed(maxGroups) Included group count exceeds the threshold.
CompactionTriggers.HasToolCalls() At least one non-excluded tool call group exists.

Combine triggers with CompactionTriggers.All(...) (logical AND) or
CompactionTriggers.Any(...) (logical OR):

C#

Every strategy has two predicates:
Trigger — Controls when compaction begins. If the trigger returns false, the strategy is 
skipped entirely.
Target — Controls when compaction stops. Strategies incrementally exclude groups and re-
evaluate the target after each step, stopping as soon as the target returns true.
When no target is specified, it defaults to the inverse of the trigger — compaction stops as soon 
as the trigger condition would no longer fire.

All strategies inherit from the abstract CompactionStrategy base class. Each strategy preserves 
system messages and respects a MinimumPreserved floor that protects the most-recent non-
system groups from removal.

// Compact only when there are tool calls AND tokens exceed 2000 
CompactionTrigger trigger = CompactionTriggers.All(
    CompactionTriggers.HasToolCalls(), 
    CompactionTriggers.TokensExceed(2000));
Trigger vs. target

Compaction strategies

TruncationCompactionStrategy


The most straightforward approach: removes the oldest non-system message groups until the 
target condition is met.
Respects atomic group boundaries (tool call and result messages are removed together). 
Best for hard token-budget backstops.
MinimumPreserved defaults to 32.

C#

Removes older conversation content to keep only the most recent window of exchanges, 
respecting logical conversation units rather than arbitrary message counts. System messages are 
preserved throughout.
Best for bounding conversation length predictably.
Removes the oldest user turns and their associated response groups, operating on logical turn 
boundaries rather than individual groups.
A turn starts with a user message and includes all subsequent assistant and tool-call groups 
until the next user message.
MinimumPreserved defaults to 1 (preserves at least the most recent non-system group).

C#

Collapses older tool-call groups into compact summary messages, preserving a readable trace 
without the full message overhead.
Does not touch user messages or plain assistant responses.
Best as a first-pass strategy to reclaim space from verbose tool results.

// Drop oldest groups when tokens exceed 32K, keeping at least 10 recent groups 
TruncationCompactionStrategy truncation = new(
    trigger: CompactionTriggers.TokensExceed(0x8000), 
    minimumPreserved: 10);
SlidingWindowCompactionStrategy

// Keep only the last 4 user turns 
SlidingWindowCompactionStrategy slidingWindow = new(
    trigger: CompactionTriggers.TurnsExceed(4));
ToolResultCompactionStrategy


Replaces multi-message tool call groups (assistant call + tool results) with a short summary 
like [Tool calls: get_weather, search_docs].
MinimumPreserved defaults to 2, ensuring the current turn's tool interactions remain visible.

C#

Uses an LLM to summarize older portions of the conversation, replacing them with a single 
summary message.
A default prompt preserves key facts, decisions, user preferences, and tool call outcomes. 
Requires a separate LLM client for summarization — a smaller, faster model is 
recommended.
Best for preserving conversational context while significantly reducing token count. 
You can provide a custom summarization prompt.
Protects system messages and the most recent MinimumPreserved non-system groups 
(default: 4).
Sends the older messages to a separate IChatClient with a summarization prompt, then 
inserts the summary as a MessageGroupKind.Summary group.

C#

You can provide a custom summarization prompt:

C#

// Collapse old tool results when tokens exceed 512 
ToolResultCompactionStrategy toolCompaction = new(
    trigger: CompactionTriggers.TokensExceed(0x200));
SummarizationCompactionStrategy

// Summarize older messages when tokens exceed 1280, keeping the last 4 groups 
SummarizationCompactionStrategy summarization = new(
    chatClient: summarizerChatClient,
    trigger: CompactionTriggers.TokensExceed(0x500), 
    minimumPreserved: 4);

SummarizationCompactionStrategy summarization = new(
    chatClient: summarizerChatClient,
    trigger: CompactionTriggers.TokensExceed(0x500),
    summarizationPrompt: "Summarize the key decisions and user preferences only.");


Composes multiple strategies into a sequential pipeline. Each strategy operates on the result of 
the previous one, enabling layered compaction from gentle to aggressive.
The pipeline's own trigger is CompactionTriggers.Always — each child strategy evaluates its 
own trigger independently.
Strategies execute in order, so put the gentlest strategies first.

C#

This pipeline:
1. Collapses old tool results (gentle).
2. Summarizes older conversation spans (moderate).
3. Keeps only the last 4 user turns (aggressive).
4. Drops oldest groups if still over budget (emergency backstop).

Wrap a compaction strategy in a CompactionProvider and register it as an AIContextProvider. 
Pass either a single strategy or a PipelineCompactionStrategy to the constructor.

Register the provider on the ChatClientBuilder using UseAIContextProviders. The provider runs 
inside the tool-calling loop, compacting messages before each LLM call.

C#

PipelineCompactionStrategy

PipelineCompactionStrategy pipeline = new(
    new ToolResultCompactionStrategy(CompactionTriggers.TokensExceed(0x200)),
    new SummarizationCompactionStrategy(summarizerChatClient, 
CompactionTriggers.TokensExceed(0x500)),
    new SlidingWindowCompactionStrategy(CompactionTriggers.TurnsExceed(4)),
    new TruncationCompactionStrategy(CompactionTriggers.TokensExceed(0x8000)));

Using compaction with an agent

Registering with the builder API

IChatClient agentChatClient = 
openAIClient.GetChatClient(deploymentName).AsIChatClient(); 
IChatClient summarizerChatClient = 
openAIClient.GetChatClient(deploymentName).AsIChatClient();
PipelineCompactionStrategy compactionPipeline =
    new(


If only one strategy is needed, pass it directly to CompactionProvider without wrapping it in a
PipelineCompactionStrategy:

C#

The provider can also be specified directly on ChatClientAgentOptions.AIContextProviders:

C#

        new ToolResultCompactionStrategy(CompactionTriggers.TokensExceed(0x200)), 
        new SummarizationCompactionStrategy(summarizerChatClient, 
CompactionTriggers.TokensExceed(0x500)),
        new SlidingWindowCompactionStrategy(CompactionTriggers.TurnsExceed(4)),
        new TruncationCompactionStrategy(CompactionTriggers.TokensExceed(0x8000)));
AIAgent agent = 
    agentChatClient
        .AsBuilder()
        .UseAIContextProviders(new CompactionProvider(compactionPipeline)) 
        .BuildAIAgent(
            new ChatClientAgentOptions
            {
                Name = "ShoppingAssistant",
                ChatOptions = new()
                {
                    Instructions = "You are a helpful shopping assistant.",
                    Tools = [AIFunctionFactory.Create(LookupPrice)],
                },
            });
AgentSession session = await agent.CreateSessionAsync();
Console.WriteLine(await agent.RunAsync("What's the price of a laptop?", session));

 Tip
Use a smaller, cheaper model (such as gpt-4o-mini) for the summarization chat client to 
reduce costs while maintaining summary quality.

agentChatClient 
    .AsBuilder()
    .UseAIContextProviders(new CompactionProvider(
        new SlidingWindowCompactionStrategy(CompactionTriggers.TurnsExceed(20))))
    .BuildAIAgent(...);
Registering through ChatClientAgentOptions


CompactionProvider and IChatReducer both reduce the messages sent to a model. They run at 
different points in the conversation lifecycle and affect history differently.
When you register CompactionProvider on ChatClientBuilder with UseAIContextProviders(...), 
it compacts only the in-flight messages sent to the model. The conversation history stored by
ChatHistoryProvider remains unchanged.
By contrast, an IChatReducer configured on InMemoryChatHistoryProvider reduces the history 
managed by the history provider itself. Use this approach when you also want to bound the 
conversation history that is retained in memory.
InMemoryChatHistoryProvider can run the reducer at either of these events:
BeforeMessagesRetrieval (the default) reduces stored history before it is supplied to the 
agent.
AfterMessageAdded reduces stored history after each request/response pair is added.
The event controls when reduction occurs; the IChatReducer implementation controls how 
messages are reduced.
By contrast, a CompactionStrategy supplies its own CompactionTrigger and operates on message 
groups that preserve tool-call/result pairs.

AIAgent agent = agentChatClient
    .AsBuilder()
    .BuildAIAgent(new ChatClientAgentOptions 
    {
        AIContextProviders = [new CompactionProvider(compactionPipeline)] 
    });

７ Note
When registered through ChatClientAgentOptions, the CompactionProvider is not engaged 
during the tool-calling loop. Agent-level context providers run before chat history is stored, 
so any synthetic summary messages produced by CompactionProvider can become part of 
the persisted history when using ChatHistoryProvider. To compact only the in-flight request 
context while preserving the original stored history, register the provider on the
ChatClientBuilder via UseAIContextProviders(...) instead.
Choose between CompactionProvider and IChatReducer


The adapters let you use an existing implementation at either integration point. Choose the 
adapter based on where you want the reduction to run.
To use a CompactionStrategy for persistent in-memory history reduction, adapt it to
IChatReducer:

C#

To use an existing IChatReducer in a compaction pipeline or for in-run request compaction, adapt 
it to CompactionStrategy:

C#

Avoid converting a strategy to an IChatReducer with AsChatReducer() and then immediately 
wrapping that reducer in ChatReducerCompactionStrategy. This round trip does not add any 
capability; use the original strategy directly at the appropriate integration point.

CompactionProvider.CompactAsync applies a strategy to an arbitrary message list without an active 
agent session:

Adapt between the abstractions

CompactionStrategy strategy =
    new SlidingWindowCompactionStrategy(CompactionTriggers.TurnsExceed(20));
InMemoryChatHistoryProviderOptions historyOptions = new()
{
    ChatReducer = strategy.AsChatReducer(), 
    ReducerTriggerEvent =
        
InMemoryChatHistoryProviderOptions.ChatReducerTriggerEvent.BeforeMessagesRetrieval
};
InMemoryChatHistoryProvider historyProvider = new(historyOptions);

IChatReducer existingReducer = /* your Microsoft.Extensions.AI reducer */;
CompactionStrategy strategy = new ChatReducerCompactionStrategy(
    existingReducer, 
    CompactionTriggers.TokensExceed(4000));
CompactionProvider provider = new(strategy);

Ad-hoc compaction


C#

The manual setup above gives full control over where a compaction provider runs. Harness Agent 
instead wires compaction into its per-service-call history pipeline so long tool-calling loops can 
compact between model calls.
Compaction is off by default. Set both HarnessAgentOptions.MaxContextWindowTokens and 
MaxOutputTokens to create a default ContextWindowCompactionStrategy, or set CompactionStrategy
to supply your own strategy.

C#

The harness runs the resolved strategy before every model call in the function-invocation loop. 
When it also creates the default InMemoryChatHistoryProvider, it configures that provider with the 
strategy's chat reducer. A custom ChatHistoryProvider is used as supplied. DisableCompaction = 
true overrides the token settings and CompactionStrategy; MaxOutputTokens still sets
ChatOptions.MaxOutputTokens when compaction is enabled or disabled.
chatClient.AsHarnessAgent(options) and new HarnessAgent(chatClient, options) use the same 
HarnessAgentOptions.

Strategy Aggressiveness Preserves
context

Requires 
LLM

Best for

ToolResultCompactionStrategy Low High — only 
collapses tool
results

No Reclaiming space
from verbose tool 
output

IEnumerable<ChatMessage> compacted = await CompactionProvider.CompactAsync( 
    new TruncationCompactionStrategy(CompactionTriggers.TokensExceed(8000)),
    existingMessages);
Use compaction with Harness Agent

HarnessAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    MaxContextWindowTokens = 128_000, 
    MaxOutputTokens = 16_384,
});

Choosing a strategy

ﾉ Expand table


Strategy Aggressiveness Preserves
context

Requires 
LLM

Best for

SummarizationCompactionStrategy Medium Medium —
replaces history
with a summary

Yes Long conversations
where context 
matters

SlidingWindowCompactionStrategy High Low — drops
entire turns

No Hard turn-count
limits

TruncationCompactionStrategy High Low — drops 
oldest groups

No Emergency token-
budget backstops

PipelineCompactionStrategy Configurable Depends on child
strategies

Depends Layered compaction
with multiple 
fallbacks

Context providers
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Next steps
Middleware 
Go deeper


Chat History Memory Provider
The ChatHistoryMemoryProvider is an AI Context Provider that stores all chat history in a vector 
store and retrieves related messages to augment the current conversation. This enables agents to 
recall relevant context from prior interactions using semantic similarity search.

The provider operates in two phases:
1. Storage: After each agent invocation, new request and response messages are stored in the
vector store with embeddings generated from their content.
2. Retrieval: Before each invocation (or on-demand via function calling), the provider searches 
the vector store for messages semantically similar to the current user input and injects them
as context.
Stored messages are scoped using configurable identifiers (application, agent, user, session) 
allowing fine-grained control over what history is stored and searchable.

A vector store implementation from 📦 Microsoft.Extensions.VectorData.Abstractions , 
such as:
📦 InMemoryVectorStore 
📦 Azure AI Search 
another supported store
An embedding model configured on your vector store 
Azure OpenAI or OpenAI deployment for the chat model 
.NET 8.0 or later

How it works

Prerequisites

 Tip
See Vector store integrations for more information about the VectorData abstraction and 
available implementations.
Usage


The following example demonstrates creating an agent with the ChatHistoryMemoryProvider 
using an in-memory vector store.
Note the usage of only userid for the search scope. This allows the agent to recall information 
from prior conversations with the same user to inform new responses.

C#
using Azure.AI.OpenAI;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
using Microsoft.Extensions.VectorData;
using Microsoft.SemanticKernel.Connectors.InMemory;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") 
    ?? throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini"; 
var embeddingDeploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME") 
    ?? "text-embedding-3-large";
// Create a vector store with an embedding generator.
// For production, replace InMemoryVectorStore with a persistent store.
VectorStore vectorStore = new InMemoryVectorStore(new InMemoryVectorStoreOptions()
{
    EmbeddingGenerator = new AzureOpenAIClient(new Uri(endpoint), new 
DefaultAzureCredential())
        .GetEmbeddingClient(embeddingDeploymentName) 
        .AsIEmbeddingGenerator()
});
// Create the agent with ChatHistoryMemoryProvider 
AIAgent agent = new AzureOpenAIClient(
    new Uri(endpoint),
    new DefaultAzureCredential()) 
    .GetChatClient(deploymentName) 
    .AsAIAgent(new ChatClientAgentOptions 
    {
        ChatOptions = new() { Instructions = "You are a helpful assistant." }, 
        Name = "MemoryAgent",
        AIContextProviders = [new ChatHistoryMemoryProvider(
            vectorStore,
            collectionName: "chathistory",
            vectorDimensions: 3072,
            session => new ChatHistoryMemoryProvider.State(
                // Configure where messages are stored
                storageScope: new() { UserId = "user-123", SessionId = 
Guid.NewGuid().ToString() },
                // Configure where to search (can be broader than storage scope) 
                searchScope: new() { UserId = "user-123" }))]


The ChatHistoryMemoryProviderOptions class provides configuration for the provider behavior.

Option Type Default Description
SearchTime SearchBehavior BeforeAIInvoke Controls when memory search is executed.

The SearchBehavior enum has two values:
BeforeAIInvoke: Automatically searches for relevant memories before each AI invocation 
and injects them as context messages. This is the default behavior.
OnDemandFunctionCalling: Exposes a function tool that the AI model can invoke to search 
memories on demand. Use this when you want the model to decide when to recall 
memories.

Option Type Default Description
MaxResults int? 3 Maximum number of chat history
results to retrieve per search.

    });
// Start a session and interact with the agent
AgentSession session = await agent.CreateSessionAsync();
Console.WriteLine(await agent.RunAsync("I prefer window seats on flights.", session));
// Start a new session - the agent can recall the user's preference
AgentSession session2 = await agent.CreateSessionAsync();
Console.WriteLine(await agent.RunAsync("Book me a flight to Seattle.", session2));

 Tip
Use different storageScope and searchScope configurations to control memory isolation. For 
example, store per-session but search across all sessions for a user.
Configuration options

Search behavior

ﾉ Expand table

Search result options

ﾉ Expand table


Option Type Default Description
ContextPrompt string? "## Memories\nConsider the
following memories..."

The prompt text prefixed to search 
results before injection.

These options only apply when SearchTime is set to OnDemandFunctionCalling:

Option Type Default Description
FunctionToolName string? "Search" The name of the search function
tool exposed to the model.
FunctionToolDescription string? "Allows searching for related
previous chat history..."

The description of the search 
function tool.

Option Type Default Description
SearchInputMessageFilter Func<IEnumerable<ChatMessage>,
IEnumerable<ChatMessage>>?

External 
messages 
only

Filter applied to 
request messages 
when constructing 
search queries.

StorageInputRequestMessageFilter Func<IEnumerable<ChatMessage>,
IEnumerable<ChatMessage>>?

External 
messages 
only

Filter applied to 
request messages 
before storage.

StorageInputResponseMessageFilter Func<IEnumerable<ChatMessage>,
IEnumerable<ChatMessage>>?

No filter Filter applied to
response 
messages before 
storage.

On-demand function tool options

ﾉ Expand table

Message filtering

ﾉ Expand table

Logging and telemetry

ﾉ Expand table


Option Type Default Description
EnableSensitiveTelemetryData bool false When true, sensitive data (user IDs,
message content) appears in logs 
unchanged.
Redactor Redactor? Redactor that
replaces text with
"<redacted>"

Custom redactor for sensitive values when 
logging. Ignored if
EnableSensitiveTelemetryData is true.

Option Type Default Description
StateKey string? Provider 
type name

Key used to store provider state in the AgentSession.StateBag. 
Override when using multiple ChatHistoryMemoryProvider instances in 
the same session.

The ChatHistoryMemoryProviderScope class controls how messages are organized and filtered in 
the vector store.

Property Type Description
ApplicationId string? Scope messages to a specific application. If not set, spans all applications.
AgentId string? Scope messages to a specific agent. If not set, spans all agents.
UserId string? Scope messages to a specific user. If not set, spans all users.
SessionId string? Scope messages to a specific session.

The ChatHistoryMemoryProvider.State class accepts two scopes:
storageScope: Defines how new messages are tagged when stored. All scope properties are 
written as metadata.

State management

ﾉ Expand table

Scope configuration

ﾉ Expand table

Storage vs search scope


searchScope: Defines the filter criteria when searching. Set this broader than storage scope 
to search across multiple sessions or agents.
Example: Store per-session, search across all sessions for a user:

C#

Indirect prompt injection: Messages retrieved from the vector store are injected into the 
LLM context. If the vector store is compromised, adversarial content could influence LLM 
behavior. Data from the store is accepted as-is without validation.
PII and sensitive data: Conversation messages (including user inputs and LLM responses) 
are stored as vectors. These messages may contain PII or sensitive information. Ensure your 
vector store has appropriate access controls and encryption at rest.
On-demand search tool: When using OnDemandFunctionCalling, the AI model controls when 
and what to search for. The search query is AI-generated and should be treated as
untrusted input by the vector store implementation.
Trace logging: When LogLevel.Trace is enabled, full search queries and results may be 
logged. This data may contain PII. Use the Redactor option or disable sensitive telemetry in 
production.

）Note: The author created this article with assistance from AI. Learn more

new ChatHistoryMemoryProvider.State(
    storageScope: new() { UserId = "user-123", SessionId = "session-456" },
    searchScope: new() { UserId = "user-123" })
Security considerations
２ Warning
Review these security considerations before deploying the ChatHistoryMemoryProvider in 
production.

Next steps
Context Providers overview


Last updated on 10/28/2026


Agent Middleware
Middleware in Agent Framework provides a powerful way to intercept, modify, and enhance 
agent interactions at various stages of execution. You can use middleware to implement cross-
cutting concerns such as logging, security validation, error handling, and result transformation 
without modifying your core agent or function logic.
Agent Framework can be customized using three different types of middleware:
1. Agent Run middleware: Allows interception of all agent runs, so that input and output can
be inspected and/or modified as needed.
2. Function calling middleware: Allows interception of all function calls executed by the agent,
so that input and output can be inspected and modified as needed.
3. IChatClient middleware: Allows interception of calls to an IChatClient implementation,
where an agent is using IChatClient for inference calls, for example, when using
ChatClientAgent.
All the types of middleware are implemented via a function callback, and when multiple 
middleware instances of the same type are registered, they form a chain, where each middleware 
instance is expected to call the next in the chain, via a provided next Func.
Agent run and function calling middleware types can be registered on an agent, by using the 
agent builder with an existing agent object.

C#
var middlewareEnabledAgent = originalAgent
    .AsBuilder()
    .Use(runFunc: CustomAgentRunMiddleware, runStreamingFunc: 
CustomAgentRunStreamingMiddleware)
    .Use(CustomFunctionCallingMiddleware) 
    .Build();

） Important
Ideally both runFunc and runStreamingFunc should be provided. When providing just the 
non-streaming middleware, the agent will use it for both streaming and non-streaming 
invocations. Streaming will only run in non-streaming mode to suffice the middleware 
expectations.


IChatClient middleware can be registered on an IChatClient before it is used with a 
ChatClientAgent, by using the chat client builder pattern.

C#

IChatClient middleware can also be registered using a factory method when constructing an 
agent via one of the helper methods on SDK clients.

C#

７ Note
There's an additional overload, Use(sharedFunc: ...), that allows you to provide the same 
middleware for non-streaming and streaming without blocking the streaming. However, the 
shared middleware won't be able to intercept or override the output. This overload should 
be used for scenarios where you only need to inspect or modify the input before it reaches 
the agent.

var chatClient = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential()) 
        .GetProjectOpenAIClient() 
        .GetProjectResponsesClient()
        .AsIChatClient(deploymentName);
var middlewareEnabledChatClient = chatClient
    .AsBuilder()
    .Use(getResponseFunc: CustomChatClientMiddleware, getStreamingResponseFunc: null) 
    .Build();
var agent = new ChatClientAgent(middlewareEnabledChatClient, instructions: "You are a 
helpful assistant.");

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

var agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())


Here is an example of agent run middleware, that can inspect and/or modify the input and 
output from the agent run.

C#

Here is an example of agent run streaming middleware, that can inspect and/or modify the input 
and output from the agent streaming run.

C#

        .AsAIAgent(
            model: deploymentName,
            instructions: "You are a helpful assistant.", 
            clientFactory: (chatClient) => chatClient
                .AsBuilder()
                .Use(getResponseFunc: CustomChatClientMiddleware, 
getStreamingResponseFunc: null)
                .Build());
Agent Run Middleware

async Task<AgentResponse> CustomAgentRunMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    Console.WriteLine(messages.Count());
    var response = await innerAgent.RunAsync(messages, session, options, 
cancellationToken).ConfigureAwait(false); 
    Console.WriteLine(response.Messages.Count);
    return response;
}
Agent Run Streaming Middleware

    async IAsyncEnumerable<AgentResponseUpdate> CustomAgentRunStreamingMiddleware( 
    IEnumerable<ChatMessage> messages,
    AgentSession? session,
    AgentRunOptions? options,
    AIAgent innerAgent,
    [EnumeratorCancellation] CancellationToken cancellationToken)
{
    Console.WriteLine(messages.Count());
    List<AgentResponseUpdate> updates = [];
    await foreach (var update in innerAgent.RunStreamingAsync(messages, session, 
options, cancellationToken))


Here is an example of function calling middleware, that can inspect and/or modify the function 
being called, and the result from the function call.

C#

It is possible to terminate the function call loop with function calling middleware by setting the 
provided FunctionInvocationContext.Terminate to true. This will prevent the function calling loop 
from issuing a request to the inference service containing the function call results after function 
invocation. If there were more than one function available for invocation during this iteration, it 
might also prevent any remaining functions from being executed.

    {
        updates.Add(update);
        yield return update;
    }
    Console.WriteLine(updates.ToAgentResponse().Messages.Count);
}
Function calling middleware
７ Note
Function calling middleware is currently only supported with an AIAgent that uses 
FunctionInvokingChatClient, for example, ChatClientAgent.

async ValueTask<object?> CustomFunctionCallingMiddleware(
    AIAgent agent,
    FunctionInvocationContext context,
    Func<FunctionInvocationContext, CancellationToken, ValueTask<object?>> next, 
    CancellationToken cancellationToken)
{
    Console.WriteLine($"Function Name: {context!.Function.Name}"); 
    var result = await next(context, cancellationToken); 
    Console.WriteLine($"Function Call Result: {result}");
    return result;
}

２ Warning
Terminating the function call loop might result in your chat history being left in an 
inconsistent state, for example, containing function call content with no function result


Here is an example of chat client middleware, that can inspect and/or modify the input and 
output for the request to the inference service that the chat client provides.

C#

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

content. This might result in the chat history being unusable for further runs.
IChatClient middleware

async Task<ChatResponse> CustomChatClientMiddleware(
    IEnumerable<ChatMessage> messages, 
    ChatOptions? options,
    IChatClient innerChatClient, 
    CancellationToken cancellationToken)
{
    Console.WriteLine(messages.Count());
    var response = await innerChatClient.GetResponseAsync(messages, options, 
cancellationToken); 
    Console.WriteLine(response.Messages.Count);
    return response;
}

 Tip
See the .NET samples for complete runnable examples.

７ Note
For more information about IChatClient middleware, see Custom IChatClient middleware.
Next steps
Defining Middleware


Adding Middleware to Agents
Learn how to add middleware to your agents in a few simple steps. Middleware allows you to 
intercept and modify agent interactions for logging, security, and other cross-cutting concerns.

For prerequisites and installing NuGet packages, see the Create and run a simple agent step in 
this tutorial.

First, create a basic agent with a function tool.

C#

Prerequisites

Step 1: Create a Simple Agent

using System;
using System.ComponentModel; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
[Description("The current datetime offset.")] 
static string GetDateTime()
    => DateTimeOffset.Now.ToString();
AIAgent baseAgent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "You are an AI assistant that helps people find 
information.",
            tools: [AIFunctionFactory.Create(GetDateTime, name: 
nameof(GetDateTime))]);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,


Next, create a function that will get invoked for each agent run. It allows you to inspect the input 
and output from the agent.
Unless the intention is to use the middleware to stop executing the run, the function should call
RunAsync on the provided innerAgent.
This sample middleware just inspects the input and output from the agent run and outputs the 
number of messages passed into and out of the agent.

C#

To add this middleware function to the baseAgent you created in step 1, use the builder pattern. 
This creates a new agent that has the middleware applied. The original baseAgent is not modified.

C#

ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Step 2: Create Your Agent Run Middleware

using System.Collections.Generic; 
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
async Task<AgentResponse> CustomAgentRunMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    Console.WriteLine($"Input: {messages.Count()}");
    var response = await innerAgent.RunAsync(messages, session, options, 
cancellationToken).ConfigureAwait(false); 
    Console.WriteLine($"Output: {response.Messages.Count}");
    return response;
}
Step 3: Add Agent Run Middleware to Your Agent

var middlewareEnabledAgent = baseAgent
    .AsBuilder()


Now, when executing the agent with a query, the middleware should get invoked, outputting the 
number of input messages and the number of response messages.

C#

You can also create middleware that gets called for each function tool that's invoked. Here's an 
example of function-calling middleware that can inspect and/or modify the function being called 
and the result from the function call.
Unless the intention is to use the middleware to not execute the function tool, the middleware 
should call the provided next Func.

C#

        .Use(runFunc: CustomAgentRunMiddleware, runStreamingFunc: null) 
    .Build();

Console.WriteLine(await middlewareEnabledAgent.RunAsync("What's the current time?")); 
Step 4: Create Function calling Middleware
７ Note
Function calling middleware is currently only supported with an AIAgent that uses 
FunctionInvokingChatClient, for example, ChatClientAgent.

using System.Threading;
using System.Threading.Tasks;
async ValueTask<object?> CustomFunctionCallingMiddleware(
    AIAgent agent,
    FunctionInvocationContext context,
    Func<FunctionInvocationContext, CancellationToken, ValueTask<object?>> next, 
    CancellationToken cancellationToken)
{
    Console.WriteLine($"Function Name: {context!.Function.Name}"); 
    var result = await next(context, cancellationToken); 
    Console.WriteLine($"Function Call Result: {result}");
    return result;
}
Step 5: Add Function calling Middleware to Your Agent


Same as with adding agent-run middleware, you can add function calling middleware as follows:

C#

Now, when executing the agent with a query that invokes a function, the middleware should get 
invoked, outputting the function name and call result.

C#

For agents that are built using IChatClient, you might want to intercept calls going from the 
agent to the IChatClient. In this case, it's possible to use middleware for the IChatClient.
Here is an example of chat client middleware that can inspect and/or modify the input and 
output for the request to the inference service that the chat client provides.

C#

var middlewareEnabledAgent = baseAgent
    .AsBuilder()
        .Use(CustomFunctionCallingMiddleware) 
    .Build();

Console.WriteLine(await middlewareEnabledAgent.RunAsync("What's the current time?")); 
Step 6: Create Chat Client Middleware

using System.Collections.Generic; 
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
async Task<ChatResponse> CustomChatClientMiddleware(
    IEnumerable<ChatMessage> messages, 
    ChatOptions? options,
    IChatClient innerChatClient, 
    CancellationToken cancellationToken)
{
    Console.WriteLine($"Input: {messages.Count()}");
    var response = await innerChatClient.GetResponseAsync(messages, options, 
cancellationToken);
    Console.WriteLine($"Output: {response.Messages.Count}");
    return response;
}

７ Note


To add middleware to your IChatClient, you can use the builder pattern. After adding the 
middleware, you can use the IChatClient with your agent as usual.

C#

IChatClient middleware can also be registered using a factory method when constructing an 
agent via one of the helper methods on SDK clients.

C#

For more information about IChatClient middleware, see Custom IChatClient middleware.
Step 7: Add Chat client Middleware to an IChatClient

var chatClient = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential()) 
        .GetProjectOpenAIClient() 
        .GetProjectResponsesClient()
        .AsIChatClient("gpt-4o-mini");
var middlewareEnabledChatClient = chatClient
    .AsBuilder()
        .Use(getResponseFunc: CustomChatClientMiddleware, getStreamingResponseFunc: 
null)
    .Build();
var agent = new ChatClientAgent(middlewareEnabledChatClient, instructions: "You are a 
helpful assistant.");

var agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "You are a helpful assistant.", 
            clientFactory: (chatClient) => chatClient
                .AsBuilder()
                    .Use(getResponseFunc: CustomChatClientMiddleware, 
getStreamingResponseFunc: null)
                .Build());
Next steps
Chat-Level Middleware


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026


Chat-Level Middleware
Chat-level middleware allows you to intercept and modify calls to the underlying chat client 
implementation. This is useful for logging, modifying prompts before they reach the AI service, or 
transforming responses.
Chat client middleware intercepts calls going from the agent to the IChatClient. Here's how to 
define and apply it:

C#
using System;
using System.Collections.Generic; 
using System.Linq;
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
// IChatClient middleware that logs requests and responses 
async Task<ChatResponse> LoggingChatMiddleware(
    IEnumerable<ChatMessage> messages, 
    ChatOptions? options,
    IChatClient innerChatClient, 
    CancellationToken cancellationToken)
{
    Console.WriteLine($"[ChatLog] Sending {messages.Count()} messages to model..."); 
    foreach (var msg in messages)
    {
        Console.WriteLine($"[ChatLog]   {msg.Role}: {msg.Text?.Substring(0, 
Math.Min(msg.Text.Length, 80))}");
    }
    var response = await innerChatClient.GetResponseAsync(messages, options, 
cancellationToken);
    Console.WriteLine($"[ChatLog] Received {response.Messages.Count} response 
messages.");
    return response;
}
// Register IChatClient middleware using the client factory 
var agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"), 
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

            instructions: "You are a helpful assistant.", 
            clientFactory: (chatClient) => chatClient
                .AsBuilder()
                    .Use(getResponseFunc: LoggingChatMiddleware, 
getStreamingResponseFunc: null)
                .Build());
Console.WriteLine(await agent.RunAsync("Hello, how are you?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

７ Note
For more information about IChatClient middleware, see Custom IChatClient middleware.
Next steps
Agent vs Run Scope


Agent vs Run Scope
Middleware can be scoped at either the agent level or the run level, giving you fine-grained 
control over when middleware is applied.
Agent-level middleware is applied to all runs of the agent and is configured once when 
creating the agent.
Run-level middleware is applied only to a specific run, allowing per-request customization.
When both are registered, agent-level middleware runs first (outermost), followed by run-level 
middleware (innermost), and then the agent execution itself.
In C#, middleware is registered on an agent using the builder pattern with 
.AsBuilder().Use(...).Build(). Agent-level middleware is applied during agent construction
and persists across all runs. Run-level middleware uses the same pattern but builds a decorated 
agent inline before calling RunAsync or RunStreamingAsync.

Agent-level middleware is registered at construction time and applies to every run:

C#

Agent-level middleware

using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices; 
using System.Threading;
using System.Threading.Tasks;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
// Agent-level middleware: applied to ALL runs 
async Task<AgentResponse> SecurityMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    Console.WriteLine("[Security] Validating request...");
    var response = await innerAgent.RunAsync(messages, session, options, 
cancellationToken);


Run-level middleware uses the same builder pattern, applied inline for a specific invocation:

C#

    return response;
}
async IAsyncEnumerable<AgentResponseUpdate> SecurityStreamingMiddleware(
    IEnumerable<ChatMessage> messages,
    AgentSession? session,
    AgentRunOptions? options,
    AIAgent innerAgent,
    [EnumeratorCancellation] CancellationToken cancellationToken)
{
    Console.WriteLine("[Security] Validating streaming request...");
    await foreach (var update in innerAgent.RunStreamingAsync(messages, session, 
options, cancellationToken))
    {
        yield return update;
    }
}
AIAgent baseAgent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "You are a helpful assistant.");
// Register middleware at the agent level 
var agentWithMiddleware = baseAgent
    .AsBuilder()
        .Use(runFunc: SecurityMiddleware, runStreamingFunc: 
SecurityStreamingMiddleware)
    .Build();
Console.WriteLine(await agentWithMiddleware.RunAsync("What's the weather in Paris?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Run-level middleware


// Run-level middleware: applied to a specific run only 
async Task<AgentResponse> DebugMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    Console.WriteLine($"[Debug] Input messages: {messages.Count()}"); 
    var response = await innerAgent.RunAsync(messages, session, options, 
cancellationToken);
    Console.WriteLine($"[Debug] Output messages: {response.Messages.Count}");
    return response;
}
async IAsyncEnumerable<AgentResponseUpdate> DebugStreamingMiddleware(
    IEnumerable<ChatMessage> messages,
    AgentSession? session,
    AgentRunOptions? options,
    AIAgent innerAgent,
    [EnumeratorCancellation] CancellationToken cancellationToken)
{
    Console.WriteLine($"[Debug] Input messages: {messages.Count()}");
    await foreach (var update in innerAgent.RunStreamingAsync(messages, session, 
options, cancellationToken))
    {
        yield return update;
    }
}
// Apply run-level middleware by building a decorated agent inline for this specific 
call
Console.WriteLine(await baseAgent
    .AsBuilder()
        .Use(runFunc: DebugMiddleware, runStreamingFunc: DebugStreamingMiddleware) 
    .Build()
    .RunAsync("What's the weather in Tokyo?"));

 Tip
The .AsBuilder().Use(...).Build() pattern creates a lightweight wrapper around the 
original agent. You can chain multiple .Use() calls to compose several middleware for a 
single invocation.
Next steps
Termination & Guardrails


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026


Termination & Guardrails
Middleware can be used to implement guardrails that control when an agent should stop 
processing, enforce content policies, or limit conversation length.
In C#, you can implement guardrails using agent run middleware or function calling middleware. 
Here's an example of a guardrail middleware:

C#
using System;
using System.Collections.Generic; 
using System.Linq;
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
// Guardrail middleware that checks input and can return early without calling the 
agent
async Task<AgentResponse> GuardrailMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    // Pre-execution check: block requests containing sensitive words 
    var lastMessage = messages.LastOrDefault()?.Text?.ToLower() ?? ""; 
    string[] blockedWords = ["password", "secret", "credentials"];
    foreach (var word in blockedWords) 
    {
        if (lastMessage.Contains(word)) 
        {
            Console.WriteLine($"[Guardrail] Blocked request containing '{word}'."); 
            return new AgentResponse([new ChatMessage(ChatRole.Assistant,
                $"Sorry, I cannot process requests containing '{word}'.")]); 
        }
    }
    // Input passed validation — proceed with agent execution
    var response = await innerAgent.RunAsync(messages, session, options, 
cancellationToken);
    // Post-execution check: validate the output
    var responseText = response.Messages.LastOrDefault()?.Text ?? "";


Last updated on 08/25/2026

    if (responseText.Length > 5000) 
    {
        Console.WriteLine("[Guardrail] Response too long, truncating."); 
        return new AgentResponse([new ChatMessage(ChatRole.Assistant,
            responseText.Substring(0, 5000) + "... [truncated]")]); 
    }
    return response;
}
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "You are a helpful assistant.");
var guardedAgent = agent
    .AsBuilder()
        .Use(runFunc: GuardrailMiddleware, runStreamingFunc: null) 
    .Build();
// Normal request — passes guardrail
Console.WriteLine(await guardedAgent.RunAsync("What's the weather in Seattle?"));
// Blocked request — guardrail returns early without calling agent 
Console.WriteLine(await guardedAgent.RunAsync("What is my password?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Next steps
Result Overrides


Result Overrides
Result override middleware allows you to intercept and modify the output of an agent before it is 
returned to the caller. This is useful for content transformation, response enrichment, or replacing 
agent output entirely.
In C#, you can override results by modifying the AgentResponse returned from the agent run:

C#
using System;
using System.Collections.Generic; 
using System.Linq;
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
// Middleware that modifies the AgentResponse after the agent completes 
async Task<AgentResponse> ResultOverrideMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    var response = await innerAgent.RunAsync(messages, session, options, 
cancellationToken);
    // Post-process: append a disclaimer to every assistant message 
    var modifiedMessages = response.Messages.Select(msg =>
    {
        if (msg.Role == ChatRole.Assistant && msg.Text is not null) 
        {
            return new ChatMessage(ChatRole.Assistant,
                msg.Text + "\n\n_Disclaimer: This information is AI-generated._");
        }
        return msg;
    }).ToList();
    return new AgentResponse(modifiedMessages);
}
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(


）Note: The author created this article with assistance from AI. Learn more

Last updated on 09/30/2026

            model: "gpt-4o-mini",
            instructions: "You are a helpful weather assistant.");
var agentWithOverride = agent
    .AsBuilder()
        .Use(runFunc: ResultOverrideMiddleware, runStreamingFunc: null) 
    .Build();
Console.WriteLine(await agentWithOverride.RunAsync("What's the weather in Seattle?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Next steps
Exception Handling


Exception Handling
Middleware provides a natural place to implement error handling, retry logic, and graceful 
degradation for agent interactions.
In C#, you can wrap agent execution in try-catch blocks within middleware to handle exceptions:

C#
using System;
using System.Collections.Generic; 
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
// Middleware that catches exceptions and provides graceful fallback responses 
async Task<AgentResponse> ExceptionHandlingMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    try 
    {
        Console.WriteLine("[ExceptionHandler] Executing agent run..."); 
        return await innerAgent.RunAsync(messages, session, options, 
cancellationToken);
    }
    catch (TimeoutException ex) 
    {
        Console.WriteLine($"[ExceptionHandler] Caught timeout: {ex.Message}"); 
        return new AgentResponse([new ChatMessage(ChatRole.Assistant,
            "Sorry, the request timed out. Please try again later.")]); 
    }
    catch (Exception ex)
    {
        Console.WriteLine($"[ExceptionHandler] Caught error: {ex.Message}"); 
        return new AgentResponse([new ChatMessage(ChatRole.Assistant,
            "An error occurred while processing your request.")]); 
    }
}
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(


Last updated on 08/25/2026

            model: "gpt-4o-mini",
            instructions: "You are a helpful assistant.");
var safeAgent = agent
    .AsBuilder()
        .Use(runFunc: ExceptionHandlingMiddleware, runStreamingFunc: null) 
    .Build();
Console.WriteLine(await safeAgent.RunAsync("Get user statistics"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Next steps
Shared State


Shared State
Shared state allows middleware components to communicate and share data during the 
processing of an agent request. This is useful for passing information between middleware in the 
chain, such as timing data, request IDs, or accumulated metrics.
In C#, middleware can use a shared AgentRunOptions or custom context objects to pass state 
between middleware components. You can also use the Use(sharedFunc: ...) overload for 
input-only inspection middleware.

C#
using System;
using System.Collections.Generic; 
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
// Shared state container that middleware instances can reference
var sharedState = new Dictionary<string, object> { ["callCount"] = 0 };
// Middleware that increments a shared call counter 
async Task<AgentResponse> CounterMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    var count = (int)sharedState["callCount"] + 1; 
    sharedState["callCount"] = count; 
    Console.WriteLine($"[Counter] Call #{count}");
    return await innerAgent.RunAsync(messages, session, options, cancellationToken);
}
// Middleware that reads shared state to enrich output 
async Task<AgentResponse> EnrichMiddleware(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    var response = await innerAgent.RunAsync(messages, session, options, 


）Note: The author created this article with assistance from AI. Learn more

Last updated on 09/13/2026

cancellationToken);
    var count = (int)sharedState["callCount"];
    Console.WriteLine($"[Enrich] Total calls so far: {count}"); 
    return response;
}
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "You are a helpful assistant.");
var agentWithState = agent
    .AsBuilder()
        .Use(runFunc: CounterMiddleware, runStreamingFunc: null) 
        .Use(runFunc: EnrichMiddleware, runStreamingFunc: null)
    .Build();
Console.WriteLine(await agentWithState.RunAsync("What's the weather in New York?")); 
Console.WriteLine(await agentWithState.RunAsync("What time is it in London?")); 
Console.WriteLine($"Total calls: {sharedState["callCount"]}");

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Next steps
Runtime Context


Runtime Context
Runtime context provides middleware with access to information about the current execution 
environment and request. This enables patterns such as per-session configuration, user-specific 
behavior, and dynamic middleware behavior based on runtime conditions.
In C#, runtime context flows through three main surfaces:
AgentRunOptions.AdditionalProperties for per-run key-value metadata that middleware 
and tools can read.
FunctionInvocationContext for inspecting and modifying tool call arguments inside function 
invocation middleware.
AgentSession.StateBag for shared state that persists across runs within a conversation.
Use the narrowest surface that fits. Per-run metadata belongs in AdditionalProperties, persistent 
conversation state belongs in the session's StateBag, and tool-argument manipulation belongs in 
function invocation middleware.

Use case API surface Accessed from
Share 
conversation 
state or data 
across runs

AgentSession.StateBag session.StateBag in run middleware, 
AIAgent.CurrentRunContext?.Session in tools

Pass per-run 
metadata to 
middleware or
tools

AgentRunOptions.AdditionalProperties options.AdditionalProperties in run
middleware, 
AIAgent.CurrentRunContext?.RunOptions in
tools

Inspect or 
modify tool call

FunctionInvocationContext Function invocation middleware callback

 Tip
See the Agent vs Run Scope page for information on how middleware scope affects access 
to runtime context.
Choose the right runtime surface
ﾉ Expand table


Use case API surface Accessed from
arguments in 
middleware

Use AdditionalProperties on AgentRunOptions to attach per-run key-value data. Function 
invocation middleware can forward these values into tool arguments.

C#

Pass per-run values via AgentRunOptions

using System;
using System.Collections.Generic; 
using System.ComponentModel;
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;
[Description("Send an email to the specified address.")] 
static string SendEmail(
    [Description("Recipient email address.")] string address, 
    [Description("User ID of the sender.")] string userId, 
    [Description("Tenant name.")] string tenant = "default")
{
    return $"Queued email for {address} from {userId} ({tenant})";
}
// Function invocation middleware that injects per-run values into tool arguments 
async ValueTask<object?> InjectRunContext(
    AIAgent agent,
    FunctionInvocationContext context,
    Func<FunctionInvocationContext, CancellationToken, ValueTask<object?>> next, 
    CancellationToken cancellationToken)
{
    var runOptions = AIAgent.CurrentRunContext?.RunOptions; 
    if (runOptions?.AdditionalProperties is { } props)
    {
        if (props.TryGetValue("user_id", out var userId)) 
        {
            context.Arguments["userId"] = userId; 
        }
        if (props.TryGetValue("tenant", out var tenant)) 
        {
            context.Arguments["tenant"] = tenant; 
        }
    }


The middleware reads per-run valuesfrom AgentRunOptions.AdditionalProperties via the ambient 
AIAgent.CurrentRunContext and injects them into the tool's FunctionInvocationContext.Arguments
before the tool executes.

Function invocation middleware uses FunctionInvocationContext to inspect or modify tool 
arguments, intercept results, or skip tool execution entirely.

C#

    return await next(context, cancellationToken);
}
AIAgent baseAgent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "Send email updates.",
            tools: [AIFunctionFactory.Create(SendEmail)]);
var agent = baseAgent
    .AsBuilder()
        .Use(InjectRunContext)
    .Build();
var response = await agent.RunAsync(
    "Email the launch update to finance@example.com",
    options: new AgentRunOptions 
    {
        AdditionalProperties = new AdditionalPropertiesDictionary 
        {
            ["user_id"] = "user-123",
            ["tenant"] = "contoso",
        }
    });
Console.WriteLine(response);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

Function invocation middleware receives context


The middleware receives the function invocation context and calls next to continue the pipeline. 
Mutate context.Arguments before calling next, and the tool sees the updated values.

C#

using System;
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
async ValueTask<object?> EnrichToolContext(
    AIAgent agent,
    FunctionInvocationContext context,
    Func<FunctionInvocationContext, CancellationToken, ValueTask<object?>> next, 
    CancellationToken cancellationToken)
{
    if (!context.Arguments.ContainsKey("tenant")) 
    {
        context.Arguments["tenant"] = "contoso"; 
    }
    if (!context.Arguments.ContainsKey("requestSource")) 
    {
        context.Arguments["requestSource"] = "middleware"; 
    }
    return await next(context, cancellationToken);
}
AIAgent baseAgent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "Send email updates.",
            tools: [AIFunctionFactory.Create(SendEmail)]);
var agent = baseAgent
    .AsBuilder()
        .Use(EnrichToolContext)
    .Build();

Use AgentSession.StateBag for shared runtime state

using System;
using System.ComponentModel; 
using System.Threading;
using System.Threading.Tasks;


Pass the session explicitly with session: and access it from tools via 
AIAgent.CurrentRunContext?.Session. The StateBag provides type-safe, thread-safe storage that
persists across runs within the same session.

Run middleware can read and write the session's StateBag, and any changes are visible to 
function invocation middleware and tools executing in the same request.

C#

using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
[Description("Store the specified topic in session state.")] 
static string RememberTopic(
    [Description("Topic to remember.")] string topic)
{
    var session = AIAgent.CurrentRunContext?.Session; 
    if (session is null)
    {
        return "No session available."; 
    }
    session.StateBag.SetValue("topic", topic); 
    return $"Stored '{topic}' in session state.";
}
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "Remember important topics.",
            tools: [AIFunctionFactory.Create(RememberTopic)]);
var session = await agent.CreateSessionAsync();
await agent.RunAsync("Remember that the budget review is on Friday.", session: 
session);
Console.WriteLine(session.StateBag.GetValue<string>("topic"));

Share session state across middleware and tools

using System;
using System.Collections.Generic; 
using System.Threading;
using System.Threading.Tasks; 
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;


Run middleware receives the session directly as a parameter. Use StateBag.SetValue and 
GetValue for type-safe access. Any values stored during the run middleware phase are available
to tools and function invocation middleware via AIAgent.CurrentRunContext?.Session.

// Run middleware that stamps the session with request metadata 
async Task<AgentResponse> StampRequestMetadata(
    IEnumerable<ChatMessage> messages, 
    AgentSession? session, 
    AgentRunOptions? options,
    AIAgent innerAgent,
    CancellationToken cancellationToken)
{
    if (session is not null && options?.AdditionalProperties is { } props) 
    {
        if (props.TryGetValue("request_id", out var requestId)) 
        {
            session.StateBag.SetValue("requestId", requestId?.ToString()); 
        }
    }
    return await innerAgent.RunAsync(messages, session, options, cancellationToken);
}
AIAgent baseAgent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "You are a helpful assistant.");
var agent = baseAgent
    .AsBuilder()
        .Use(runFunc: StampRequestMetadata, runStreamingFunc: null) 
    .Build();
var session = await agent.CreateSessionAsync(); 
await agent.RunAsync(
    "Hello!",
    session: session,
    options: new AgentRunOptions 
    {
        AdditionalProperties = new AdditionalPropertiesDictionary 
        {
            ["request_id"] = "req-abc-123",
        }
    });
Console.WriteLine(session.StateBag.GetValue<string>("requestId"));

Next steps


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/08/2026

Providers


Agent Safety
Building secure AI agents is a shared responsibility between Agent Framework and application 
developers. Agent Framework provides the building blocks — abstractions, providers, and 
orchestration — but developers are responsible for validating inputs, securing data flows, and 
configuring tools appropriately for their scenario.
This article outlines best practices for building safe and secure agents with Agent Framework.

Data flows through several components when an agent runs: user input, chat history providers, 
context providers, the LLM service, and function tools. Each boundary where data enters or exits 
your application represents a potential attack surface.
Key trust boundaries to consider:
AI service — Receives chat messages (which may include PII and system instructions) and 
returns LLM-generated output.
Chat history storage — Providers may load and persist conversation messages via external 
storage.
Context services — Context providers may retrieve or store data from external services 
(memories, user profiles, RAG results).
Tool-accessed services — Function tools execute developer-supplied code that may call 
external APIs or databases.
All external service communication is handled by developer-chosen client SDKs. Agent 
Framework does not manage authentication, encryption, or connection details for these services.

 Tip
For deterministic, label-based defense against prompt injection and data exfiltration, see 
Agent Security with FIDES. FIDES complements the heuristic best-practices on this page 
with information-flow control middleware that enforces policies before sensitive tools run.
Understand trust boundaries

Best practices


The AI can call any function you provide as a tool and choose the arguments. Treat LLM-
provided arguments as untrusted input, similar to user input in a web API.
Use allow-listing — Validate inputs against known-good values rather than trying to filter 
known-bad patterns. For example, check that a file path is within an allowed directory rather 
than checking for .. traversal sequences.
Enforce type and range constraints — Verify that arguments are of the expected type and 
within acceptable ranges (numeric bounds, string length limits, date ranges).
Limit string lengths — Enforce maximum lengths on string arguments to prevent resource 
exhaustion or injection attacks.
Prevent path traversal — When functions accept file paths, resolve them to absolute paths 
and verify they fall within allowed directories.
Use parameterized queries — If arguments are used in SQL queries, shell commands, or 
other interpreted contexts, use parameterized queries or escaping — never string 
concatenation.

By default, all tools provided to an agent are invoked without user approval. Use the tool 
approval mechanism to gate high-risk operations behind human confirmation.
When deciding which tools require approval, consider:
Side effects — Tools that modify data, send communications, make purchases, or have 
other side effects should generally require approval.
Data sensitivity — Tools that access or return sensitive data (PII, financial data, credentials) 
warrant approval.
Reversibility — Irreversible operations (deletion, sending emails) are higher risk than read-
only queries.
Scope of impact — Tools with broad impact (bulk operations) should require more scrutiny 
than narrowly-scoped ones.

Chat messages carry a role ( system, user, assistant, tool) that determines how the AI service 
interprets them. Understanding these roles is critical:

Validate function inputs

Require approval for high-risk tools

Keep system messages developer-controlled


Role Trust level
system Highest trust — Directly shapes LLM behavior. Must never contain untrusted input. 
user Untrusted — May contain prompt injection attempts or malicious content.
assistant Untrusted — Generated by the LLM, which is an external system.
tool Untrusted — May contain data from external systems or user-influenced content.

Do not place end-user input into system-role messages. Agent Framework defaults untyped 
text to user role, but be careful when constructing messages programmatically.

Context providers and history providers can inject messages with any role, including system. Only 
attach providers you trust.
Be aware of indirect prompt injection: if the underlying data store is compromised, adversarial 
content could influence LLM behavior. For example, a document retrieved via RAG could contain 
hidden instructions that cause the LLM to deviate from intended behavior or exfiltrate data 
through tool calls.

LLM responses should be treated as untrusted output. The AI service is an external endpoint that 
Agent Framework does not control. Be aware of:
Hallucination — LLMs may generate plausible-sounding but factually incorrect information. 
Do not treat LLM output as authoritative without verification.
Indirect prompt injection — Data retrieved by tools, context providers, or chat history 
providers may contain adversarial content designed to influence the LLM.
Malicious payloads — LLM output may contain content that is harmful if rendered or 
executed without sanitization (HTML/JavaScript for XSS, SQL for injection, shell commands).
Always validate and sanitize LLM output before rendering it in HTML, executing it as code, using 
it in database queries, or passing it to any security-sensitive context.

ﾉ Expand table

Vet extension providers

Validate and sanitize LLM output

Protect sensitive data in logs


Agent Framework supports logging and telemetry via OpenTelemetry. Sensitive data is only 
logged when explicitly enabled:
Logging — At log level Trace, the full ChatMessages collection is logged. This can include 
PII. Trace level should never be enabled in production.
Telemetry — When EnableSensitiveData is set, telemetry includes the full text of chat 
messages including function calls and results. Do not enable this in production.

Sessions ( AgentSession) represent conversation context and can be serialized for persistence. 
Treat serialized sessions as sensitive data:
Sessions may reference conversation content or session identifiers.
Restoring a session from an untrusted source is equivalent to accepting untrusted input. 
A compromised storage backend could alter roles to escalate trust.
Store sessions in secure storage with appropriate access controls and encryption.

Agent Framework does not impose constraints on input/output length or request rates, because 
it doesn't know what is reasonable for your scenario. You are responsible for:
Input length limits — Constrain input length to prevent context overflow or DoS attacks. 
Output length limits — Use service-provided limits (for example, MaxOutputTokens in chat 
options).
Rate limiting — Use rate limiting facilities to prevent cost overruns and abuse from 
concurrent requests.

Agent Security with FIDES — deterministic prompt-injection and data-exfiltration defense 
Tool Approval
Function Tools
Observability
Context Providers

Secure session data

Implement resource limits

Next steps
Agent Security with FIDES 
Related content


Last updated on 08/25/2026


Workflow concepts
Agent Framework workflows define explicit, inspectable execution paths for coordinating code, 
agents, state, events, and human input. The framework provides functional and graph-based APIs 
over the same workflow run model.

All SDKs support graph-based workflows. Python additionally provides an experimental 
functional workflow API.
The .NET SDK uses the graph-based WorkflowBuilder API. It connects typed executors through 
edges and conditions, supports fan-out and fan-in execution, emits workflow and executor 
events, and checkpoints progress at superstep boundaries. Compatible workflows can be 
exposed through the standard agent interface with AsAIAgent().
Workflow Builder and execution explains how to build and run .NET workflow graphs. 
Executors, edges, events, and state management describe the graph runtime primitives.

Executors receive inputs, perform work, and emit outputs.
Edges route values between executors.
Events expose workflow lifecycle and execution activity.
State management controls durable and run-scoped workflow state.

Agent Executor integrates agents into workflow graphs.
Workflow Execution Modes explains streaming and non-streaming execution. 
Resettable Executors describes executors that reset between runs. 
Sub-Workflows composes workflows as executors in larger graphs.
For feature-oriented guidance such as checkpoints, human-in-the-loop, visualization, and 
orchestrations, see Workflow Capabilities.

Workflow APIs

Graph and runtime model

Advanced execution

Next steps


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Build and run a workflow


Functional Workflow API
The functional workflow API is not available for C# at this time.
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/02/2026


Workflow Builder & Execution
A Workflow ties executors and edges together into a directed graph and manages execution. It 
coordinates executor invocation, message routing, and event streaming.

Workflows are constructed using the WorkflowBuilder class, which provides a fluent API for 
defining the workflow structure:

C#

Workflows support both streaming and non-streaming execution modes:

C#

Building Workflows

using Microsoft.Agents.AI.Workflows;
var processor = new DataProcessor(); 
var validator = new Validator();
var formatter = new Formatter();
// Build workflow
WorkflowBuilder builder = new(processor); // Set starting executor 
builder.AddEdge(processor, validator);
builder.AddEdge(validator, formatter);
var workflow = builder.Build();
Workflow Execution

using Microsoft.Agents.AI.Workflows;
// Streaming execution — get events as they happen
StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, inputMessage); 
await foreach (WorkflowEvent evt in run.WatchStreamAsync())
{
    if (evt is ExecutorCompletedEvent executorComplete) 
    {
        Console.WriteLine($"{executorComplete.ExecutorId}: {executorComplete.Data}"); 
    }
    if (evt is WorkflowOutputEvent outputEvt) 
    {
        Console.WriteLine($"Workflow completed: {outputEvt.Data}"); 
    }


Workflow builders validate the graph before execution. The exact checks depend on the SDK and 
the available type metadata:
Type compatibility: Checks declared message protocols between connected executors 
where metadata is available.
Graph connectivity: Checks that registered executors are reachable from the start executor. 
Executor binding: Checks that required executor registrations are present.
Edge validation: Checks for invalid connections and duplicate edges according to the 
builder's rules.

The framework uses a modified Pregel execution model — a Bulk Synchronous Parallel (BSP) 
approach with superstep-based processing.

Workflow execution is organized into discrete supersteps. Each superstep:
1. Collects all pending messages from the previous superstep
2. Routes messages to target executors based on edge definitions
3. Runs all target executors concurrently within the superstep
4. Waits for all executors to complete before advancing (synchronization barrier) 
5. Queues any new messages emitted by executors for the next superstep

text

}
// Non-streaming execution — wait for completion
Run result = await InProcessExecution.RunAsync(workflow, inputMessage); 
foreach (WorkflowEvent evt in result.NewEvents)
{
    if (evt is WorkflowOutputEvent outputEvt) 
    {
        Console.WriteLine($"Final result: {outputEvt.Data}"); 
    }
}
Workflow Validation

Execution Model: Supersteps

How Supersteps Work

Superstep N:
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Collect All    │───▶│  Route Messages │───▶│  Execute All    │


The most important characteristic is the synchronization barrier between supersteps. Triggered 
executors can run concurrently within a superstep, but the workflow doesn't advance to the next 
superstep until they finish.
This affects fan-out patterns: if you fan out to multiple paths — one with a chain of executors and 
another with a single long-running executor — the chained path cannot advance until the long-
running executor completes.

The BSP model provides important guarantees:
Defined step boundaries: Messages emitted during a superstep are queued for later 
processing.
Checkpoint boundaries: Checkpoint-enabled workflows save execution state at superstep 
boundaries.
Buffered state updates: Queued workflow-state changes are committed between 
supersteps.
These guarantees don't fix execution or event ordering among concurrent executors within one 
superstep. Synchronize access to application-owned shared state rather than assuming the 
superstep barrier prevents all races.

If you need truly independent parallel paths that don't block each other, consolidate sequential 
steps into a single executor. Instead of chaining step1 → step2 → step3, combine that logic into 
one executor. Both parallel paths then execute within a single superstep.

│  Pending        │    │  Based on Type  │    │  Target         │ 
│  Messages       │    │  & Conditions   │    │  Executors      │ 
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                       │
                                                       │ (barrier: wait for all)
┌─────────────────┐    ┌─────────────────┐             │
│  Start Next     │◀───│  Emit Events &  │◀────────────┘ 
│  Superstep      │    │  New Messages   │ 
└─────────────────┘    └─────────────────┘
Synchronization Barrier

Why Supersteps?

Working with the Superstep Model

Next steps


Related topics:
Executors — processing units in a workflow 
Edges — connections between executors 
Events — workflow observability
State Management
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Agents in Workflows


Executors
Executors are the fundamental building blocks that process messages in a workflow. They are 
autonomous processing units that receive typed messages, perform operations, and can produce 
output messages or events.

Each executor has a unique identifier and can handle specific message types. Executors can be:
Custom logic components — process data, call APIs, or transform messages 
AI agents — use LLMs to generate responses (see Agents in Workflows)

Executors derive from the Executor base class and use the [MessageHandler] attribute to declare 
handler methods. The class must be marked partial to enable source generation.

C#

You can also send messages manually without returning a value:

Overview

） Important
The recommended way to define executor message handlers in C# is to use the 
[MessageHandler] attribute on methods within a partial class that derives from Executor.
This uses compile-time source generation for handler registration, providing better 
performance, compile-time validation, and Native AOT compatibility.
Basic Executor Structure

using Microsoft.Agents.AI.Workflows;
internal sealed partial class UppercaseExecutor() : Executor("UppercaseExecutor")
{
    [MessageHandler]
    private ValueTask<string> HandleAsync(string message, IWorkflowContext context) 
    {
        string result = message.ToUpperInvariant();
        return ValueTask.FromResult(result); // Return value is automatically sent to 
connected executors
    }
}


C#

Handle multiple input types by defining multiple [MessageHandler] methods:

C#

Create an executor from a function using the BindExecutor extension method:

C#

internal sealed partial class UppercaseExecutor() : Executor("UppercaseExecutor")
{
    [MessageHandler]
    private async ValueTask HandleAsync(string message, IWorkflowContext context) 
    {
        string result = message.ToUpperInvariant();
        await context.SendMessageAsync(result); // Manually send messages to connected 
executors 
    }
}

 Tip
Executors can hold mutable state. If a stateful executor is shared across workflow runs, it 
must implement IResettableExecutor to clear stale state between runs. See Resettable 
Executors for details.
Multiple Input Types

internal sealed partial class SampleExecutor() : Executor("SampleExecutor")
{
    [MessageHandler]
    private ValueTask<string> HandleStringAsync(string message, IWorkflowContext 
context)
    {
        return ValueTask.FromResult(message.ToUpperInvariant());
    }
    [MessageHandler]
    private ValueTask<int> HandleIntAsync(int message, IWorkflowContext context) 
    {
        return ValueTask.FromResult(message * 2); 
    }
}
Function-Based Executors


The IWorkflowContext provides methods for interacting with the workflow during execution:
SendMessageAsync — send messages to connected executors
YieldOutputAsync — produce workflow outputs returned/streamed to the caller

C#

If a handler neither sends messages nor yields outputs, it can simply perform side effects:

C#

An executor's protocol declares the message types it may send to connected executors and the 
output types it may yield. The workflow validates calls to SendMessageAsync and YieldOutputAsync 
against these declarations and throws an InvalidOperationException when an executor uses an 
undeclared type.
Use [SendsMessage] to declare sent message types and [YieldsOutput] to declare yielded output 
types. These attributes describe the executor's capabilities; they do not send or yield values 
themselves. Apply each attribute multiple times when the executor uses multiple types.

Func<string, string> uppercaseFunc = s => s.ToUpperInvariant(); 
var uppercase = uppercaseFunc.BindExecutor("UppercaseExecutor");
The IWorkflowContext Object

internal sealed partial class OutputExecutor() : Executor("OutputExecutor")
{
    [MessageHandler]
    private async ValueTask HandleAsync(string message, IWorkflowContext context) 
    {
        await context.YieldOutputAsync("Hello, World!"); 
    }
}

internal sealed partial class LogExecutor() : Executor("LogExecutor")
{
    [MessageHandler]
    private void Handle(string message, IWorkflowContext context) 
    {
        Console.WriteLine("Doing some work..."); 
    }
}
Declaring Protocol Types


For executors with a single typed handler, derive from Executor<TInput> or Executor<TInput, 
TOutput> and override HandleAsync:

C#

When the workflows source generator is referenced, a class with [SendsMessage] or 
[YieldsOutput] must be declared partial so the generator can add its protocol configuration.
For source-generated executors with [MessageHandler] methods, declare types used by one 
handler with its Send and Yield named arguments, such as [MessageHandler(Send = 
[typeof(ProgressUpdate)], Yield = [typeof(string)])]. Use class-level [SendsMessage] and
[YieldsOutput] when the declarations apply to the entire executor.
Non-void handler return types are automatically added to the sent and yielded protocol types 
when ExecutorOptions.AutoSendMessageHandlerResultObject and
ExecutorOptions.AutoYieldOutputHandlerResultObject are enabled. Both options are enabled by 
default. Explicit declarations are therefore primarily needed for additional types emitted directly 
through SendMessageAsync or YieldOutputAsync.
[YieldsOutput] permits the executor to yield a type, but it does not designate the executor as a 
terminal output source. Register the executor with WorkflowBuilder.WithOutputFrom for its yielded
values to surface to the workflow caller.

internal sealed record ProcessRequest(string Text); 
internal sealed record ProgressUpdate(string Status);
[SendsMessage(typeof(ProgressUpdate))] 
[YieldsOutput(typeof(string))]
internal sealed partial class ProcessingExecutor()
    : Executor<ProcessRequest>("ProcessingExecutor")
{
    public override async ValueTask HandleAsync(
        ProcessRequest message,
        IWorkflowContext context,
        CancellationToken cancellationToken = default)
    {
        await context.SendMessageAsync(
            new ProgressUpdate("Processing started"), 
            cancellationToken);
        await context.YieldOutputAsync( 
            message.Text.ToUpperInvariant(),
            cancellationToken);
    }
}


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Next steps
Edges


Edges
Edges define how messages flow between executors in a workflow. They represent the 
connections in the workflow graph and determine the data flow paths. Edges can include 
conditions to control routing based on message contents.

The framework supports several edge patterns:

Type Description Use case
Direct Simple one-to-one connections Linear pipelines
Conditional Edges with conditions that determine when messages
flow

Binary routing 
(if/else)
Switch-Case Route to different executors based on conditions Multi-branch routing 
Multi-Selection (Fan-
out)

One executor sending messages to multiple targets Parallel processing

Fan-in Multiple executors sending to a single target Aggregation

The simplest form — connect two executors with no conditions:

C#

Collect messages from multiple sources into a single target:

C#

Edge Types

ﾉ Expand table

Direct Edges

WorkflowBuilder builder = new(sourceExecutor); 
builder.AddEdge(sourceExecutor, targetExecutor);
Fan-in Edges

builder.AddFanInBarrierEdge(sources: [ worker1, worker2, worker3 ], target: 


The sections below provide detailed tutorials for conditional, switch-case, and multi-selection 
edges.

Conditional edges allow your workflow to make routing decisions based on the content or 
properties of messages flowing through the workflow. This enables dynamic branching where 
different execution paths are taken based on runtime conditions.

You'll create an email processing workflow that demonstrates conditional routing:
A spam detection agent that analyzes incoming emails and returns structured JSON. 
Conditional edges that route emails to different handlers based on classification.
A legitimate email handler that drafts professional responses.
A spam handler that marks suspicious emails.
Shared state management to persist email data between workflow steps.

Conditional Edges

.NET 8.0 SDK or later .
Azure OpenAI service endpoint and deployment configured.
Azure CLI installed and authenticated (for Azure credential authentication). 
Basic understanding of C# and async programming.
A new console application.

First, install the required packages for your .NET project:

.NET CLI

aggregatorExecutor);

Conditional Edges

What You'll Build

Concepts Covered

Prerequisites

Install NuGet packages

dotnet add package Microsoft.Agents.AI.Workflows --prerelease
dotnet add package Microsoft.Agents.AI.Workflows.Generators --prerelease


The Microsoft.Agents.AI.Workflows.Generators package provides the source generator that 
registers [MessageHandler] methods in partial executor classes. Source generator packages 
don't flow transitively, so reference it directly in the project that defines the executors.

Start by defining the data structures that will flow through your workflow:

C#

dotnet add package Microsoft.Agents.AI.Foundry --prerelease

Define Data Models

using System.Text.Json.Serialization;
/// <summary>
/// Represents the result of spam detection. 
/// </summary>
public sealed class DetectionResult
{
    [JsonPropertyName("is_spam")] 
    public bool IsSpam { get; set; }
    [JsonPropertyName("reason")]
    public string Reason { get; set; } = string.Empty;
    // Email ID is generated by the executor, not the agent 
    [JsonIgnore]
    public string EmailId { get; set; } = string.Empty;
}
/// <summary>
/// Represents an email.
/// </summary>
internal sealed class Email
{
    [JsonPropertyName("email_id")]
    public string EmailId { get; set; } = string.Empty;
    [JsonPropertyName("email_content")]
    public string EmailContent { get; set; } = string.Empty;
}
/// <summary>
/// Represents the response from the email assistant. 
/// </summary>
public sealed class EmailResponse
{
    [JsonPropertyName("response")]
    public string Response { get; set; } = string.Empty;
}


The condition function evaluates the spam detection result to determine which path the workflow 
should take:

C#

This condition function:
Takes a bool expectedResult parameter (true for spam, false for non-spam)
Returns a function that can be used as an edge condition
Safely checks if the message is a DetectionResult and compares the IsSpam property

Set up the AI agents that will handle spam detection and email assistance:

C#

/// <summary>
/// Constants for shared state scopes.
/// </summary>
internal static class EmailStateConstants
{
    public const string EmailStateScope = "EmailState";
}
Create Condition Functions

/// <summary>
/// Creates a condition for routing messages based on the expected spam detection 
result.
/// </summary>
/// <param name="expectedResult">The expected spam detection result</param>
/// <returns>A function that evaluates whether a message meets the expected 
result</returns>
private static Func<object?, bool> GetCondition(bool expectedResult) =>
    detectionResult => detectionResult is DetectionResult result && result.IsSpam == 
expectedResult;

Create AI Agents

using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
/// <summary>
/// Creates a spam detection agent.
/// </summary>
/// <returns>A ChatClientAgent configured for spam detection</returns>
private static ChatClientAgent GetSpamDetectionAgent(IChatClient chatClient) =>


Create the workflow executors that handle different stages of email processing:

C#

    new(chatClient, new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            Instructions = "You are a spam detection assistant that identifies spam 
emails.",
            ResponseFormat = 
ChatResponseFormat.ForJsonSchema(AIJsonUtilities.CreateJsonSchema(typeof(DetectionResu 
lt)))
        }
    });
/// <summary>
/// Creates an email assistant agent.
/// </summary>
/// <returns>A ChatClientAgent configured for email assistance</returns>
private static ChatClientAgent GetEmailAssistantAgent(IChatClient chatClient) =>
    new(chatClient, new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            Instructions = "You are an email assistant that helps users draft 
professional responses to emails.",
            ResponseFormat = 
ChatResponseFormat.ForJsonSchema(AIJsonUtilities.CreateJsonSchema(typeof(EmailResponse 
)))
        }
    });
Implement Executors

using Microsoft.Agents.AI.Workflows; 
using System.Text.Json;
/// <summary>
/// Executor that detects spam using an AI agent.
/// </summary>
internal sealed partial class SpamDetectionExecutor : Executor
{
    private readonly AIAgent _spamDetectionAgent;
    public SpamDetectionExecutor(AIAgent spamDetectionAgent) : 
base("SpamDetectionExecutor")
    {
        this._spamDetectionAgent = spamDetectionAgent;
    }
    [MessageHandler]


    private async ValueTask<DetectionResult> HandleAsync(ChatMessage message, 
IWorkflowContext context, CancellationToken cancellationToken = default)
    {
        // Generate a random email ID and store the email content to shared state
        var newEmail = new Email 
        {
            EmailId = Guid.NewGuid().ToString("N"), 
            EmailContent = message.Text
        };
        await context.QueueStateUpdateAsync(newEmail.EmailId, newEmail, scopeName: 
EmailStateConstants.EmailStateScope);
        // Invoke the agent for spam detection
        var response = await this._spamDetectionAgent.RunAsync(message); 
        var detectionResult = JsonSerializer.Deserialize<DetectionResult>
(response.Text);
        detectionResult!.EmailId = newEmail.EmailId; 
        return detectionResult;
    }
}
/// <summary>
/// Executor that assists with email responses using an AI agent. 
/// </summary>
internal sealed partial class EmailAssistantExecutor : Executor
{
    private readonly AIAgent _emailAssistantAgent;
    public EmailAssistantExecutor(AIAgent emailAssistantAgent) : 
base("EmailAssistantExecutor")
    {
        this._emailAssistantAgent = emailAssistantAgent;
    }
    [MessageHandler]
    private async ValueTask<EmailResponse> HandleAsync(DetectionResult message, 
IWorkflowContext context, CancellationToken cancellationToken = default)
    {
        if (message.IsSpam)
        {
            throw new ArgumentException("This executor should only handle non-spam 
messages.");
        }
        // Retrieve the email content from shared state
        var email = await context.ReadStateAsync<Email>(message.EmailId, scopeName: 
EmailStateConstants.EmailStateScope)
            ?? throw new InvalidOperationException("Email not found.");
        // Invoke the agent to draft a response
        var response = await this._emailAssistantAgent.RunAsync(email.EmailContent); 
        var emailResponse = JsonSerializer.Deserialize<EmailResponse>(response.Text);
        return emailResponse!;


Now create the main program that builds and executes the workflow:

C#

    }
}
/// <summary>
/// Executor that sends emails.
/// </summary>
internal sealed partial class SendEmailExecutor : Executor
{
    public SendEmailExecutor() : base("SendEmailExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(EmailResponse message, IWorkflowContext 
context, CancellationToken cancellationToken = default) =>
        await context.YieldOutputAsync($"Email sent: {message.Response}");
}
/// <summary>
/// Executor that handles spam messages.
/// </summary>
internal sealed partial class HandleSpamExecutor : Executor
{
    public HandleSpamExecutor() : base("HandleSpamExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(DetectionResult message, IWorkflowContext 
context, CancellationToken cancellationToken = default)
    {
        if (message.IsSpam)
        {
            await context.YieldOutputAsync($"Email marked as spam: {message.Reason}"); 
        }
        else
        {
            throw new ArgumentException("This executor should only handle spam 
messages.");
        }
    }
}
Build the Workflow with Conditional Edges

using Microsoft.Extensions.AI;
public static class Program
{
    private static async Task Main() 
    {
        // Set up the Azure OpenAI client


        var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
            ?? throw new Exception("AZURE_OPENAI_ENDPOINT is not set."); 
        var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
        var chatClient = new AIProjectClient(new Uri(endpoint), new 
DefaultAzureCredential()) 
            
.GetProjectOpenAIClient().GetProjectResponsesClient().AsIChatClient(deploymentName);
        // Create agents
        AIAgent spamDetectionAgent = GetSpamDetectionAgent(chatClient); 
        AIAgent emailAssistantAgent = GetEmailAssistantAgent(chatClient);
        // Create executors
        var spamDetectionExecutor = new SpamDetectionExecutor(spamDetectionAgent);
        var emailAssistantExecutor = new EmailAssistantExecutor(emailAssistantAgent); 
        var sendEmailExecutor = new SendEmailExecutor();
        var handleSpamExecutor = new HandleSpamExecutor();
        // Build the workflow with conditional edges
        var workflow = new WorkflowBuilder(spamDetectionExecutor)
            // Non-spam path: route to email assistant when IsSpam = false 
            .AddEdge(spamDetectionExecutor, emailAssistantExecutor, condition: 
GetCondition(expectedResult: false)) 
            .AddEdge(emailAssistantExecutor, sendEmailExecutor)
            // Spam path: route to spam handler when IsSpam = true 
            .AddEdge(spamDetectionExecutor, handleSpamExecutor, condition: 
GetCondition(expectedResult: true)) 
            .WithOutputFrom(handleSpamExecutor, sendEmailExecutor)
            .Build();
        // Execute the workflow with sample spam email
        string emailContent = "Congratulations! You've won $1,000,000! Click here to 
claim your prize now!";
        StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, new 
ChatMessage(ChatRole.User, emailContent));
        await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
        await foreach (WorkflowEvent evt in 
run.WatchStreamAsync().ConfigureAwait(false))
        {
            if (evt is WorkflowOutputEvent outputEvent) 
            {
                Console.WriteLine($"{outputEvent}");
            }
        }
    }
}

２ Warning


1. Workflow Entry: The workflow starts with spamDetectionExecutor receiving a ChatMessage.
2. Spam Analysis: The spam detection agent analyzes the email and returns a structured
DetectionResult with IsSpam and Reason properties.
3. Conditional Routing: Based on the IsSpam value:
If spam ( IsSpam = true): Routes to HandleSpamExecutor using GetCondition(true) 
If legitimate ( IsSpam = false): Routes to EmailAssistantExecutor using
GetCondition(false)
4. Response Generation: For legitimate emails, the email assistant drafts a professional
response.
5. Final Output: The workflow yields either a spam notice or sends the drafted email response.

1. Type-Safe Conditions: The GetCondition method creates reusable condition functions that
safely evaluate message content.
2. Multiple Paths: A single executor can have multiple outgoing edges with different
conditions, enabling complex branching logic.
3. Shared State: Email data persists across executors using scoped state management,
allowing downstream executors to access original content.
4. Error Handling: Executors validate their inputs and throw meaningful exceptions when
receiving unexpected message types.
5. Clean Architecture: Each executor has a single responsibility, making the workflow
maintainable and testable.

DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
How It Works

Key Features of Conditional Edges

Running the Example


When you run this workflow with the sample spam email:

Try changing the email content to something legitimate:

C#

The workflow will route to the email assistant and generate a professional response instead.
This conditional routing pattern forms the foundation for building sophisticated workflows that 
can handle complex decision trees and business logic.

For the complete working implementation, see this sample in the Agent Framework repository.

The previous conditional edges example demonstrated two-way routing (spam vs. legitimate 
emails). However, many real-world scenarios require more sophisticated decision trees. Switch-
case edges provide a cleaner, more maintainable solution when you need to route to multiple 
destinations based on different conditions.

You'll extend the email processing workflow to handle three decision paths:
NotSpam → Email Assistant → Send Email
Spam → Handle Spam Executor
Uncertain → Handle Uncertain Executor (default case)
The key improvement is using the SwitchBuilder pattern instead of multiple individual 
conditional edges, making the workflow easier to understand and maintain as decision

Email marked as spam: This email contains common spam indicators including monetary 
prizes, urgency tactics, and suspicious links that are typical of phishing attempts.

string emailContent = "Hi, I wanted to follow up on our meeting yesterday and get your 
thoughts on the project proposal.";

Complete Implementation

Switch-Case Edges
Building on Conditional Edges

What You'll Build with Switch-Case


complexity grows.

Switch-Case Edges

Update your data models to support the three-way classification:

C#

Concepts Covered

Data Models for Switch-Case

/// <summary>
/// Represents the possible decisions for spam detection. 
/// </summary>
public enum SpamDecision
{
    NotSpam,
    Spam,
    Uncertain
}
/// <summary>
/// Represents the result of spam detection with enhanced decision support. 
/// </summary>
public sealed class DetectionResult
{
    [JsonPropertyName("spam_decision")] 
    [JsonConverter(typeof(JsonStringEnumConverter))] 
    public SpamDecision spamDecision { get; set; }
    [JsonPropertyName("reason")]
    public string Reason { get; set; } = string.Empty;
    // Email ID is generated by the executor, not the agent 
    [JsonIgnore]
    public string EmailId { get; set; } = string.Empty;
}
/// <summary>
/// Represents an email stored in shared state. 
/// </summary>
internal sealed class Email
{
    [JsonPropertyName("email_id")]
    public string EmailId { get; set; } = string.Empty;
    [JsonPropertyName("email_content")]
    public string EmailContent { get; set; } = string.Empty;
}


Create a reusable condition factory that generates predicates for each spam decision:

C#

This factory approach:
Reduces Code Duplication: One function generates all condition predicates 
Ensures Consistency: All conditions follow the same pattern
Simplifies Maintenance: Changes to condition logic happen in one place

Update the spam detection agent to be less confident and return three-way classifications:

C#

/// <summary>
/// Represents the response from the email assistant. 
/// </summary>
public sealed class EmailResponse
{
    [JsonPropertyName("response")]
    public string Response { get; set; } = string.Empty;
}
/// <summary>
/// Constants for shared state scopes.
/// </summary>
internal static class EmailStateConstants
{
    public const string EmailStateScope = "EmailState";
}
Condition Factory for Switch-Case

/// <summary>
/// Creates a condition for routing messages based on the expected spam detection 
result.
/// </summary>
/// <param name="expectedDecision">The expected spam detection decision</param> 
/// <returns>A function that evaluates whether a message meets the expected 
result</returns>
private static Func<object?, bool> GetCondition(SpamDecision expectedDecision) =>
    detectionResult => detectionResult is DetectionResult result && 
result.spamDecision == expectedDecision;

Enhanced AI Agent

/// <summary>
/// Creates a spam detection agent with enhanced uncertainty handling.


Implement executors that handle the three-way routing with shared state management:

C#

/// </summary>
/// <returns>A ChatClientAgent configured for three-way spam detection</returns> 
private static ChatClientAgent GetSpamDetectionAgent(IChatClient chatClient) =>
    new(chatClient, new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            Instructions = "You are a spam detection assistant that identifies spam 
emails. Be less confident in your assessments.",
            ResponseFormat = ChatResponseFormat.ForJsonSchema<DetectionResult>() 
        }
    });
/// <summary>
/// Creates an email assistant agent (unchanged from conditional edges example). 
/// </summary>
/// <returns>A ChatClientAgent configured for email assistance</returns>
private static ChatClientAgent GetEmailAssistantAgent(IChatClient chatClient) =>
    new(chatClient, new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            Instructions = "You are an email assistant that helps users draft 
responses to emails with professionalism.",
            ResponseFormat = ChatResponseFormat.ForJsonSchema<EmailResponse>() 
        }
    });
Workflow Executors with Enhanced Routing

/// <summary>
/// Executor that detects spam using an AI agent with three-way classification. 
/// </summary>
internal sealed partial class SpamDetectionExecutor : Executor
{
    private readonly AIAgent _spamDetectionAgent;
    public SpamDetectionExecutor(AIAgent spamDetectionAgent) : 
base("SpamDetectionExecutor")
    {
        this._spamDetectionAgent = spamDetectionAgent;
    }
    [MessageHandler]
    private async ValueTask<DetectionResult> HandleAsync(ChatMessage message, 
IWorkflowContext context, CancellationToken cancellationToken = default)
    {
        // Generate a random email ID and store the email content in shared state


        var newEmail = new Email 
        {
            EmailId = Guid.NewGuid().ToString("N"), 
            EmailContent = message.Text
        };
        await context.QueueStateUpdateAsync(newEmail.EmailId, newEmail, scopeName: 
EmailStateConstants.EmailStateScope);
        // Invoke the agent for enhanced spam detection
        var response = await this._spamDetectionAgent.RunAsync(message); 
        var detectionResult = JsonSerializer.Deserialize<DetectionResult>
(response.Text);
        detectionResult!.EmailId = newEmail.EmailId; 
        return detectionResult;
    }
}
/// <summary>
/// Executor that assists with email responses using an AI agent. 
/// </summary>
internal sealed partial class EmailAssistantExecutor : Executor
{
    private readonly AIAgent _emailAssistantAgent;
    public EmailAssistantExecutor(AIAgent emailAssistantAgent) : 
base("EmailAssistantExecutor")
    {
        this._emailAssistantAgent = emailAssistantAgent;
    }
    [MessageHandler]
    private async ValueTask<EmailResponse> HandleAsync(DetectionResult message, 
IWorkflowContext context, CancellationToken cancellationToken = default)
    {
        if (message.spamDecision == SpamDecision.Spam)
        {
            throw new ArgumentException("This executor should only handle non-spam 
messages.");
        }
        // Retrieve the email content from shared state
        var email = await context.ReadStateAsync<Email>(message.EmailId, scopeName: 
EmailStateConstants.EmailStateScope);
        // Invoke the agent to draft a response
        var response = await this._emailAssistantAgent.RunAsync(email!.EmailContent); 
        var emailResponse = JsonSerializer.Deserialize<EmailResponse>(response.Text);
        return emailResponse!;
    }
}
/// <summary>
/// Executor that sends emails.


/// </summary>
internal sealed partial class SendEmailExecutor : Executor
{
    public SendEmailExecutor() : base("SendEmailExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(EmailResponse message, IWorkflowContext 
context, CancellationToken cancellationToken = default) =>
        await context.YieldOutputAsync($"Email sent: 
{message.Response}").ConfigureAwait(false);
}
/// <summary>
/// Executor that handles spam messages.
/// </summary>
internal sealed partial class HandleSpamExecutor : Executor
{
    public HandleSpamExecutor() : base("HandleSpamExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(DetectionResult message, IWorkflowContext 
context, CancellationToken cancellationToken = default)
    {
        if (message.spamDecision == SpamDecision.Spam)
        {
            await context.YieldOutputAsync($"Email marked as spam: 
{message.Reason}").ConfigureAwait(false);
        }
        else
        {
            throw new ArgumentException("This executor should only handle spam 
messages.");
        }
    }
}
/// <summary>
/// Executor that handles uncertain emails requiring manual review. 
/// </summary>
internal sealed partial class HandleUncertainExecutor : Executor
{
    public HandleUncertainExecutor() : base("HandleUncertainExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(DetectionResult message, IWorkflowContext 
context, CancellationToken cancellationToken = default)
    {
        if (message.spamDecision == SpamDecision.Uncertain)
        {
            var email = await context.ReadStateAsync<Email>(message.EmailId, 
scopeName: EmailStateConstants.EmailStateScope);
            await context.YieldOutputAsync($"Email marked as uncertain: 
{message.Reason}. Email content: {email?.EmailContent}");
        }
        else


Replace multiple conditional edges with the cleaner switch-case pattern:

C#

        {
            throw new ArgumentException("This executor should only handle uncertain 
spam decisions.");
        }
    }
}
Build Workflow with Switch-Case Pattern

public static class Program
{
    private static async Task Main() 
    {
        // Set up the Azure OpenAI client
        var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ?? 
throw new Exception("AZURE_OPENAI_ENDPOINT is not set.");
        var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
        var chatClient = new AIProjectClient(new Uri(endpoint), new 
DefaultAzureCredential())
            .GetProjectOpenAIClient()
            .GetProjectResponsesClient()
            .AsIChatClient(deploymentName);
        // Create agents
        AIAgent spamDetectionAgent = GetSpamDetectionAgent(chatClient); 
        AIAgent emailAssistantAgent = GetEmailAssistantAgent(chatClient);
        // Create executors
        var spamDetectionExecutor = new SpamDetectionExecutor(spamDetectionAgent);
        var emailAssistantExecutor = new EmailAssistantExecutor(emailAssistantAgent); 
        var sendEmailExecutor = new SendEmailExecutor();
        var handleSpamExecutor = new HandleSpamExecutor();
        var handleUncertainExecutor = new HandleUncertainExecutor();
        // Build the workflow using switch-case for cleaner three-way routing 
        WorkflowBuilder builder = new(spamDetectionExecutor); 
        builder.AddSwitch(spamDetectionExecutor, switchBuilder =>
            switchBuilder
            .AddCase(
                GetCondition(expectedDecision: SpamDecision.NotSpam), 
                emailAssistantExecutor
            )
            .AddCase(
                GetCondition(expectedDecision: SpamDecision.Spam), 
                handleSpamExecutor
            )
            .WithDefault(


1. Cleaner Syntax: The SwitchBuilder provides a more readable alternative to multiple
conditional edges
2. Ordered Evaluation: Cases are evaluated sequentially, stopping at the first match
3. Guaranteed Routing: The WithDefault() method ensures messages never get stuck 
4. Better Maintainability: Adding new cases requires minimal changes to the workflow
structure
5. Type Safety: Each executor validates its input to catch routing errors early

Before (Conditional Edges):

C#

                handleUncertainExecutor
            )
        )
        // After the email assistant writes a response, it will be sent to the send 
email executor
        .AddEdge(emailAssistantExecutor, sendEmailExecutor) 
        .WithOutputFrom(handleSpamExecutor, sendEmailExecutor, 
handleUncertainExecutor);
        var workflow = builder.Build();
        // Read an email from a text file (use ambiguous content for demonstration) 
        string email = Resources.Read("ambiguous_email.txt");
        // Execute the workflow
        StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, new 
ChatMessage(ChatRole.User, email));
        await run.TrySendMessageAsync(new TurnToken(emitEvents: true)); 
        await foreach (WorkflowEvent evt in 
run.WatchStreamAsync().ConfigureAwait(false))
        {
            if (evt is WorkflowOutputEvent outputEvent) 
            {
                Console.WriteLine($"{outputEvent}");
            }
        }
    }
}
Switch-Case Benefits

Pattern Comparison

var workflow = new WorkflowBuilder(spamDetectionExecutor) 
    .AddEdge(spamDetectionExecutor, emailAssistantExecutor, condition: 
GetCondition(expectedResult: false))


After (Switch-Case):

C#

The switch-case pattern scales much better as the number of routing decisions grows, and the 
default case provides a safety net for unexpected values.

When you run this workflow with ambiguous email content:

text

Try changing the email content to something clearly spam or clearly legitimate to see the 
different routing paths in action.

For the complete working implementation, see this sample in the Agent Framework repository.

While switch-case edges route messages to exactly one destination, real-world workflows often 
need to trigger multiple parallel operations based on data characteristics. Partitioned edges

    .AddEdge(spamDetectionExecutor, handleSpamExecutor, condition: 
GetCondition(expectedResult: true))
    // No clean way to handle a third case 
    .WithOutputFrom(handleSpamExecutor, sendEmailExecutor) 
    .Build();

WorkflowBuilder builder = new(spamDetectionExecutor); 
builder.AddSwitch(spamDetectionExecutor, switchBuilder =>
    switchBuilder
    .AddCase(GetCondition(SpamDecision.NotSpam), emailAssistantExecutor) 
    .AddCase(GetCondition(SpamDecision.Spam), handleSpamExecutor) 
    .WithDefault(handleUncertainExecutor)  // Clean default case
)
// Continue building the rest of the workflow

Running the Example

Email marked as uncertain: This email contains promotional language but might be from 
a legitimate business contact, requiring human review for proper classification.

Complete Implementation

Multi-Selection Edges
Beyond Switch-Case: Multi-Selection Routing


(implemented as fan-out edges with partitioners) enable sophisticated fan-out patterns where a 
single message can activate multiple downstream executors simultaneously.

Building on the switch-case example, you'll create an enhanced email processing system that 
demonstrates sophisticated routing logic:
Spam emails → Single spam handler (like switch-case)
Legitimate emails → Always trigger email assistant + Conditionally trigger summarizer for 
long emails
Uncertain emails → Single uncertain handler (like switch-case)
Database persistence → Triggered for both short emails and summarized long emails
This pattern enables parallel processing pipelines that adapt to content characteristics.

Fan-out Edges

Extend the data models to support email length analysis and summarization:

C#

Advanced Email Processing Workflow

Concepts Covered

Data Models for Multi-Selection

/// <summary>
/// Represents the result of enhanced email analysis with additional metadata. 
/// </summary>
public sealed class AnalysisResult
{
    [JsonPropertyName("spam_decision")] 
    [JsonConverter(typeof(JsonStringEnumConverter))] 
    public SpamDecision spamDecision { get; set; }
    [JsonPropertyName("reason")]
    public string Reason { get; set; } = string.Empty;
    // Additional properties for sophisticated routing 
    [JsonIgnore]
    public int EmailLength { get; set; }
    [JsonIgnore]
    public string EmailSummary { get; set; } = string.Empty;
    [JsonIgnore]
    public string EmailId { get; set; } = string.Empty;


The target assigner function determines which executors should receive each message:

C#

}
/// <summary>
/// Represents the response from the email assistant. 
/// </summary>
public sealed class EmailResponse
{
    [JsonPropertyName("response")]
    public string Response { get; set; } = string.Empty;
}
/// <summary>
/// Represents the response from the email summary agent. 
/// </summary>
public sealed class EmailSummary
{
    [JsonPropertyName("summary")]
    public string Summary { get; set; } = string.Empty;
}
/// <summary>
/// A custom workflow event for database operations.
/// </summary>
internal sealed class DatabaseEvent(string message) : WorkflowEvent(message) { }
/// <summary>
/// Constants for email processing thresholds. 
/// </summary>
public static class EmailProcessingConstants
{
    public const int LongEmailThreshold = 100;
}
Target Assigner Function: The Heart of Multi-Selection

/// <summary>
/// Creates a target assigner for routing messages based on the analysis result. 
/// </summary>
/// <returns>A function that takes an analysis result and returns the target 
partitions.</returns>
private static Func<AnalysisResult?, int, IEnumerable<int>> GetTargetAssigner()
{
    return (analysisResult, targetCount) => 
    {
        if (analysisResult is not null) 
        {
            if (analysisResult.spamDecision == SpamDecision.Spam) 
            {


1. Dynamic Target Selection: Returns a list of executor indices to activate
2. Content-Aware Routing: Makes decisions based on message properties like email length 
3. Parallel Processing: Multiple targets can execute simultaneously
4. Conditional Logic: Complex branching based on multiple criteria

Implement executors that handle the advanced analysis and routing:

C#

                return [0]; // Route only to spam handler (index 0) 
            }
            else if (analysisResult.spamDecision == SpamDecision.NotSpam) 
            {
                // Always route to email assistant (index 1)
                List<int> targets = [1];
                // Conditionally add summarizer for long emails (index 2) 
                if (analysisResult.EmailLength > 
EmailProcessingConstants.LongEmailThreshold)
                {
                    targets.Add(2);
                }
                return targets;
            }
            else // Uncertain
            {
                return [3]; // Route only to uncertain handler (index 3) 
            }
        }
        throw new ArgumentException("Invalid analysis result."); 
    };
}
Key Features of the Target Assigner Function

Enhanced Workflow Executors

/// <summary>
/// Executor that analyzes emails using an AI agent with enhanced analysis. 
/// </summary>
internal sealed partial class EmailAnalysisExecutor : Executor
{
    private readonly AIAgent _emailAnalysisAgent;
    public EmailAnalysisExecutor(AIAgent emailAnalysisAgent) : 
base("EmailAnalysisExecutor")
    {
        this._emailAnalysisAgent = emailAnalysisAgent;
    }


    [MessageHandler]
    private async ValueTask<AnalysisResult> HandleAsync(ChatMessage message, 
IWorkflowContext context, CancellationToken cancellationToken = default)
    {
        // Generate a random email ID and store the email content
        var newEmail = new Email 
        {
            EmailId = Guid.NewGuid().ToString("N"), 
            EmailContent = message.Text
        };
        await context.QueueStateUpdateAsync(newEmail.EmailId, newEmail, scopeName: 
EmailStateConstants.EmailStateScope);
        // Invoke the agent for enhanced analysis
        var response = await this._emailAnalysisAgent.RunAsync(message); 
        var analysisResult = JsonSerializer.Deserialize<AnalysisResult>
(response.Text);
        // Enrich with metadata for routing decisions 
        analysisResult!.EmailId = newEmail.EmailId; 
        analysisResult.EmailLength = newEmail.EmailContent.Length;
        return analysisResult;
    }
}
/// <summary>
/// Executor that assists with email responses using an AI agent. 
/// </summary>
internal sealed partial class EmailAssistantExecutor : Executor
{
    private readonly AIAgent _emailAssistantAgent;
    public EmailAssistantExecutor(AIAgent emailAssistantAgent) : 
base("EmailAssistantExecutor")
    {
        this._emailAssistantAgent = emailAssistantAgent;
    }
    [MessageHandler]
    private async ValueTask<EmailResponse> HandleAsync(AnalysisResult message, 
IWorkflowContext context, CancellationToken cancellationToken = default)
    {
        if (message.spamDecision == SpamDecision.Spam)
        {
            throw new ArgumentException("This executor should only handle non-spam 
messages.");
        }
        // Retrieve the email content from shared state
        var email = await context.ReadStateAsync<Email>(message.EmailId, scopeName: 
EmailStateConstants.EmailStateScope);
        // Invoke the agent to draft a response


        var response = await this._emailAssistantAgent.RunAsync(email!.EmailContent); 
        var emailResponse = JsonSerializer.Deserialize<EmailResponse>(response.Text);
        return emailResponse!;
    }
}
/// <summary>
/// Executor that summarizes emails using an AI agent for long emails. 
/// </summary>
internal sealed partial class EmailSummaryExecutor : Executor
{
    private readonly AIAgent _emailSummaryAgent;
    public EmailSummaryExecutor(AIAgent emailSummaryAgent) : 
base("EmailSummaryExecutor")
    {
        this._emailSummaryAgent = emailSummaryAgent;
    }
    [MessageHandler]
    private async ValueTask<AnalysisResult> HandleAsync(AnalysisResult message, 
IWorkflowContext context, CancellationToken cancellationToken = default)
    {
        // Read the email content from shared state
        var email = await context.ReadStateAsync<Email>(message.EmailId, scopeName: 
EmailStateConstants.EmailStateScope);
        // Generate summary for long emails
        var response = await this._emailSummaryAgent.RunAsync(email!.EmailContent); 
        var emailSummary = JsonSerializer.Deserialize<EmailSummary>(response.Text);
        // Enrich the analysis result with the summary 
        message.EmailSummary = emailSummary!.Summary;
        return message;
    }
}
/// <summary>
/// Executor that sends emails.
/// </summary>
internal sealed partial class SendEmailExecutor : Executor
{
    public SendEmailExecutor() : base("SendEmailExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(EmailResponse message, IWorkflowContext 
context, CancellationToken cancellationToken = default) =>
        await context.YieldOutputAsync($"Email sent: {message.Response}");
}
/// <summary>
/// Executor that handles spam messages. 
/// </summary>


internal sealed partial class HandleSpamExecutor : Executor
{
    public HandleSpamExecutor() : base("HandleSpamExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(AnalysisResult message, IWorkflowContext 
context, CancellationToken cancellationToken = default)
    {
        if (message.spamDecision == SpamDecision.Spam)
        {
            await context.YieldOutputAsync($"Email marked as spam: {message.Reason}"); 
        }
        else
        {
            throw new ArgumentException("This executor should only handle spam 
messages.");
        }
    }
}
/// <summary>
/// Executor that handles uncertain messages requiring manual review. 
/// </summary>
internal sealed partial class HandleUncertainExecutor : Executor
{
    public HandleUncertainExecutor() : base("HandleUncertainExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(AnalysisResult message, IWorkflowContext 
context, CancellationToken cancellationToken = default)
    {
        if (message.spamDecision == SpamDecision.Uncertain)
        {
            var email = await context.ReadStateAsync<Email>(message.EmailId, 
scopeName: EmailStateConstants.EmailStateScope);
            await context.YieldOutputAsync($"Email marked as uncertain: 
{message.Reason}. Email content: {email?.EmailContent}");
        }
        else
        {
            throw new ArgumentException("This executor should only handle uncertain 
spam decisions.");
        }
    }
}
/// <summary>
/// Executor that handles database access with custom events. 
/// </summary>
internal sealed partial class DatabaseAccessExecutor : Executor
{
    public DatabaseAccessExecutor() : base("DatabaseAccessExecutor") { }
    [MessageHandler]
    private async ValueTask HandleAsync(AnalysisResult message, IWorkflowContext 


Create agents for analysis, assistance, and summarization:

C#

context, CancellationToken cancellationToken = default)
    {
        // Simulate database operations
        await context.ReadStateAsync<Email>(message.EmailId, scopeName: 
EmailStateConstants.EmailStateScope);
        await Task.Delay(100); // Simulate database access delay
        // Emit custom database event for monitoring
        await context.AddEventAsync(new DatabaseEvent($"Email {message.EmailId} saved 
to database."));
    }
}
Enhanced AI Agents

/// <summary>
/// Create an enhanced email analysis agent.
/// </summary>
/// <returns>A ChatClientAgent configured for comprehensive email analysis</returns> 
private static ChatClientAgent GetEmailAnalysisAgent(IChatClient chatClient) =>
    new(chatClient, new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            Instructions = "You are a spam detection assistant that identifies spam 
emails.",
            ResponseFormat = ChatResponseFormat.ForJsonSchema<AnalysisResult>() 
        }
    });
/// <summary>
/// Creates an email assistant agent.
/// </summary>
/// <returns>A ChatClientAgent configured for email assistance</returns>
private static ChatClientAgent GetEmailAssistantAgent(IChatClient chatClient) =>
    new(chatClient, new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            Instructions = "You are an email assistant that helps users draft 
responses to emails with professionalism.",
            ResponseFormat = ChatResponseFormat.ForJsonSchema<EmailResponse>() 
        }
    });
/// <summary>
/// Creates an agent that summarizes emails. 
/// </summary>


Construct the workflow with sophisticated routing and parallel processing:

C#

/// <returns>A ChatClientAgent configured for email summarization</returns> 
private static ChatClientAgent GetEmailSummaryAgent(IChatClient chatClient) =>
    new(chatClient, new ChatClientAgentOptions 
    {
        ChatOptions = new()
        {
            Instructions = "You are an assistant that helps users summarize emails.", 
            ResponseFormat = ChatResponseFormat.ForJsonSchema<EmailSummary>()
        }
    });
Multi-Selection Workflow Construction

public static class Program
{
    private static async Task Main() 
    {
        // Set up the Azure OpenAI client
        var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ?? 
throw new Exception("AZURE_OPENAI_ENDPOINT is not set.");
        var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
        var chatClient = new AIProjectClient(new Uri(endpoint), new 
DefaultAzureCredential())
            .GetProjectOpenAIClient()
            .GetProjectResponsesClient()
            .AsIChatClient(deploymentName);
        // Create agents
        AIAgent emailAnalysisAgent = GetEmailAnalysisAgent(chatClient); 
        AIAgent emailAssistantAgent = GetEmailAssistantAgent(chatClient); 
        AIAgent emailSummaryAgent = GetEmailSummaryAgent(chatClient);
        // Create executors
        var emailAnalysisExecutor = new EmailAnalysisExecutor(emailAnalysisAgent);
        var emailAssistantExecutor = new EmailAssistantExecutor(emailAssistantAgent); 
        var emailSummaryExecutor = new EmailSummaryExecutor(emailSummaryAgent);
        var sendEmailExecutor = new SendEmailExecutor();
        var handleSpamExecutor = new HandleSpamExecutor();
        var handleUncertainExecutor = new HandleUncertainExecutor();
        var databaseAccessExecutor = new DatabaseAccessExecutor();
        // Build the workflow with multi-selection fan-out 
        WorkflowBuilder builder = new(emailAnalysisExecutor); 
        builder.AddFanOutEdge(
            emailAnalysisExecutor,
            targets: [
                handleSpamExecutor,        // Index 0: Spam handler


Switch-Case Pattern (Previous):

                emailAssistantExecutor,    // Index 1: Email assistant (always for 
NotSpam)
                emailSummaryExecutor,      // Index 2: Summarizer (conditionally for 
long NotSpam)
                handleUncertainExecutor,   // Index 3: Uncertain handler 
            ],
            targetSelector: GetTargetAssigner()
        )
        // Email assistant branch 
        .AddEdge(emailAssistantExecutor, sendEmailExecutor)
        // Database persistence: conditional routing 
        .AddEdge<AnalysisResult>(
            emailAnalysisExecutor,
            databaseAccessExecutor,
            condition: analysisResult => analysisResult?.EmailLength <= 
EmailProcessingConstants.LongEmailThreshold) // Short emails
        .AddEdge(emailSummaryExecutor, databaseAccessExecutor) // Long emails with 
summary
        .WithOutputFrom(handleUncertainExecutor, handleSpamExecutor, 
sendEmailExecutor);
        var workflow = builder.Build();
        // Read a moderately long email to trigger both assistant and summarizer 
        string email = Resources.Read("email.txt");
        // Execute the workflow with custom event handling
        StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, new 
ChatMessage(ChatRole.User, email));
        await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
        await foreach (WorkflowEvent evt in 
run.WatchStreamAsync().ConfigureAwait(false))
        {
            if (evt is WorkflowOutputEvent outputEvent) 
            {
                Console.WriteLine($"Output: {outputEvent}");
            }
            if (evt is DatabaseEvent databaseEvent) 
            {
                Console.WriteLine($"Database: {databaseEvent}"); 
            }
        }
    }
}
Pattern Comparison: Multi-Selection vs. Switch-Case


C#

Multi-Selection Pattern:

C#

1. Parallel Processing: Multiple branches can execute simultaneously
2. Conditional Fan-out: Number of targets varies based on content
3. Content-Aware Routing: Decisions based on message properties, not just type 
4. Efficient Resource Usage: Only necessary branches are activated
5. Complex Business Logic: Supports sophisticated routing scenarios

When you run this workflow with a long email:

text

When you run with a short email, the summarizer is skipped:

text

// One input → exactly one output 
builder.AddSwitch(spamDetectionExecutor, switchBuilder =>
    switchBuilder
    .AddCase(GetCondition(SpamDecision.NotSpam), emailAssistantExecutor) 
    .AddCase(GetCondition(SpamDecision.Spam), handleSpamExecutor) 
    .WithDefault(handleUncertainExecutor)
)

// One input → one or more outputs (dynamic fan-out) 
builder.AddFanOutEdge(
    emailAnalysisExecutor,
    targets: [handleSpamExecutor, emailAssistantExecutor, emailSummaryExecutor, 
handleUncertainExecutor],
    targetSelector: GetTargetAssigner() // Returns list of target indices
)
Key Advantages of Multi-Selection Edges

Running the Multi-Selection Example

Output: Email sent: [Professional response generated by AI] 
Database: Email abc123 saved to database.

Output: Email sent: [Professional response generated by AI] 
Database: Email def456 saved to database.


Email Systems: Route to reply assistant + archive + analytics (conditionally)
Content Processing: Trigger transcription + translation + analysis (based on content type) 
Order Processing: Route to fulfillment + billing + notifications (based on order properties) 
Data Pipelines: Trigger different analytics flows based on data characteristics

For the complete working implementation, see this sample in the Agent Framework repository.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/15/2026

Real-World Use Cases

Multi-Selection Complete Implementation

Next Steps
Events


Events
The workflow event system provides observability into workflow execution. Events are emitted at 
key points during execution and can be consumed in real-time via streaming.

C#

C#

Built-in Event Types

// Workflow lifecycle events
WorkflowStartedEvent     // Workflow execution begins 
WorkflowOutputEvent      // Workflow outputs data 
WorkflowErrorEvent       // Workflow encounters an error 
WorkflowWarningEvent     // Workflow encountered a warning
// Executor events
ExecutorInvokedEvent     // Executor starts processing 
ExecutorCompletedEvent   // Executor finishes processing 
ExecutorFailedEvent      // Executor encounters an error 
AgentResponseEvent       // An agent run produces output 
AgentResponseUpdateEvent // An agent run produces a streaming update
// Superstep events
SuperStepStartedEvent    // Superstep begins 
SuperStepCompletedEvent  // Superstep completes
// Request events
RequestInfoEvent         // A request is issued

７ Note
When agents use approval-required tools, RequestInfoEvent typically carries a 
ToolApprovalRequestContent payload for tool calls that require human approval. See
Human-in-the-Loop for details on handling these events.
Consuming Events

using Microsoft.Agents.AI.Workflows;
await foreach (WorkflowEvent evt in run.WatchStreamAsync())
{
    switch (evt)


Custom events let executors emit domain-specific signals during workflow execution tailored to 
your application's needs. Some example use cases include:
Track progress — report intermediate steps so callers can show status updates.
Emit diagnostics — surface warnings, metrics, or debug information without changing the 
workflow output.
Relay domain data — push structured payloads (e.g., database writes, tool calls) to listeners 
in real time.

Define a custom event by subclassing WorkflowEvent. The base constructor accepts an optional
object? data payload that is exposed through the Data property.

C#

    {
        case ExecutorInvokedEvent invoke:
            Console.WriteLine($"Starting {invoke.ExecutorId}"); 
            break;
        case ExecutorCompletedEvent complete:
            Console.WriteLine($"Completed {complete.ExecutorId}: {complete.Data}");
            break;
        case WorkflowOutputEvent output: 
            Console.WriteLine($"Workflow output: {output.Data}");
            return;
        case WorkflowErrorEvent error:
            Console.WriteLine($"Workflow error: {error.Exception}");
            return;
    }
}
Custom Events

Defining Custom Events

using Microsoft.Agents.AI.Workflows;
// Simple event with a string payload
internal sealed class ProgressEvent(string step) : WorkflowEvent(step) { }
// Event with a structured payload
internal sealed class MetricsEvent(MetricsData metrics) : WorkflowEvent(metrics) { }
Emitting Custom Events


Emit custom events from an executor's message handler by calling AddEventAsync on the
IWorkflowContext:

C#

Use pattern matching to filter for your custom event type in the event stream:

C#

Related topics:

using Microsoft.Agents.AI.Workflows;
internal sealed class ProgressEvent(string step) : WorkflowEvent(step) { }
internal sealed partial class CustomExecutor() : Executor("CustomExecutor")
{
    [MessageHandler]
    private async ValueTask HandleAsync(string message, IWorkflowContext context) 
    {
        await context.AddEventAsync(new ProgressEvent("Validating input"));
        // Executor logic...
        await context.AddEventAsync(new ProgressEvent("Processing complete")); 
    }
}
Consuming Custom Events

await foreach (WorkflowEvent evt in run.WatchStreamAsync())
{
    switch (evt)
    {
        case ProgressEvent progress:
            Console.WriteLine($"Progress: {progress.Data}"); 
            break;
        case WorkflowOutputEvent output: 
            Console.WriteLine($"Done: {output.Data}");
            return;
    }
}
Next steps
Workflow Builder & Execution


Agents in Workflows 
State Management 
Checkpoints & Resuming 
Observability
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026


Microsoft Agent Framework Workflows 
- State
This document provides an overview of State in the Microsoft Agent Framework Workflow 
system.

State allows multiple executors within a workflow to access and modify common data. This 
feature is essential for scenarios where different parts of the workflow need to share information 
where direct message passing is not feasible or efficient.

QueueStateUpdateAsync and ReadStateAsync are both scope-aware:
If scopeName is null, the executor's private default scope is used.
If scopeName is set (for example, "SharedResponse"), the value is written to a shared scope 
that any executor can read when using the same scope name.
Visibility timing follows superstep rules:
The executor that calls QueueStateUpdateAsync can read the updated value immediately in 
the same handler.
Other executors see that update starting in the next superstep.
To share state across executors, use the same non-null scope name in both write and read calls:

C#

Overview

State Visibility and Scope Behavior

private const string SharedScope = "SharedResponse";
await context.QueueStateUpdateAsync("Response", blanketResponse, scopeName: 
SharedScope, cancellationToken);
var finalResponse = await context.ReadStateAsync<string>("Response", scopeName: 
SharedScope, cancellationToken);
Writing to State


C#

C#

using Microsoft.Agents.AI.Workflows;
internal sealed class FileReadExecutor() : Executor<string, string> 
("FileReadExecutor")
{
    public override async ValueTask<string> HandleAsync(
        string message,
        IWorkflowContext context,
        CancellationToken cancellationToken = default)
    {
        // Read file content from embedded resource
        string fileContent = File.ReadAllText(message);
        // Store file content in a shared state for access by other executors 
        string fileID = Guid.NewGuid().ToString("N");
        await context.QueueStateUpdateAsync(fileID, fileContent, scopeName: 
"FileContent", cancellationToken);
        return fileID;
    }
}
Accessing State

using Microsoft.Agents.AI.Workflows;
internal sealed class WordCountingExecutor() : Executor<string, int> 
("WordCountingExecutor")
{
    public override async ValueTask<int> HandleAsync(
        string message,
        IWorkflowContext context,
        CancellationToken cancellationToken = default)
    {
        // Retrieve the file content from the shared state
        var fileContent = await context.ReadStateAsync<string>(message, scopeName: 
"FileContent", cancellationToken)
            ?? throw new InvalidOperationException("File content state not found");
        return fileContent.Split([' ', '\n', '\r'], 
StringSplitOptions.RemoveEmptyEntries).Length;
    }
}
State Isolation


In real-world applications, properly managing state is critical when handling multiple tasks or 
requests. Without proper isolation, shared state between different workflow executions can lead 
to unexpected behavior, data corruption, and race conditions. This section explains how to ensure 
state isolation within Microsoft Agent Framework Workflows, providing insights into best
practices and common pitfalls.

Workflows are created by workflow builders. Workflow builders are generally considered mutable, 
where one can add, modify start executor or other configurations after the builder is created or 
even after a workflow has been built. On the other hand, workflows are immutable in that once a 
workflow is built, it cannot be modified (no public API to modify a workflow).
This distinction is important because it affects how state is managed across different workflow 
executions. It is not recommended to reuse a single workflow instance for multiple tasks or 
requests, as this can lead to unintended state sharing. Instead, it is recommended to create a new 
workflow instance from the builder for each task or request to ensure proper state isolation and 
thread safety.

When executor instances are created once and shared across multiple workflow builds, their 
internal state is shared across all workflow executions. This can lead to issues if an executor 
contains mutable state that should be isolated per workflow. To ensure proper state isolation and 
thread safety, wrap executor instantiation and workflow building inside a helper method so that 
each call produces fresh, independent instances.
Coming soon...

If you need to share executor instances across workflow runs — for example, when executor 
construction is expensive or when a workflow is exposed as an agent — stateful executors must

Mutable Workflow Builders vs Immutable Workflows

Ensuring State Isolation with Helper Methods

 Tip
To ensure proper state isolation and thread safety, also make sure that executor instances 
created inside the helper method do not share external mutable state.
Resetting Shared Executors


implement IResettableExecutor. This interface provides a ResetAsync() method that the 
workflow runtime calls automatically between runs to clear stale state.
For details on when and how to implement IResettableExecutor, see Resettable Executors.

Agent context is managed via agent threads. By default, each agent in a workflow will get its own 
thread unless the agent is managed by a custom executor. For more information, refer to 
Working with Agents.
Agent threads are persisted across workflow runs. This means that if an agent is invoked in the 
first run of a workflow, content generated by the agent will be available in subsequent runs of the 
same workflow instance. While this can be useful for maintaining continuity within a single task, it 
can also lead to unintended state sharing if the same workflow instance is reused for different 
tasks or requests. To ensure each task has isolated agent state, wrap agent and workflow creation 
inside a helper method so that each call produces new agent instances with their own threads.
Coming soon...

State isolation in Microsoft Agent Framework Workflows can be effectively managed by wrapping 
executor and agent instantiation along with workflow building inside helper methods. By calling 
the helper method each time you need a new workflow, you ensure each instance has fresh, 
independent state and avoid unintended state sharing between different workflow executions.

Learn how to create checkpoints and resume from them. 
Learn how to monitor workflows.
Learn how to visualize workflows.
）Note: The author created this article with assistance from AI. Learn more

Last updated on 09/24/2026

Agent State Management

Summary

Next Steps


Agent Executor
When you add an AI agent to a workflow, it needs to be wrapped in an executor so the workflow 
engine can route messages to it, manage its session state, and handle its output. The Agent 
Executor is the built-in executor that handles this adaptation.

The Agent Executor bridges the gap between the agent abstraction and the workflow execution 
model. It:
Receives typed messages from the workflow graph and forwards them to the underlying 
agent.
Manages the agent's session and conversation state between runs.
Adapts its behavior based on the workflow execution mode (streaming or non-streaming). 
Yields output events ( AgentResponse or AgentResponseUpdate) to the workflow caller for 
observation.
Sends messages to connected downstream executors for continued processing within the 
graph.
Supports checkpointing for long-running workflows.

In C#, the workflow engine internally creates an AIAgentHostExecutor for each AIAgent added to 
a workflow. This specialized executor extends ChatProtocolExecutor and uses a turn token 
pattern:
1. Message caching — as messages arrive from other executors, the agent executor collects 
them. If ForwardIncomingMessages is enabled (the default), the incoming messages are also
forwarded to downstream executors.
2. Turn token trigger — the agent processes its cached messages only after receiving a
TurnToken.
3. Agent invocation — the executor calls RunAsync (non-streaming) or RunStreamingAsync
(streaming) on the underlying agent.
4. Output yielding — if streaming events are enabled, each incremental AgentResponseUpdate
is yielded as a workflow output. If EmitAgentResponseEvents is enabled, the aggregated
AgentResponse is also yielded as a workflow output.

Overview

How It Works


5. Downstream messaging — the agent's response messages are sent to connected
downstream executors.
6. Turn token pass-through — after completing its turn, the executor sends a new TurnToken
downstream so that the next agent in the chain can begin processing.

When you pass an AIAgent to WorkflowBuilder, the framework automatically wraps it in an
AIAgentBinding, which creates the underlying AIAgentHostExecutor. You do not need to 
instantiate the agent executor directly.

C#

You can also use the helper methods on AgentWorkflowBuilder for common patterns:

C#

To customize how the agent executor behaves, use BindAsExecutor with AIAgentHostOptions:

C#

 Tip
Some scenarios may require a more specialized agent executor; for example, handoff 
orchestrations use a dedicated HandoffAgentExecutor with custom routing logic.
Implicit vs Explicit Creation

AIAgent writerAgent = /* create your agent */; 
AIAgent reviewerAgent = /* create your agent */;
// Agents are automatically wrapped — no manual executor creation required 
var workflow = new WorkflowBuilder(writerAgent)
    .AddEdge(writerAgent, reviewerAgent) 
    .Build();

// Build a sequential pipeline of agents
var workflow = AgentWorkflowBuilder.BuildSequential(writerAgent, reviewerAgent);
Custom Configuration

var options = new AIAgentHostOptions
{
    EmitAgentUpdateEvents = true, 
    EmitAgentResponseEvents = true,


The agent executor in C# accepts multiple input types: string, ChatMessage, and 
IEnumerable<ChatMessage>. String inputs are automatically converted to ChatMessage instances
with the User role. All incoming messages are accumulated until a TurnToken is received, at 
which point the executor processes the batch. When ReassignOtherAgentsAsUsers is enabled (the 
default), messages from other agents are reassigned to the User role so the underlying model 
treats them as user inputs, while messages from the current agent retain the Assistant role.

After the agent completes its turn, the executor:
1. Sends the agent's response messages to all connected downstream executors. 
2. Forwards a new TurnToken so the next agent in the chain can begin processing.
This makes chaining agents straightforward — simply connect them with edges:

C#

Streaming behavior is controlled by the EmitAgentUpdateEvents option on AIAgentHostOptions, or 
dynamically via the TurnToken:
When enabled — the executor calls RunStreamingAsync on the agent and yields each 
AgentResponseUpdate as a workflow output event. This provides real-time token-by-token
updates.
When disabled — the executor calls RunAsync and produces a single complete response.

    ReassignOtherAgentsAsUsers = true, 
    ForwardIncomingMessages = true,
};
ExecutorBinding writerBinding = writerAgent.BindAsExecutor(options); 
var workflow = new WorkflowBuilder(writerBinding)
    .AddEdge(writerBinding, reviewerAgent) 
    .Build();
Input Types

Output and Chaining

var workflow = new WorkflowBuilder(frenchTranslator)
    .AddEdge(frenchTranslator, spanishTranslator) 
    .AddEdge(spanishTranslator, englishTranslator) 
    .Build();
Streaming Behavior


C#

Each agent executor maintains its own session by default. To share a session between agents, 
configure the agents with a common session provider before adding them to the workflow.

AIAgentHostOptions controls the agent executor's behavior:

Option Default Description
EmitAgentUpdateEvents null Emit streaming update events during execution. 
TurnToken takes precedence if set. If both are null,
streaming is disabled.
EmitAgentResponseEvents false Emit the aggregated agent response as a workflow output
event.
InterceptUserInputRequests false Intercept UserInputRequestContent and route it as a
workflow message for handling.
InterceptUnterminatedFunctionCalls false Intercept FunctionCallContent without a corresponding
result and route it as a workflow message.
ReassignOtherAgentsAsUsers true Reassign messages from other agents to the User role so
the model treats them as user inputs.
ForwardIncomingMessages true Forward incoming messages to downstream executors
before the agent's generated messages.

// Enable streaming events at the configuration level 
var options = new AIAgentHostOptions
{
    EmitAgentUpdateEvents = true,
};
// Or enable streaming dynamically via TurnToken
await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
Shared Sessions

Configuration Options

ﾉ Expand table

Checkpointing


The agent executor supports checkpointing for long-running workflows. When a checkpoint is 
taken, the executor serializes:
The agent's session state (via SerializeSessionAsync).
The current turn's event emission configuration (only present while requests are pending 
and the executor has not yet yielded its incoming TurnToken).
Any pending user input requests and function call requests.
On restore, the executor deserializes the session and pending request state, allowing the 
workflow to resume from where it left off.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/23/2026

Next steps
Agents in Workflows


Workflow Execution Modes
When running a workflow in .NET, the execution mode controls how supersteps are processed 
and how events are delivered to the consumer. The InProcessExecution class exposes two 
execution modes: OffThread and Lockstep.

OffThread (Default) Lockstep

Superstep 
execution

Background thread Consumer's thread

Event delivery Immediate, as events are raised Batched after each superstep completes 
Step execution Independent of event processing Paused until batched events are
consumed
Concurrency Consumer reads events while supersteps
run

Consumer and superstep execution 
alternate

Best for Real-time streaming, production
scenarios

Testing, debugging, deterministic 
ordering

OffThread is the default execution mode. Supersteps run on a background thread, and events 
stream out immediately as they are raised via a channel-based implementation.

C#

1. A background task runs supersteps continuously while messages are pending.

Overview

ﾉ Expand table

OffThread

// OffThread is the default — these are equivalent:
await using StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, 
input);
await using StreamingRun run = await 
InProcessExecution.OffThread.RunStreamingAsync(workflow, input);
How it works


2. As executors yield outputs or events, the resulting WorkflowEvent objects are written to an
unbounded Channel<WorkflowEvent>.
3. The consumer reads events from the channel via WatchStreamAsync, receiving them in real-
time as they are produced.
4. When all supersteps are complete and no messages remain, the run halts with an Idle or
PendingRequests status.
Because the superstep loop and the consumer run concurrently, events appear as soon as they 
are raised — there is no buffering delay. This makes OffThread ideal for streaming scenarios 
where low-latency event delivery matters, such as displaying token-by-token updates in a UI.

OffThread also supports a concurrent variant that allows multiple runs to share the same 
workflow instance simultaneously:

C#

In Lockstep mode, supersteps run in the consumer's thread rather than on a background task. 
Events are accumulated during each superstep and emitted as a batch after the superstep 
completes.

C#

1. The consumer calls WatchStreamAsync, which drives the execution loop.

Concurrent runs

await using StreamingRun run = await 
InProcessExecution.Concurrent.RunStreamingAsync(workflow, input);

） Important
Concurrent execution requires that all executors in the workflow be declared
crossRunShareable (on the constructor) or be provided as factory methods.
Lockstep

await using StreamingRun run = await 
InProcessExecution.Lockstep.RunStreamingAsync(workflow, input);
How it works


2. A superstep runs to completion, and events are accumulated in a queue.
3. After the superstep finishes, all queued events are yielded to the consumer.
4. The next superstep begins only after the consumer has received all events from the previous
one.
This alternating pattern means the consumer and the workflow engine never run simultaneously. 
Event delivery is deterministic — all events from a superstep are guaranteed to arrive before any 
events from the next superstep.

Lockstep is useful when:
Testing — deterministic event ordering makes assertions straightforward.
Debugging — step-through debugging is easier when execution stays on the consumer's 
thread.
Ordered processing — scenarios where you need to fully process one superstep's events 
before the next superstep begins.

For most production scenarios, the default OffThread mode is recommended. It provides the 
best responsiveness and allows the workflow to continue processing while the consumer handles 
events.
Use Lockstep when deterministic behavior is more important than performance, such as in unit 
tests or debugging sessions.

C#

Both execution modes support non-streaming execution via RunAsync. In non-streaming mode, 
the workflow runs to completion and collects all events into a Run object rather than streaming

When to use Lockstep

Choosing an Execution Mode

// Production: OffThread (default)
await using StreamingRun run = await InProcessExecution.RunStreamingAsync(workflow, 
input);
// Testing: Lockstep for deterministic behavior
await using StreamingRun run = await 
InProcessExecution.Lockstep.RunStreamingAsync(workflow, input);
Non-Streaming Execution


them incrementally:

C#

Because non-streaming execution collects all events after completion, the real-time event 
delivery benefit of OffThread does not apply. The primary difference between modes in non-
streaming scenarios is threading: OffThread runs supersteps on a background thread, freeing the 
calling thread while awaiting completion, whereas Lockstep runs supersteps on the caller's 
thread, blocking it until the workflow finishes.
Non-streaming execution uses the default OffThread mode. To use Lockstep with non-streaming 
execution:

C#

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Run run = await InProcessExecution.RunAsync(workflow, input);
// Access all emitted events
foreach (WorkflowEvent evt in run.OutgoingEvents)
{
    // Process events
}

Run run = await InProcessExecution.Lockstep.RunAsync(workflow, input); 
Next steps
Workflow Builder & Execution


Resettable Executors

Executors in workflows are often stateful — for example, they may accumulate messages, track 
turn counts, or cache intermediate results. When a workflow is reused across multiple runs with 
shared executor instances, leftover state from a previous run can leak into subsequent runs, 
causing unexpected behavior or data corruption.
The IResettableExecutor interface solves this by providing a contract for executors to clear their 
internal state between runs. The workflow runtime automatically calls ResetAsync() on shared 
executor instances when a run completes, ensuring a clean slate for the next run.

Consider an executor that collects messages during a workflow run:

C#

If this executor is shared across workflow runs, _messages retains data from the previous run. The 
second run would see stale messages that don't belong to it.

IResettableExecutor defines a single method that the workflow runtime calls between runs:

C#

Overview

The Problem

internal sealed partial class AggregationExecutor() : Executor("AggregationExecutor")
{
    private readonly List<string> _messages = [];
    [MessageHandler]
    private async ValueTask HandleAsync(string message, IWorkflowContext context) 
    {
        this._messages.Add(message);
        // Process aggregated messages...
    }
}

The IResettableExecutor Interface

public interface IResettableExecutor
{


When an executor implements this interface, the runtime can safely reset it after each run, 
allowing the workflow to be reused without stale state.

To make a stateful executor resettable, implement the interface and clear all mutable state in
ResetAsync():

C#

For a complete working example of a workflow that uses resettable executors, see the 
WorkflowAsAnAgent sample .

Not all executors need to implement IResettableExecutor. Use this decision guide:

Scenario Implement? Reason
Executor has mutable state (lists, counters, caches) 
and is shared across runs

Yes State from one run would leak into the
next

    ValueTask ResetAsync();
}

Implementing IResettableExecutor

internal sealed partial class AggregationExecutor()
    : Executor("AggregationExecutor"), IResettableExecutor
{
    private readonly List<string> _messages = [];
    [MessageHandler]
    private async ValueTask HandleAsync(string message, IWorkflowContext context) 
    {
        this._messages.Add(message);
        // Process aggregated messages...
    }
    public ValueTask ResetAsync() 
    {
        this._messages.Clear();
        return default;
    }
}

When to Implement

ﾉ Expand table


Scenario Implement? Reason
Executor is stateless No Nothing to reset
Executor is created fresh per workflow (via a 
factory method)

No Each run gets a new instance with clean
state

Executor is declared as cross-run shareable 
( declareCrossRunShareable: true)

No Cross-run shareable executors support
concurrent use without resetting

The workflow runtime manages the reset lifecycle automatically. You do not need to call
ResetAsync() yourself. The sequence is:
1. Ownership acquired — when a workflow run starts, the runtime takes ownership of the
workflow instance and notes which executors need resetting.
2. Run executes — executors process messages and may accumulate state.
3. Ownership released — when the run completes (or is disposed), the runtime releases
ownership and calls ResetAsync() on all shared executor instances that implement
IResettableExecutor.
4. Ready for reuse — after a successful reset, the workflow can be used for a new run.
If any shared executor fails to reset (because it does not implement the interface), the workflow is 
marked as non-reusable and subsequent runs will throw.

IResettableExecutor complements the helper-method pattern described in State Management. 
The two approaches serve different needs:
Helper methods (creating fresh instances per run) provide the strongest isolation 
guarantees and are recommended as the default approach.

２ Warning
If a shared stateful executor does not implement IResettableExecutor, reusing the workflow 
throws an InvalidOperationException:
"Cannot reuse Workflow with shared Executor instances that do not implement 
IResettableExecutor."
How the Runtime Uses It

Relationship to State Isolation


IResettableExecutor is useful when you need to share executor instances across runs — for 
example, when executor construction is expensive or when a workflow is exposed as an 
agent and reused across multiple invocations.
Choose the approach that best fits your scenario. For most workflows, helper methods are 
sufficient. Use IResettableExecutor when sharing instances is a deliberate design choice.

Last updated on 08/25/2026

Next steps
State Management


Sub-Workflows
A sub-workflow is a complete workflow that runs as an executor within a parent workflow. This 
enables you to compose complex systems from smaller, reusable workflow building blocks —
each with its own isolated execution context, state management, and message routing.

Sub-workflows are useful when you want to:
Decompose complexity — break a large workflow into smaller, independently testable 
units.
Reuse workflow logic — embed the same sub-workflow in multiple parent workflows. 
Isolate state — keep each sub-workflow's internal state separate from the parent. 
Control data flow — messages enter and leave the sub-workflow only through its edges, 
with no broadcasting across levels.
When a sub-workflow is added to a parent workflow, it behaves like any other executor: it 
receives input messages, runs its internal graph to completion, and produces output messages 
for downstream executors.

In C#, you compose sub-workflows in two ways:
Direct binding — use BindAsExecutor() to embed a workflow directly as an executor in the 
parent workflow. This preserves the sub-workflow's native input/output types.
Agent wrapping — use AsAIAgent() to convert a workflow into an agent, then add the 
agent to the parent workflow. This is useful when the parent workflow uses agent-based 
executors.

The BindAsExecutor() extension method converts a workflow into an ExecutorBinding that can 
be added directly to a parent workflow:

C#

Overview

Creating a Sub-Workflow

Direct Binding with BindAsExecutor


With BindAsExecutor, the sub-workflow's typed input and output types are preserved — the 
parent workflow routes messages based on the actual types the sub-workflow expects and 
produces.

When the parent workflow uses agent-based executors, convert the inner workflow to an agent 
using AsAIAgent(). The WorkflowBuilder automatically wraps the agent in an executor:

C#

using Microsoft.Agents.AI.Workflows;
// Create executors for the inner workflow 
UppercaseExecutor uppercase = new(); 
ReverseExecutor reverse = new(); 
AppendSuffixExecutor append = new(" [PROCESSED]");
// Build the inner workflow
var innerWorkflow = new WorkflowBuilder(uppercase)
    .AddEdge(uppercase, reverse) 
    .AddEdge(reverse, append) 
    .WithOutputFrom(append) 
    .Build();
// Bind the inner workflow as an executor
ExecutorBinding subWorkflowExecutor = 
innerWorkflow.BindAsExecutor("TextProcessingSubWorkflow");
// Build the parent workflow using the sub-workflow executor 
PrefixExecutor prefix = new("INPUT: ");
PostProcessExecutor postProcess = new();
var parentWorkflow = new WorkflowBuilder(prefix)
    .AddEdge(prefix, subWorkflowExecutor) 
    .AddEdge(subWorkflowExecutor, postProcess) 
    .WithOutputFrom(postProcess)
    .Build();

Agent Wrapping with AsAIAgent

using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Workflows;
// Create agents for the inner workflow
AIAgent specialist1 = chatClient.AsAIAgent("You are specialist 1. Analyze the data."); 
AIAgent specialist2 = chatClient.AsAIAgent("You are specialist 2. Validate the 
analysis.");
// Build the inner workflow
var innerWorkflow = new WorkflowBuilder(specialist1)
    .AddEdge(specialist1, specialist2)


The inner workflow runs as a single step from the parent workflow's perspective. The coordinator 
sends messages to the analysis pipeline, which internally runs specialist1 → specialist2, and 
then forwards the result to the reviewer.

When a workflow is used as a sub-workflow, it preserves the type contracts of its internal 
executors.
With BindAsExecutor, the sub-workflow executor accepts the same input types as the inner 
workflow's start executor, and sends the same output types that the inner workflow produces. 
The parent workflow's edges must connect executors whose output types match the sub-
workflow's expected input types, and the sub-workflow's output types must match downstream 
executors' expected inputs.
With AsAIAgent, the sub-workflow is wrapped as an agent and follows the Agent Executor 
input/output contracts ( string, ChatMessage, IEnumerable<ChatMessage>).

    .Build();
// Convert the inner workflow to an agent
AIAgent innerWorkflowAgent = innerWorkflow.AsAIAgent(
    id: "analysis-pipeline",
    name: "Analysis Pipeline",
    description: "A sub-workflow that analyzes and validates data"
);
// Create agents for the parent workflow
AIAgent coordinator = chatClient.AsAIAgent("You are a coordinator. Delegate tasks to 
the team.");
AIAgent reviewer = chatClient.AsAIAgent("You are a reviewer. Review the final 
output.");
// Build the parent workflow with the sub-workflow
var parentWorkflow = new WorkflowBuilder(coordinator)
    .AddEdge(coordinator, innerWorkflowAgent) 
    .AddEdge(innerWorkflowAgent, reviewer) 
    .Build();

 Tip
Use BindAsExecutor() when working with typed executors and AsAIAgent() when working 
with agent-based workflows. For details on configuring the workflow-to-agent conversion, 
see Workflows as Agents.
Input and Output Types


By default, when a sub-workflow produces outputs (via YieldOutputAsync), those outputs are 
forwarded as messages to connected executors in the parent workflow. This enables downstream 
executors to process sub-workflow results.
The ExecutorOptions class controls this behavior:

Option Default Description
AutoSendMessageHandlerResultObject true Forward sub-workflow outputs as messages to connected
executors in the parent graph.
AutoYieldOutputHandlerResultObject false Yield sub-workflow outputs directly to the parent
workflow's output event stream.

When AutoYieldOutputHandlerResultObject is enabled, sub-workflow outputs bypass the parent's 
internal routing and are delivered directly to the caller of the parent workflow.

C#

Sub-workflows fully support the request and response mechanism. When an executor inside the 
sub-workflow sends a request (for example, to request human input), the WorkflowHostExecutor 
forwards the RequestInfoEvent to the parent workflow with a qualified port ID — the sub-
workflow executor's ID is prepended to the port ID (for example, SubWorkflow.GuessNumber).
This qualification ensures that when the parent workflow receives a response, it can route the 
response back to the correct sub-workflow instance. The parent workflow handles sub-workflow 
requests using the same response mechanism as any other request:

C#

Output Behavior

ﾉ Expand table

var options = new ExecutorOptions
{
    AutoYieldOutputHandlerResultObject = true,
};
ExecutorBinding subWorkflowExecutor = innerWorkflow.BindAsExecutor("SubWorkflow", 
options);
Requests and Responses


When the parent workflow routes a message to the sub-workflow executor:
1. Input delivery — the message is forwarded to the inner workflow's start executor. With 
BindAsExecutor, the message type must match the start executor's expected types. With
AsAIAgent, messages are normalized to ChatMessage format.
2. Inner execution — the inner workflow runs its own superstep loop.
3. Output collection — the inner workflow's output events are collected. With BindAsExecutor, 
outputs retain their original types. With AsAIAgent, outputs are converted to agent response 
messages.
4. Request forwarding — if the inner workflow has pending requests, they are forwarded to
the parent workflow for handling (see Requests and Responses).
5. Downstream dispatch — the resulting messages are sent to the next executor in the parent
workflow.
Because the inner workflow maintains its own execution context, its state is independent from the 
parent workflow.

await using StreamingRun handle = await 
InProcessExecution.RunStreamingAsync(parentWorkflow, input); 
await foreach (WorkflowEvent evt in handle.WatchStreamAsync())
{
    switch (evt)
    {
        case RequestInfoEvent requestInfoEvt:
            // The request may originate from the sub-workflow
            // Handle it and send the response back
            var response = requestInfoEvt.Request.CreateResponse(myResponseData); 
            await handle.SendResponseAsync(response);
            break;
        case WorkflowOutputEvent outputEvt: 
            Console.WriteLine($"Output: {outputEvt.Data}");
            break;
    }
}

７ Note
From the parent workflow caller's perspective, there is no difference between a request from 
a top-level executor and a request from a sub-workflow. The framework handles the routing 
transparently.
How It Works


Sub-workflows can be nested to arbitrary depth. Each level maintains its own execution context:

C#

 Tip
For details on configuring the workflow-to-agent conversion, including streaming behavior 
and exception handling, see Workflows as Agents.
Multi-Level Nesting

// Level 1: Data preparation pipeline
var dataPipeline = new WorkflowBuilder(fetcher)
    .AddEdge(fetcher, cleaner) 
    .Build();
AIAgent dataPipelineAgent = dataPipeline.AsAIAgent(
    id: "data-pipeline", 
    name: "Data Pipeline"
);
// Level 2: Analysis pipeline (contains the data pipeline)
var analysisPipeline = new WorkflowBuilder(dataPipelineAgent)
    .AddEdge(dataPipelineAgent, analyzer) 
    .Build();
AIAgent analysisPipelineAgent = analysisPipeline.AsAIAgent(
    id: "analysis-pipeline", 
    name: "Analysis Pipeline"
);
// Level 3: Top-level orchestration
var topWorkflow = new WorkflowBuilder(coordinator)
    .AddEdge(coordinator, analysisPipelineAgent) 
    .AddEdge(analysisPipelineAgent, reporter) 
    .Build();

７ Note
Each nesting level adds execution overhead because the inner workflow runs its own 
superstep loop. Keep nesting depth reasonable for performance-sensitive scenarios.
Error Handling


When a sub-workflow fails, the error is propagated to the parent workflow as a 
SubworkflowErrorEvent. The parent workflow can observe these errors through its event stream:

C#

If the sub-workflow encounters an unhandled exception, the parent workflow's execution 
continues but the sub-workflow executor stops processing further messages.

When a checkpoint is taken on the parent workflow, the sub-workflow agent's session state is 
serialized as part of the parent executor's checkpoint data. On restore, the session state is 
deserialized, allowing the parent workflow to resume with the sub-workflow's state intact.

C#

await foreach (WorkflowEvent evt in handle.WatchStreamAsync())
{
    if (evt is SubworkflowErrorEvent subError) 
    {
        Console.WriteLine($"Sub-workflow '{subError.ExecutorId}' failed: 
{subError.Data}");
    }
}

Checkpointing

CheckpointManager checkpointManager = CheckpointManager.CreateInMemory();
// Run the parent workflow with checkpointing 
StreamingRun run = await InProcessExecution
    .RunStreamingAsync(parentWorkflow, input, checkpointManager);
await foreach (WorkflowEvent evt in run.WatchStreamAsync())
{
    // Process events, including those from sub-workflows
}
// Resume from a checkpoint
CheckpointInfo checkpoint = run.Checkpoints[^1]; 
StreamingRun resumedRun = await InProcessExecution
    .ResumeStreamingAsync(parentWorkflow, checkpoint, checkpointManager);
Next steps
Workflows as Agents


Last updated on 08/25/2026


Agent Harness
An agent harness, sometimes called an AI harness, is the runtime scaffolding that turns a 
language model into an agent that can perform work. It drives model and tool calls, manages 
conversation state and context, applies approval policies, and can keep the agent progressing 
through a multistep task.
Agent Framework provides an opinionated, batteries-included Harness for research, coding, data 
analysis, and other long-running work. You provide a chat client and customize only the 
capabilities your application needs.

The Harness composes existing Agent Framework building blocks rather than defining a separate 
agent runtime:
1. Chat client — connects the agent to a model.
2. Chat pipeline — adds function invocation, message injection, per-service-call history
persistence, and optional compaction.
3. Agent and context providers — add session-scoped instructions, tools, memory, todo
state, operating modes, and optional capabilities.
4. Middleware and decorators — add approval handling, observability, and optional bounded
looping.
5. Application UX — streams responses, displays progress, and collects input such as tool
approvals.
The resulting object remains a normal Agent Framework agent: a HarnessAgent that derives from
AIAgent in .NET, an Agent returned by create_harness_agent in Python, or a provider-backed 
*agent.Agent configured with harness.AgentConfig in Go. Its sessions use the same session and
context provider abstractions as other agents.

Architecture

Harness capability matrix

ﾉ Expand table


Capability Harness behavior Canonical
guidance
Function invocation Enabled with a configurable per-request iteration limit. Go
provider constructors own the tool-invocation loop.

Function tools

Per-service-call history 
persistence

Persists history after each model call in a tool-calling run. Sessions

Compaction Enabled when token limits or a custom strategy are supplied in
.NET and Python. Go requires explicit provider composition.

Compaction

Todo tracking Enabled by default. Planning and
todos
Agent modes Plan and execute modes are enabled by default. Planning and
todos
File memory and file 
access

Session file memory is enabled by default; shared file access is 
opt-in.

Context 
providers

Tool approval Standing approvals and auto-approval rules are enabled by
default.

Tool approval

OpenTelemetry Agent observability is enabled by default. Observability 
Web search Added by default where the selected chat client supports it. Web search 
Agent Skills Enabled by default in .NET and Go; opt-in through a provider
or paths in Python.

Agent Skills

Background agents Optional parallel delegation to named child agents in .NET and
Python. No packaged Go background-agent provider.

Background 
agents

Shell execution Composed from the shell package; the Python factory can wire
it automatically.

Shell tools

Looping Optional bounded re-invocation driven by evaluators or
predicates.

Agent looping

Background-agent delegation is separate from provider-managed background responses. 
Background agents run child agents on delegated tasks; background responses poll or resume 
one provider request by using a continuation token.

 Tip


The Microsoft.Agents.AI.Harness package exposes HarnessAgent in the Microsoft.Agents.AI 
namespace. Create one from any IChatClient with AsHarnessAgent, or construct HarnessAgent 
directly:

C#

Use HarnessAgentOptions to set harness-level operating guidance, agent-specific instructions, 
and feature options:

C#

HarnessAgent.DefaultInstructions supplies the default harness guidance. HarnessInstructions 
appears before ChatOptions.Instructions.

Default capabilities have targeted options, including DisableTodoProvider, 
DisableAgentModeProvider, DisableFileMemory, DisableAgentSkillsProvider, DisableWebSearch,

For coding-agent guidance that helps compose a Python harness application, install agent-
framework-builder-python. This external coding-agent skill is separate from the runtime 
Agent Skills capability listed in the matrix.
Create a harness agent

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIAgent agent = chatClient.AsHarnessAgent();
AgentResponse response = await agent.RunAsync("Plan a weekend trip to Seattle."); 
Console.WriteLine(response.Text);

AIAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    Name = "research-agent",
    HarnessInstructions = "Use tools deliberately and report verified results.", 
    ChatOptions = new ChatOptions
    {
        Instructions = "You are a research assistant focused on academic sources.", 
    },
    MaxContextWindowTokens = 128_000,
    MaxOutputTokens = 16_384,
});

Customize the composition


DisableToolAutoApproval, DisableOpenTelemetry, and DisableCompaction.
Add custom context providers with AIContextProviders. Opt in to file access with 
FileAccessStore, background delegation with BackgroundAgents, and looping with
LoopEvaluators.

The Harness doesn't prescribe an application interface. The repository includes sample terminal 
applications that stream output, display todos and the current mode, surface tool-approval 
prompts, and provide commands such as /todos, /mode, and /exit.

The .NET sample entry point is HarnessConsole.RunAgentAsync:

C#

Customize the sample with observers, tool formatters, command handlers, and
HarnessConsoleOptions. See the .NET Harness samples .

Looping 
Background agents 
Compaction
Shell tools

Sample terminal UX

） Important
These console projects are samples, not shipped framework components. Use them as 
runnable examples or as a starting point for your own terminal experience.

using Harness.Shared.Console;
await HarnessConsole.RunAgentAsync(
    agent,
    userPrompt: "Ask me anything to get started.");

Next steps
Plan work and track todos 
Go deeper


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026


Agent capabilities
Agent capabilities are opt-in features that extend what an agent can understand, produce, 
retrieve, execute, observe, or secure. For the runtime, type, conversation, and middleware 
foundations behind these features, see Agents.

Looking for the agent-type and SDK-selection guidance previously hosted on this page?
Agent concepts explains application-owned chat-client agents, custom agents, and remote 
agent types.
Model providers compares inference providers, conversation-history support, and .NET SDK 
and endpoint options.
Agent services covers managed and protocol-backed remote agent runtimes.

Capability Purpose
Multimodal Send images and other supported content to an agent. 
Structured outputs Return values that conform to a schema or application type. 
Background responses Continue, poll, and reconnect to long-running responses.

Capability Purpose
RAG Ground responses with retrieved application knowledge.
Declarative agents Define supported agents through YAML or JSON.
Agent Skills Discover and progressively load reusable instructions, resources, and scripts.

Agent types and model connections

Input and output

ﾉ Expand table

Context and knowledge

ﾉ Expand table

Execution and autonomy


Capability Purpose
Tools Let agents call functions and provider-hosted capabilities.
CodeAct Let the model write programs that coordinate tools through a managed execution
provider.
Looping Re-run an agent until a bounded completion condition is met. 
Background
agents

Delegate work to background agents and retrieve task results.

Planning and 
todos

Track plans, operational todos, dependencies, and completion.

Capability Purpose
Observability Export traces, metrics, and logs.
Evaluation Measure agent quality, safety, and correctness.
Agent Hooks Apply fail-closed governance controls through a shared interception contract. 
Agent Security with FIDES Enforce information-flow controls across agent data and tools.

The Harness Agent assembles many of these capabilities into an opinionated operational agent.

Last updated on 08/25/2026

ﾉ Expand table

Operations and trust

ﾉ Expand table

Next steps
Add tools to an agent


Using images with an agent
This tutorial shows you how to use images with an agent, allowing the agent to analyze and 
respond to image content.

You can send images to an agent by creating a ChatMessage that includes both text and image 
content. The agent can then analyze the image and respond accordingly.
First, create an AIAgent that is able to analyze images.

C#

Next, create a ChatMessage that contains both a text prompt and an image URL. Use TextContent 
for the text and UriContent for the image.

C#

Passing images to the agent

AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential()) 
    .AsAIAgent(
        model: "gpt-4o",
        name: "VisionAgent",
        instructions: "You are a helpful agent that can analyze images");

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

ChatMessage message = new(ChatRole.User, [
    new TextContent("What do you see in this image?"),
    new UriContent("https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/Gfp-
wisconsin-madison-the-nature-boardwalk.jpg/2560px-Gfp-wisconsin-madison-the-nature-
boardwalk.jpg", "image/jpeg") 
]);


Run the agent with the message. You can use streaming to receive the response as it is 
generated.

C#

This will print the agent's analysis of the image to the console.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

Console.WriteLine(await agent.RunAsync(message));

Next steps
Structured Outputs


Producing Structured Outputs with Agents
This tutorial step shows you how to produce structured outputs with an agent, where the agent is 
built on the Azure OpenAI Chat Completion service.

For prerequisites and installing NuGet packages, see the Create and run a simple agent step in 
this tutorial.

First, define a type that represents the structure of the output you want from the agent.

C#

Create a ChatClientAgent using the Azure AI Projects Client.

C#

） Important
Not all agent types support structured outputs natively. The ChatClientAgent supports 
structured outputs when used with compatible chat clients.
Prerequisites

Define a type for structured outputs

public class PersonInfo
{
    public string? Name { get; set; }
    public int? Age { get; set; }
    public string? Occupation { get; set; }
}
Create the agent

using System;
using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),


The RunAsync<T> method is available on the AIAgent base class. It accepts a generic type 
parameter that specifies the structured outputs type. This approach is applicable when the 
structured outputs type is known at compile time and a typed result instance is needed. It 
supports primitives, arrays, and complex types.

C#

Structured outputs can be configured by setting the ResponseFormat property on
AgentRunOptions at invocation time, or at agent initialization time for agents that support it, such
as ChatClientAgent and Foundry Agent.
This approach is applicable when:
The structured outputs type is not known at compile time.
The schema is represented as raw JSON.
Structured outputs can only be configured at agent creation time. 
Only the raw JSON text is needed without deserialization. 
Inter-agent collaboration is used.

    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            name: "HelpfulAssistant",
            instructions: "You are a helpful assistant.");

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Structured outputs with RunAsync<T>

AgentResponse<PersonInfo> response = await agent.RunAsync<PersonInfo>("Please provide 
information about John Smith, who is a 35-year-old software engineer.");
Console.WriteLine($"Name: {response.Result.Name}, Age: {response.Result.Age}, 
Occupation: {response.Result.Occupation}");
Structured outputs with ResponseFormat


Various options for ResponseFormat are available:
A built-in ChatResponseFormat.Text property: The response will be plain text.
A built-in ChatResponseFormat.Json property: The response will be a JSON object without 
any particular schema.
A custom ChatResponseFormatJson instance: The response will be a JSON object that 
conforms to a specific schema.

C#

The ResponseFormat can also be specified using a raw JSON schema string, which is useful when 
there is no corresponding .NET type available, such as for declarative agents or schemas loaded 
from external configuration:

C#

７ Note
Primitives and arrays are not supported by the ResponseFormat approach. If you need to 
work with primitives or arrays, use the RunAsync<T> approach or create a wrapper type.

C#
// Instead of using List<string> directly, create a wrapper type: 
public class MovieListWrapper
{
    public List<string> Movies { get; set; }
}

using System.Text.Json;
using Microsoft.Extensions.AI;
AgentRunOptions runOptions = new()
{
    ResponseFormat = ChatResponseFormat.ForJsonSchema<PersonInfo>()
};
AgentResponse response = await agent.RunAsync("Please provide information about John 
Smith, who is a 35-year-old software engineer.", options: runOptions);
PersonInfo personInfo = JsonSerializer.Deserialize<PersonInfo>(response.Text, 
JsonSerializerOptions.Web)!;
Console.WriteLine($"Name: {personInfo.Name}, Age: {personInfo.Age}, Occupation: 
{personInfo.Occupation}");


When streaming, the agent response is streamed as a series of updates, and you can only 
deserialize the response once all the updates have been received. You must assemble all the 
updates into a single response before deserializing it.

C#

string jsonSchema = """
{
    "type": "object", 
    "properties": {
        "name": { "type": "string" }, 
        "age": { "type": "integer" }, 
        "occupation": { "type": "string" }
    },
    "required": ["name", "age", "occupation"]
}
""";
AgentRunOptions runOptions = new()
{
    ResponseFormat = ChatResponseFormat.ForJsonSchema(JsonElement.Parse(jsonSchema), 
"PersonInfo", "Information about a person")
};
AgentResponse response = await agent.RunAsync("Please provide information about John 
Smith, who is a 35-year-old software engineer.", options: runOptions);
JsonElement result = JsonSerializer.Deserialize<JsonElement>(response.Text);
Console.WriteLine($"Name: {result.GetProperty("name").GetString()}, Age: 
{result.GetProperty("age").GetInt32()}, Occupation: 
{result.GetProperty("occupation").GetString()}");
Structured outputs with streaming

using System.Text.Json;
using Microsoft.Extensions.AI;
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential()) 
        .AsAIAgent(new ChatClientAgentOptions()
        {
            Name = "HelpfulAssistant",
            ChatOptions = new()
            {
                ModelId = "gpt-4o-mini",
                Instructions = "You are a helpful assistant.",
                ResponseFormat = ChatResponseFormat.ForJsonSchema<PersonInfo>() 
            }


Some agents don't natively support structured outputs, either because it's not part of the
protocol or because the agents use language models without structured outputs capabilities. One 
possible approach is to create a custom decorator agent that wraps any AIAgent and uses an 
additional LLM call via a chat client to convert the agent's text response into structured JSON.

For a reference implementation of this pattern that you can adapt to your own requirements, see 
the StructuredOutputAgent sample .

        });
> [!WARNING]
> `DefaultAzureCredential` is convenient for development but requires careful 
consideration in production. In production, consider using a specific credential 
(e.g., `ManagedIdentityCredential`) to avoid latency issues, unintended credential 
probing, and potential security risks from fallback mechanisms.
IAsyncEnumerable<AgentResponseUpdate> updates = agent.RunStreamingAsync("Please 
provide information about John Smith, who is a 35-year-old software engineer.");
AgentResponse response = await updates.ToAgentResponseAsync();
PersonInfo personInfo = JsonSerializer.Deserialize<PersonInfo>(response.Text)!;
Console.WriteLine($"Name: {personInfo.Name}, Age: {personInfo.Age}, Occupation: 
{personInfo.Occupation}");
Structured outputs with agents with no structured 
outputs capabilities

７ Note
Since this approach relies on an additional LLM call to transform the response, its reliability 
may not be sufficient for all scenarios.

 Tip
See the .NET samples for complete runnable examples.
Streaming example
 Tip


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

See the .NET samples for complete runnable examples.
Next steps
Background Responses


Agent Background Responses
The Microsoft Agent Framework supports background responses for handling long-running 
operations that may take time to complete. This feature enables agents to start processing a 
request and return a continuation token that can be used to poll for results or resume interrupted 
streams.

Background responses are particularly useful for:
Complex reasoning tasks that require significant processing time
Operations that may be interrupted by network issues or client timeouts
Scenarios where you want to start a long-running task and check back later for results

Background responses use a continuation token mechanism to handle long-running operations. 
When you send a request to an agent with background responses enabled, one of two things 
happens:
1. Immediate completion: The agent completes the task quickly and returns the final response
without a continuation token
2. Background processing: The agent starts processing in the background and returns a
continuation token instead of the final result
The continuation token contains all necessary information to either poll for completion using the 
non-streaming agent API or resume an interrupted stream with streaming agent API. An absent 
token ( null in .NET, None in Python, or an empty string in Go) means the operation has 
completed, failed, or can't proceed further, for example, when user input is required.

 Tip
For a complete working example, see the Background Responses sample .
When to Use Background Responses

How Background Responses Work

Enabling Background Responses


To enable background responses, set the AllowBackgroundResponses property to true in the
AgentRunOptions:

C#

Some agents may not allow explicit control over background responses. These agents can decide 
autonomously whether to initiate a background response based on the complexity of the 
operation, regardless of the AllowBackgroundResponses setting.

For non-streaming scenarios, when you initially run an agent, it may or may not return a 
continuation token. If no continuation token is returned, it means the operation has completed. If 
a continuation token is returned, it indicates that the agent has initiated a background response 
that is still processing and will require polling to retrieve the final result:

C#

using Microsoft.Agents.AI;
AgentRunOptions options = new()
{
    AllowBackgroundResponses = true
};

７ Note
Currently, only agents that use the OpenAI Responses API support background responses: 
OpenAI Responses Agent and Azure OpenAI Responses Agent.

Non-Streaming Background Responses

using System;
using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential()) 
    .AsAIAgent(
        model: "<deployment-name>",
        instructions: "You are a helpful assistant.");
AgentRunOptions options = new()
{
    AllowBackgroundResponses = true


The initial call may complete immediately (no continuation token) or start a background 
operation (with continuation token)
If no continuation token is returned, the operation is complete and the response contains 
the final result
If a continuation token is returned, the agent has started a background process that 
requires polling
Use the continuation token from the previous response in subsequent polling calls
When ContinuationToken is null, the operation is complete

In streaming scenarios, background responses work much like regular streaming responses - the 
agent streams all updates back to consumers in real-time. However, the key difference is that if

};
AgentSession session = await agent.CreateSessionAsync();
// Get initial response - may return with or without a continuation token. 
AgentResponse response = await agent.RunAsync(
    "Write a very long novel about otters in space.", 
    session,
    options);
// Continue to poll until the final response is received 
while (response.ContinuationToken is not null)
{
    // Wait before polling again.
    await Task.Delay(TimeSpan.FromSeconds(2));
    options.ContinuationToken = response.ContinuationToken; 
    response = await agent.RunAsync(session, options);
}
Console.WriteLine(response.Text);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Key Points:

Streaming Background Responses


the original stream gets interrupted, agents support stream resumption through continuation 
tokens. Each update includes a continuation token that captures the current state, allowing the 
stream to be resumed from exactly where it left off by passing this token to subsequent 
streaming API calls:

C#
using System;
using Azure.AI.Projects; 
using Azure.Identity;
using Microsoft.Agents.AI;
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential()) 
    .AsAIAgent(
        model: "<deployment-name>",
        instructions: "You are a helpful assistant.");
AgentRunOptions options = new()
{
    AllowBackgroundResponses = true
};
AgentSession session = await agent.CreateSessionAsync();
AgentResponseUpdate? latestReceivedUpdate = null;
await foreach (var update in agent.RunStreamingAsync( 
    "Write a very long novel about otters in space.", 
    session,
    options))
{
    Console.Write(update.Text);
    latestReceivedUpdate = update;
    // Simulate an interruption 
    break;
}
// Resume from interruption point captured by the continuation token 
options.ContinuationToken = latestReceivedUpdate?.ContinuationToken; 
await foreach (var update in agent.RunStreamingAsync(session, options))
{
    Console.Write(update.Text);
}
Key Points:


Each AgentResponseUpdate contains a continuation token that can be used for resumption 
Store the continuation token from the last received update before interruption
Use the stored continuation token to resume the stream from the interruption point

A Harness Agent remains a standard Agent Framework agent, so provider background responses 
use the same per-run options documented above. Harness construction doesn't enable provider 
background responses automatically: set AllowBackgroundResponses in .NET, options= 
{"background": True} in Python, or agent.AllowBackgroundResponses(true) in Go when starting 
the run. Keep the session and persist continuation tokens when the operation must survive a 
process restart.
This is separate from background agents, which delegate work to child agents rather than 
continuing one provider request.

When working with background responses, consider the following best practices:
Implement appropriate polling intervals to avoid overwhelming the service
Use exponential backoff for polling intervals if the operation is taking longer than expected 
Check for an absent continuation token ( null, None, or an empty Go string) to determine 
when processing is complete
Consider storing continuation tokens persistently for operations that may span user 
sessions

Background responses are dependent on the underlying AI service supporting long-running 
operations
Not all agent types may support background responses
Network interruptions or client restarts may require special handling to persist continuation 
tokens

 Tip
See the .NET samples for complete runnable examples.
Use background responses with Harness Agent

Best Practices

Limitations and Considerations


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Next steps
RAG


RAG
Microsoft Agent Framework supports Retrieval Augmented Generation (RAG) through context 
providers that add retrieved content before model invocation and search tools that let the model 
retrieve grounding data on demand.
For conversation/session patterns alongside retrieval, see Conversations & Memory overview. For 
service-specific setup, see Azure AI Search, Microsoft Foundry, and Neo4j.

The TextSearchProvider class is an out-of-the-box implementation of a RAG context provider. It 
supports different modes of operation, e.g. doing a search for each agent run with chat history, 
or advertising function tools for doing searches.
It can easily be attached to a ChatClientAgent using the AIContextProviders option.

C#

The TextSearchProvider requires a function that provides the search results given a query. This 
can be implemented using any search technology, e.g. Azure AI Search, or a web search engine.

Here is an example of a mock search function that returns pre-defined results based on the 
query. SourceName and SourceLink are optional, but if provided will be used by the agent to cite 
the source of the information when answering the user's question.

C#

Using TextSearchProvider

// Configure the options for the TextSearchProvider. 
TextSearchProviderOptions textSearchOptions = new()
{
    SearchTime = TextSearchProviderOptions.TextSearchBehavior.BeforeAIInvoke,
};
// Create the AI agent with the TextSearchProvider. 
AIAgent agent = azureOpenAIClient
    .GetChatClient(deploymentName) 
    .AsAIAgent(new ChatClientAgentOptions 
    {
        ChatOptions = new() { Instructions = "You are a helpful support specialist. 
Answer questions using the provided context and cite the source document when 
available." },
        AIContextProviders = [new TextSearchProvider(SearchAdapter, 
textSearchOptions)]
    });

 Tip
See Vector store integrations for more information on how to use a vector store for search 
results.

static Task<IEnumerable<TextSearchProvider.TextSearchResult>> SearchAdapter(string 
query, CancellationToken cancellationToken)
{
    // The mock search inspects the user's question and returns pre-defined snippets 
    // that resemble documents stored in an external knowledge source. 
    List<TextSearchProvider.TextSearchResult> results = new();
    if (query.Contains("return", StringComparison.OrdinalIgnoreCase) || 
query.Contains("refund", StringComparison.OrdinalIgnoreCase))
    {
        results.Add(new()
        {
            SourceName = "Contoso Outdoors Return Policy",
            SourceLink = "https://contoso.com/policies/returns",
            Text = "Customers may return any item within 30 days of delivery. Items 


The TextSearchProvider can be customized via the TextSearchProviderOptions class. Here is an 
example of creating options to run the search prior to every model invocation and keep a short 
rolling window of chat history for searches.

C#

The TextSearchProvider class supports the following options via the TextSearchProviderOptions 
class.

Option Type Description Default
SearchTime TextSearchProviderOptions.TextSearchBehavior Indicates when
the search 
should be 
executed. There 
are two options, 
each time the 
agent is run, or 
on-demand via 
function calling.

TextSearchProviderOptions.TextSear

FunctionToolName string The name of the
exposed search 
tool when 
operating in on-
demand mode.

"Search"

FunctionToolDescription string The description
of the exposed 
search tool 
when operating 
in on-demand 
mode.

"Allows searching for additional info 
user question."

ContextPrompt string The context
prompt prefixed 
to results.

"## Additional Context\nConsider th 
from source documents when respo

CitationsPrompt string The instruction
appended after 
results to 
request 
citations.

"Include citations to the source docu 
name and link if document name an

ContextFormatter Func<IList<TextSearchProvider.TextSearchResult>,
string>

Optional 
delegate to fully 
customize 
formatting of 
the result list. If 
provided,
ContextPrompt 
and

null

should be unused and include original packaging. Refunds are issued to the original 
payment method within 5 business days of inspection."
        });
    }
    return Task.FromResult<IEnumerable<TextSearchProvider.TextSearchResult>>(results);
}
TextSearchProvider Options

TextSearchProviderOptions textSearchOptions = new()
{
    // Run the search prior to every model invocation and keep a short rolling window 
of chat history for searches.
    SearchTime = TextSearchProviderOptions.TextSearchBehavior.BeforeAIInvoke, 
    RecentMessageMemoryLimit = 6,
};

ﾉ Expand table


Option Type Description Default
CitationsPrompt 
are ignored.
RecentMessageMemoryLimit int The number of
recent 
conversation 
messages (both 
user and 
assistant) to 
keep in memory 
and include 
when 
constructing the 
search input for
BeforeAIInvoke 
searches.

0 (disabled)

RecentMessageRolesIncluded List<ChatRole> The list of
ChatRole types 
to filter recent 
messages to 
when deciding 
which recent 
messages to 
include when 
constructing the 
search input.

ChatRole.User

For GraphRAG using graph traversal enriched search with Cypher queries, see the Neo4j 
GraphRAG Provider.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

 Tip
See the .NET samples for complete runnable examples.
Graph RAG

Next steps
Declarative Agents


Declarative Agents
Declarative agents allow you to define agent configuration using YAML or JSON files instead of 
writing programmatic code. This approach makes agents easier to define, modify, and share 
across teams.

To use declarative agents in C#, add the Microsoft.Agents.AI.Declarative NuGet package to
your project, alongside the chat client packages for your provider. The examples in this article use 
Azure OpenAI through Microsoft.Agents.AI.OpenAI and Azure.AI.OpenAI:

.NET CLI

The Microsoft.Agents.AI.Declarative package provides the ChatClientPromptAgentFactory type 
and the CreateFromYamlAsync extension method on PromptAgentFactory used in the examples 
below.

You can define the full YAML specification as a string directly in your code, then create an
AIAgent from it with ChatClientPromptAgentFactory:

C#

Prerequisites

dotnet add package Microsoft.Agents.AI.Declarative --prerelease 
dotnet add package Microsoft.Agents.AI.OpenAI
dotnet add package Azure.AI.OpenAI --prerelease
dotnet add package Azure.Identity

Define an agent inline with YAML

using Azure.AI.OpenAI;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
// Create the chat client
IChatClient chatClient = new AzureOpenAIClient(
    new Uri(endpoint),


    new DefaultAzureCredential()) 
        .GetChatClient(deploymentName)
        .AsIChatClient();
// Define the agent using a YAML definition. 
var yamlDefinition =
    """
    kind: Prompt
    name: Assistant
    description: Helpful assistant
    instructions: You are a helpful assistant. You answer questions in the language 
specified by the user. You return your answers in a JSON format.
    model:
        options:
            temperature: 0.9
            topP: 0.95
    outputSchema: 
        properties:
            language:
                type: string
                required: true
                description: The language of the answer.
            answer:
                type: string
                required: true
                description: The answer text.
    """;
// Create the agent from the YAML definition.
var agentFactory = new ChatClientPromptAgentFactory(chatClient);
var agent = await agentFactory.CreateFromYamlAsync(yamlDefinition);
// Invoke the agent and output the text result.
Console.WriteLine(await agent!.RunAsync("Tell me a joke about a pirate in English."));
// Invoke the agent with streaming support.
await foreach (var update in agent!.RunStreamingAsync("Tell me a joke about a pirate 
in French."))
{
    Console.WriteLine(update);
}

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.


You can also store the YAML definition in a separate file and load it at runtime, which makes it 
easier to share, version, and edit the agent configuration independently from your code:

C#

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/26/2026

Load an agent from a YAML file

using Azure.AI.OpenAI;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
// Create the chat client.
IChatClient chatClient = new AzureOpenAIClient(
    new Uri(endpoint),
    new DefaultAzureCredential())
        .GetChatClient(deploymentName) 
        .AsIChatClient();
// Read the YAML agent definition from a file.
var yamlFilePath = "agent.yaml";
var yamlDefinition = await File.ReadAllTextAsync(yamlFilePath);
// Create the agent from the YAML definition.
var agentFactory = new ChatClientPromptAgentFactory(chatClient);
var agent = await agentFactory.CreateFromYamlAsync(yamlDefinition);
// Invoke the agent and output the text result.
Console.WriteLine(await agent!.RunAsync("Tell me a joke about a pirate in English."));
Next steps
Observability


Observability
Observability is a key aspect of building reliable and maintainable systems. Agent Framework 
provides built-in support for observability, allowing you to monitor the behavior of your agents.
This guide will walk you through the steps to enable observability with Agent Framework to help 
you understand how your agents are performing and diagnose any issues that might arise.

Agent Framework integrates with OpenTelemetry , and more specifically Agent Framework 
emits traces, logs, and metrics according to the OpenTelemetry GenAI Semantic Conventions .

To enable observability for your chat client, you need to build the chat client as follows:

C#

To enable observability for your agent, you need to build the agent as follows:

OpenTelemetry Integration

Enable Observability (C#)

// Using the AIProjectClient as an example
var instrumentedChatClient = new AIProjectClient(new Uri(endpoint), new 
DefaultAzureCredential())
    .GetProjectOpenAIClient() 
    .GetProjectResponsesClient() 
    .AsIChatClient(deploymentName) // Converts into a 
Microsoft.Extensions.AI.IChatClient
    .AsBuilder()
    .UseOpenTelemetry(sourceName: SourceName, configure: (cfg) => 
cfg.EnableSensitiveData = true)    // Enable OpenTelemetry instrumentation with 
sensitive data
    .Build();

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.


C#

Now that your chat client and agent are instrumented, you can configure the OpenTelemetry 
exporters to send the telemetry data to your desired backend.

To export traces to the desired backend, you can configure the OpenTelemetry SDK in your 
application startup code. For example, to export traces to an Azure Monitor resource:

C#

var agent = new ChatClientAgent(
    instrumentedChatClient,
    name: "OpenTelemetryDemoAgent",
    instructions: "You are a helpful assistant that provides concise and informative 
responses.",
    tools: [AIFunctionFactory.Create(GetWeatherAsync)]
)
    .AsBuilder()
    .UseOpenTelemetry(sourceName: SourceName, configure: (cfg) => 
cfg.EnableSensitiveData = true) // Enable OpenTelemetry instrumentation with sensitive 
data
    .Build();

） Important
When you enable observability for your chat clients and agents, you might see duplicated 
information, especially when sensitive data is enabled. The chat context (including prompts 
and responses) that is captured by both the chat client and the agent will be included in
both spans. Depending on your needs, you might choose to enable observability only on the 
chat client or only on the agent to avoid duplication. See the GenAI Semantic
Conventions for more details on the attributes captured for LLM and Agents.

２ Warning
Only enable sensitive data in development or testing environments, as it might expose user 
information in production logs and traces. Sensitive data includes prompts, responses, 
function call arguments, and results.
Configuration

Traces


using Azure.Monitor.OpenTelemetry.Exporter; 
using OpenTelemetry;
using OpenTelemetry.Trace;
using OpenTelemetry.Resources;
using System;
// The source name under which all activities, metrics, and logs will be emitted. 
const string SourceName = "MyApplication";
const string ServiceName = "AgentOpenTelemetry";
var applicationInsightsConnectionString = 
Environment.GetEnvironmentVariable("APPLICATION_INSIGHTS_CONNECTION_STRING")
    ?? throw new InvalidOperationException("APPLICATION_INSIGHTS_CONNECTION_STRING is 
not set.");
var resourceBuilder = ResourceBuilder
    .CreateDefault() 
    .AddService(ServiceName);
using var tracerProvider = Sdk.CreateTracerProviderBuilder()
    .SetResourceBuilder(resourceBuilder)
    .AddSource(SourceName)
    .AddAzureMonitorTraceExporter(options => options.ConnectionString = 
applicationInsightsConnectionString)
    .Build();

 Tip
The AddSource method is used to specify the source name which the provider will listen to. 
Make sure it matches the source name you used in your instrumentation code (e.g.,
UseOpenTelemetry(sourceName: SourceName)). If a source name is not specified in the 
instrumentation code, it will default to Experimental.Microsoft.Agents.AI, in which case you
should use AddSource("Experimental.Microsoft.Agents.AI") in your tracer provider and 
meter provider configuration.

 Tip
Depending on your backend, you can use different exporters. For more information, see the 
OpenTelemetry .NET documentation . For local development, consider using the Aspire 
Dashboard.

Metrics


Similarly, to export metrics to the desired backend, you can configure the OpenTelemetry SDK in 
your application startup code. For example, to export metrics to an Azure Monitor resource:

C#

Logs are captured via the logging framework you are using, for example 
Microsoft.Extensions.Logging. To export logs to an Azure Monitor resource, you can configure
the logging provider in your application startup code:

C#

using Azure.Monitor.OpenTelemetry.Exporter; 
using OpenTelemetry;
using OpenTelemetry.Metrics;
using OpenTelemetry.Resources;
using System;
var applicationInsightsConnectionString = 
Environment.GetEnvironmentVariable("APPLICATION_INSIGHTS_CONNECTION_STRING")
    ?? throw new InvalidOperationException("APPLICATION_INSIGHTS_CONNECTION_STRING is 
not set.");
var resourceBuilder = ResourceBuilder
    .CreateDefault() 
    .AddService(ServiceName);
using var meterProvider = Sdk.CreateMeterProviderBuilder()
    .SetResourceBuilder(resourceBuilder)
    .AddSource(SourceName)
    .AddAzureMonitorMetricExporter(options => options.ConnectionString = 
applicationInsightsConnectionString)
    .Build();
Logs

using Azure.Monitor.OpenTelemetry.Exporter; 
using Microsoft.Extensions.Logging;
var applicationInsightsConnectionString = 
Environment.GetEnvironmentVariable("APPLICATION_INSIGHTS_CONNECTION_STRING")
    ?? throw new InvalidOperationException("APPLICATION_INSIGHTS_CONNECTION_STRING is 
not set.");
using var loggerFactory = LoggerFactory.Create(builder =>
{
    // Add OpenTelemetry as a logging provider 
    builder.AddOpenTelemetry(options =>
    {
        options.SetResourceBuilder(resourceBuilder); 
        options.AddAzureMonitorLogExporter(options => options.ConnectionString = 


Consider using the Aspire Dashboard as a quick way to visualize your traces and metrics during 
development. To Learn more, see Aspire Dashboard documentation. The Aspire Dashboard 
receives data via an OpenTelemetry Collector, which you can add to your tracer provider as 
follows:

C#

See a full example of an agent with OpenTelemetry enabled in the Agent Framework 
repository .

For a plain agent, add OpenTelemetry to the chat-client or agent pipeline with UseOpenTelemetry 
or WithOpenTelemetry, as shown earlier. A HarnessAgent adds both chat-client and agent 
OpenTelemetry instrumentation by default:

C#

applicationInsightsConnectionString);
        // Format log messages. This is default to false.
        options.IncludeFormattedMessage = true; 
        options.IncludeScopes = true;
    }) 
    .SetMinimumLevel(LogLevel.Debug);
});
// Create a logger instance for your application
var logger = loggerFactory.CreateLogger<Program>();
Aspire Dashboard

using var tracerProvider = Sdk.CreateTracerProviderBuilder()
    .SetResourceBuilder(resourceBuilder)
    .AddSource(SourceName)
    .AddOtlpExporter(options => options.Endpoint = new Uri("http://localhost:4317")) 
    .Build();
Getting started

 Tip
See the .NET samples for complete runnable examples.
Use observability with Harness Agent


OpenTelemetrySourceName defaults to Experimental.Microsoft.Agents.AI. The name passed to 
AddSource must match it. Set DisableOpenTelemetry = true to omit both Harness-added
instrumentation layers.
The Harness configures instrumentation, but you still own the TracerProvider, exporters, 
credentials, flushing, and shutdown. Don't pre-instrument the same chat client and then leave 
Harness instrumentation enabled unless you intentionally want duplicate spans.
Telemetry contains metadata by default. Setting 
OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true also records prompts, responses, tool
arguments, and tool results; only enable it when the exporter and retention policy are 
appropriate for that data.
HarnessAgent is available from the Microsoft.Agents.AI.Harness package.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

using Microsoft.Agents.AI; 
using OpenTelemetry;
using OpenTelemetry.Trace;
const string SourceName = "MyApplication.Harness";
using var tracerProvider = Sdk.CreateTracerProviderBuilder()
    .AddSource(SourceName) 
    .AddOtlpExporter() 
    .Build();
AIAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    OpenTelemetrySourceName = SourceName, 
});

Next steps
Agent Skills


Evaluation
Agent Framework includes a built-in evaluation framework that lets you measure agent quality, 
safety, and correctness. You can run fast local checks during development, use Microsoft 
Foundry's cloud-based evaluators for production-grade assessment, or combine both in a single 
evaluation run.
The evaluation framework is designed around a few key principles:
Provider-agnostic — Core evaluation types and orchestration functions work with any 
evaluation provider.
Zero friction — Go from "I have an agent" to "I have eval results" with minimal code. 
Progressive disclosure — Simple scenarios require near-zero code. Advanced scenarios 
build on the same primitives.

The evaluation framework is built on three types:

Type Purpose
EvalItem A single item to evaluate — wraps the full conversation and derives query/response via a split
strategy.
Evaluator A provider that scores items — local checks, Microsoft Foundry, or any custom
implementation.
EvalResults Aggregated results from an evaluation run — pass/fail counts, per-item detail, and optional
portal links.

In .NET, the evaluation framework builds on Microsoft.Extensions.AI.Evaluation. Evaluators 
implement the IAgentEvaluator interface, and orchestration is provided through extension 
methods on AIAgent and Run.
The core types live in the Microsoft.Agents.AI namespace:

C#

Core concepts

ﾉ Expand table

using Microsoft.Agents.AI;


LocalEvaluator runs checks locally without API calls — ideal for inner-loop development, CI 
smoke tests, and fast iteration. It accepts any number of check functions and applies each one to
every item.

Agent Framework ships with built-in checks for common scenarios:

C#

Use FunctionEvaluator.Create() to wrap any function as an evaluator check. Multiple overloads 
are available depending on what data you need:

C#

Local evaluators

Built-in checks

using Microsoft.Agents.AI;
var local = new LocalEvaluator(
    EvalChecks.KeywordCheck("weather", "temperature"),  // Response must contain these 
keywords
    EvalChecks.ToolCalledCheck("get_weather")            // Agent must have called 
this tool
);
Custom function evaluators

using Microsoft.Agents.AI;
var local = new LocalEvaluator(
    // Simple: check only the response text
    FunctionEvaluator.Create("is_concise",
        (string response) => response.Split(' ').Length < 500),
    // With expected output: compare against ground truth 
    FunctionEvaluator.Create("mentions_city",
        (string response, string? expectedOutput) =>
            expectedOutput != null && response.Contains(expectedOutput, 
StringComparison.OrdinalIgnoreCase)),
    // Full context: access the complete EvalItem 
    FunctionEvaluator.Create("used_search",
        (EvalItem item) => item.Conversation.Any(m =>
            m.Text?.Contains("search", StringComparison.OrdinalIgnoreCase) == true))
);


FoundryEvals connects to Microsoft Foundry's evaluation service for cloud-based LLM-as-judge 
evaluation. Results are viewable in the Foundry portal with dashboards and comparison views.
For project setup, trace evaluation, rubric evaluators, and runnable service-specific samples, see 
Microsoft Foundry evaluation.

C#

By default, FoundryEvals runs relevance, coherence, and task adherence evaluators. When items 
contain tool definitions, it automatically adds tool call accuracy.

FoundryEvals provides constants for all built-in evaluator names:

Category Evaluators
Agent 
behavior

intent_resolution, task_adherence, task_completion, task_navigation_efficiency

Tool usage tool_call_accuracy, tool_selection, tool_input_accuracy, tool_output_utilization,
tool_call_success
Quality coherence, fluency, relevance, groundedness, response_completeness, similarity
Safety violence, sexual, self_harm, hate_unfairness

Microsoft Foundry evaluators

using Microsoft.Agents.AI.AzureAI;
var foundry = new FoundryEvals(chatConfiguration, FoundryEvals.Relevance, 
FoundryEvals.Coherence);

Available evaluators

ﾉ Expand table

７ Note
FoundryEvals requires a Microsoft Foundry project with an AI model deployment. The model 
parameter specifies which model to use as the LLM judge.
Evaluate an agent


The simplest evaluation scenario runs an agent against test queries and scores the responses. 
Provide multiple diverse queries for statistically meaningful evaluation.

C#

EvaluateAsync is an extension method on AIAgent. It runs the agent once per query, converts 
each interaction to an EvalItem, and passes the batch to the evaluator.

Run each query multiple times to detect non-deterministic behavior:

C#

Provide ground-truth expected answers to evaluate correctness. Expected outputs are paired 
positionally with queries:

C#

using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Foundry;
var foundry = new FoundryEvals(chatConfiguration, FoundryEvals.Relevance, 
FoundryEvals.Coherence);
AgentEvaluationResults results = await agent.EvaluateAsync(
    new[]
    {
        "What's the weather in Seattle?",
        "Plan a weekend trip to Portland",
        "What restaurants are near Pike Place?",
    }, 
    foundry);
results.AssertAllPassed();  // Throws if any item failed

Measure consistency with repetitions

AgentEvaluationResults results = await agent.EvaluateAsync(
    new[] { "What's the weather in Seattle?" }, 
    foundry,
    numRepetitions: 3);  // Each query runs 3 times independently 
// Results contain 3 items (1 query × 3 repetitions)
Evaluate with expected outputs

AgentEvaluationResults results = await agent.EvaluateAsync(
    new[] { "What's 2+2?", "Capital of France?" },


You can also specify expected tool calls:

C#

When you already have agent responses from logs or previous runs, evaluate them directly 
without re-running the agent:

C#

Multi-turn conversations must be split into query and response halves for evaluation. How you 
split determines what you're evaluating.

Strategy Behavior Best for
Last turn 
(default)

Split at the last user message. Everything up to it is query 
context; everything after is the response.

Response quality at a 
specific point

Full First user message is the query; the entire remainder is the
response.

Task completion and 
overall trajectory

    foundry,
    expectedOutput: new[] { "4", "Paris" });

AgentEvaluationResults results = await agent.EvaluateAsync(
    new[] { "What's the weather in NYC?" },
    new LocalEvaluator(EvalChecks.ToolCalledCheck("get_weather")), 
    expectedToolCalls: new[]
    {
        new[] { new ExpectedToolCall("get_weather") }, 
    });
Evaluate pre-existing responses

var response = await agent.RunAsync(new[] { new ChatMessage(ChatRole.User, "What's the 
weather?") });
AgentEvaluationResults results = await agent.EvaluateAsync(
    new[] { response },
    new[] { "What's the weather?" }, 
    foundry);
Conversation split strategies

ﾉ Expand table


Strategy Behavior Best for
Per-turn Each user→assistant exchange is scored independently with
cumulative context.

Fine-grained analysis

C#

You can also implement a custom splitter by implementing IConversationSplitter:

C#

Evaluate multi-agent workflows with per-agent breakdown. The framework extracts each sub-
agent's interactions and evaluates them individually, along with the workflow's overall output.

C#

// Full conversation as context
AgentEvaluationResults results = await agent.EvaluateAsync(
    new[] { "Plan a 3-day trip to Paris" }, 
    foundry,
    splitter: ConversationSplitters.Full);
// Per-turn: each exchange scored independently
var items = EvalItem.PerTurnItems(conversation);
var perTurnResults = await evaluator.EvaluateAsync(items);

public class SplitBeforeToolCall : IConversationSplitter
{
    public (IReadOnlyList<ChatMessage> QueryMessages, IReadOnlyList<ChatMessage> 
ResponseMessages) Split(
        IReadOnlyList<ChatMessage> conversation) 
    {
        // Custom split logic
        for (int i = 0; i < conversation.Count; i++) 
        {
            if (conversation[i].Text?.Contains("tool_call") == true)
                return (conversation.Take(i).ToList(), conversation.Skip(i).ToList());
        }
        return ConversationSplitters.LastTurn.Split(conversation); 
    }
}
Evaluate workflows

using Microsoft.Agents.AI;
using Microsoft.Agents.AI.AzureAI;
Run run = await workflowRunner.RunAsync(workflow, "Plan a trip to Paris");


Run local checks and cloud-based evaluators together in a single evaluation. Each evaluator 
produces its own EvalResults.

C#

AgentEvaluationResults results = await run.EvaluateAsync(
    new FoundryEvals(chatConfiguration, FoundryEvals.Relevance));
Console.WriteLine($"Overall: {results.Passed}/{results.Total}");
// Per-agent breakdown
if (results.SubResults != null)
{
    foreach (var (name, sub) in results.SubResults) 
    {
        Console.WriteLine($"  {name}: {sub.Passed}/{sub.Total}"); 
    }
}
results.AssertAllPassed();
Mix multiple evaluators

using Microsoft.Agents.AI;
using Microsoft.Agents.AI.AzureAI;
IReadOnlyList<AgentEvaluationResults> results = await agent.EvaluateAsync(
    new[] { "What's the weather in Seattle?" }, 
    evaluators: new IAgentEvaluator[]
    {
        new LocalEvaluator(
            EvalChecks.KeywordCheck("weather"),
            FunctionEvaluator.Create("is_helpful", (string r) => r.Split(' ').Length > 
10)),
        new FoundryEvals(chatConfiguration, FoundryEvals.Relevance, 
FoundryEvals.Coherence),
    });
// results[0] = local evaluator results
// results[1] = Foundry evaluator results 
foreach (var r in results)
{
    Console.WriteLine($"{r.Provider}: {r.Passed}/{r.Total}");
}
MEAI evaluators


The .NET evaluation framework integrates directly with Microsoft.Extensions.AI.Evaluation 
evaluators. Quality and safety evaluators from MEAI work without any adapter:

C#

Observability 
Agent Safety 
Microsoft Foundry evaluation overview
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/01/2026

using Microsoft.Extensions.AI.Evaluation;
using Microsoft.Extensions.AI.Evaluation.Quality; 
using Microsoft.Extensions.AI.Evaluation.Safety;
// Quality evaluators
AgentEvaluationResults results = await agent.EvaluateAsync(
    new[] { "What's the weather?" }, 
    new CompositeEvaluator(
        new RelevanceEvaluator(), 
        new CoherenceEvaluator(), 
        new GroundednessEvaluator()),
    chatConfiguration: new ChatConfiguration(evalClient));
// Safety evaluators
AgentEvaluationResults safetyResults = await agent.EvaluateAsync(
    new[] { "What's the weather?" },
    new ContentHarmEvaluator(),
    chatConfiguration: new ChatConfiguration(evalClient));

 Tip
When using MEAI evaluators, provide a chatConfiguration parameter with a chat client 
configured for the evaluation model. This client is used by the LLM-as-judge evaluators to 
score responses.
Next steps
Agent Skills 
Related content


Agent hooks
Agent Hooks is a first-class Agent Framework capability for applying governance and runtime 
controls at well-defined points in an agent's execution. It implements the framework-neutral 
AGENT-HOOKS-0.1 contract , so policy engines, approval gateways, budget guards, content 
filters, and egress controls can target one common control surface.

Agent Hooks isn't yet available for .NET. Use agent middleware, tool approval, and agent safety 
to add runtime controls to .NET agents.

Agent middleware
Agent safety
Tool approval
Agent Security with FIDES 
Observability
AGENT-HOOKS-0.1 specification
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/01/2026

） Important
Agent Hooks is a control plane, not a telemetry plane. Every interceptor returns a verdict. In
enforce mode, the framework acts on that verdict; in evaluate_only mode, it records the 
verdict without changing execution. Use observability for passive tracing, metrics, and logs.

Next steps
Understand the agent pipeline 
Related content


Agent Skills
Agent Skills are portable packages of instructions, scripts, and resources that give agents 
specialized capabilities and domain expertise. Skills follow an open specification and implement a 
progressive disclosure pattern so agents load only the context they need, when they need it.
Use Agent Skills when you want to:
Package domain expertise - Capture specialized knowledge (expense policies, legal 
workflows, data analysis pipelines) as reusable, portable packages.
Extend agent capabilities - Give agents new abilities without changing their core 
instructions.
Ensure consistency - Turn multi-step tasks into repeatable, auditable workflows. 
Enable interoperability - Reuse the same skill across different Agent Skills-compatible 
products.

A skill is a directory containing a SKILL.md file with optional subdirectories for resources:

） Important
This article covers skills loaded by an Agent Framework application at runtime. To give 
GitHub Copilot, Claude Code, Cursor, Codex, or another compatible coding agent guidance 
for building Python Agent Framework applications, install the Microsoft-maintained agent-
framework-builder-python coding-agent skill.
Skill structure

expense-report/
├── SKILL.md                          # Required - frontmatter + instructions
├── scripts/
│   └── validate.py                   # Executable code agents can run
├── references/
│   └── POLICY_FAQ.md                 # Reference documents loaded on demand 
└── assets/
    └── expense-report-template.md    # Templates and static resources
SKILL.md format


The SKILL.md file must contain YAML frontmatter followed by markdown content:

YAML

Field Required Description
name Yes Max 64 characters. Lowercase letters, numbers, and hyphens only. Must not 
start or end with a hyphen or contain consecutive hyphens. Must match the 
parent directory name.
description Yes What the skill does and when to use it. Max 1024 characters. Should include
keywords that help agents identify relevant tasks.
license No License name or reference to a bundled license file.
compatibility No Max 500 characters. Indicates environment requirements (intended product,
system packages, network access, etc.).
metadata No Arbitrary key-value mapping for additional metadata.
allowed-tools No Space-delimited list of pre-approved tools the skill may use. Experimental -
support may vary between agent implementations.

Recognized top-level field names must use the lowercase spelling shown in the table and can 
appear only once. Invalid YAML, duplicate recognized fields, incorrect field casing, or a collection 
where a scalar field is expected prevent the skill from loading. Unknown top-level fields are 
ignored for forward compatibility.
Python file-based and MCP archive loaders treat metadata keys as case-sensitive strings. An exact 
duplicate keeps the first valid value and logs a warning. Invalid metadata entries, including nested 
collections, are skipped with a warning instead of preventing the skill from loading.
The markdown body after the frontmatter contains the skill instructions - step-by-step guidance, 
examples of inputs and outputs, common edge cases, or any content that helps the agent

---
name: expense-report
description: File and validate employee expense reports according to company policy. 
Use when asked about expense submissions, reimbursement rules, or spending limits. 
license: Apache-2.0
compatibility: Requires python3
metadata:
  author: contoso-finance 
  version: "2.1"
---

ﾉ Expand table


perform the task. Keep SKILL.md under 500 lines and move detailed reference material to 
separate files.

Agent Skills use a four-stage progressive disclosure pattern to minimize context usage:
1. Advertise (~100 tokens per skill) - Skill names and descriptions are injected into the system
prompt at the start of each run, so the agent knows what skills are available.
2. Load (< 5000 tokens recommended) - When a task matches a skill's domain, the agent calls
the load_skill tool to retrieve the full SKILL.md body with detailed instructions.
3. Read resources (as needed) - The agent calls the read_skill_resource tool to fetch
supplementary files (references, templates, assets) only when required.
4. Run scripts (as needed) - The agent calls the run_skill_script tool to execute scripts
bundled with a skill.
This pattern keeps the agent's context window lean while giving it access to deep domain 
knowledge on demand.

Working with skills involves three building blocks:
Provider - AgentSkillsProvider (C#) or SkillsProvider (Python) is a context provider that 
exposes skills to an agent. It advertises the available skills in the system prompt and 
registers the tools the agent uses to load skills, read resources, and run scripts.
Sources - a source supplies skills to the provider. Skills can come from several source types:
File-based - skills discovered from SKILL.md files in filesystem directories.
Code-defined - skills defined inline in code using AgentInlineSkill (C#) or InlineSkill 
(Python).
Class-based - skills encapsulated in a class deriving from AgentClassSkill<T> (C#) or
ClassSkill (Python).
MCP-based - skills discovered from MCP (Model Context Protocol) servers via
UseMcpSkills (C#) or MCPSkillsSource (Python).

Progressive disclosure

７ Note
load_skill is always advertised. read_skill_resource is advertised only when at least one 
skill has resources. run_skill_script is advertised only when at least one skill has scripts.
Providing skills to an agent


Builder - AgentSkillsProviderBuilder (C#) assembles multiple sources into a single 
provider, applying aggregation, deduplication, caching, and optional filtering. In Python, 
compose source classes such as AggregatingSkillsSource, FilteringSkillsSource, and
DeduplicatingSkillsSource directly.
The following sections show how to create skills of each source type, then how to combine 
sources and construct a provider from them.

With a plain agent, create a skills provider, add it to the agent's context providers, and compose 
tool-approval middleware when needed. A Harness Agent can create or include the provider as 
part of its standard setup.
HarnessAgent includes AgentSkillsProvider by default and discovers file-based skills from 
Directory.GetCurrentDirectory(). To use a different source, set 
HarnessAgentOptions.AgentSkillsSource:

C#

DisableAgentSkillsProvider defaults to false. Set it to true to remove the built-in provider. 
AgentSkillsSource replaces the default current-directory source, but it doesn't expose 
AgentSkillsProviderOptions. If you need provider options such as DisableLoadSkillApproval,
disable the built-in provider and add your configured AgentSkillsProvider through
HarnessAgentOptions.AIContextProviders.

Use Agent Skills with Harness Agent

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    AgentSkillsSource = new AgentFileSkillsSource( 
        Path.Combine(AppContext.BaseDirectory, "skills")),
    ToolApprovalAgentOptions = new ToolApprovalAgentOptions 
    {
        // Auto-approve load_skill and read_skill_resource, but not run_skill_script. 
        AutoApprovalRules = [AgentSkillsProvider.ReadOnlyToolsAutoApprovalRule],
    },
    ChatOptions = new ChatOptions 
    {
        Instructions = "Use the available skills when they match the task.", 
    },
});


To run scripts from file-based skills, pass an AgentFileSkillScriptRunner delegate as the second
AgentFileSkillsSource constructor argument. Without a runner, script execution fails when 
requested.
All three skill tools require approval by default. The harness tool-approval middleware is enabled 
by default, but its default options don't auto-approve any tool. Use
AgentSkillsProvider.ReadOnlyToolsAutoApprovalRule or 
AgentSkillsProvider.AllToolsAutoApprovalRule only for skill sources you trust.

Create an AgentSkillsProvider pointing to a directory containing your skills, and add it to the 
agent's context providers. Pass a script runner to enable execution of file-based scripts found in 
skill directories:

C#

File-based skills

using Azure.AI.OpenAI; 
using Azure.Identity;
using Microsoft.Agents.AI; 
using OpenAI.Responses;
string endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")!; 
string deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
// Discover skills from the 'skills' directory 
var skillsProvider = new AgentSkillsProvider(
    Path.Combine(AppContext.BaseDirectory, "skills"));
// Create an agent with the skills provider
AIAgent agent = new AzureOpenAIClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetResponsesClient()
    .AsAIAgent(new ChatClientAgentOptions 
    {
        Name = "SkillsAgent",
        ChatOptions = new()
        {
            Instructions = "You are a helpful assistant.", 
        },
        AIContextProviders = [skillsProvider], 
    },
    model: deploymentName);

２ Warning


You can point the provider to a single parent directory - each subdirectory containing a SKILL.md 
is automatically discovered as a skill:

C#

Or pass a list of paths to search multiple root directories:

C#

The provider searches up to two levels deep.

By default, the provider recognizes resources with extensions .md, .json, .yaml, .yml, .csv, 
.xml, and .txt and scripts with extensions .py, .js, .sh, .ps1, .cs, and .csx. It searches up to
two levels deep within each skill directory. Use AgentFileSkillsSourceOptions to change these 
defaults:

C#

DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Multiple skill directories

var skillsProvider = new AgentSkillsProvider( 
    Path.Combine(AppContext.BaseDirectory, "all-skills"));

var skillsProvider = new AgentSkillsProvider(
    [
        Path.Combine(AppContext.BaseDirectory, "company-skills"),
        Path.Combine(AppContext.BaseDirectory, "team-skills"), 
    ]);

Customizing resource and script discovery

var fileOptions = new AgentFileSkillsSourceOptions
{
    AllowedResourceExtensions = [".md", ".txt"],
    AllowedScriptExtensions = [".py"],
    SearchDepth = 3, // Search up to 3 levels deep (default is 2)
    ResourceFilter = context => context.RelativeFilePath.StartsWith("references/"), 
    ScriptFilter = context => context.RelativeFilePath.StartsWith("scripts/")
                           || context.RelativeFilePath.StartsWith("tools/"),


ResourceFilter and ScriptFilter receive an AgentFileSkillFilterContext with the skill name 
and the file's relative path, letting you restrict files by location, naming convention, or any custom
logic.

Pass SubprocessScriptRunner.RunAsync as the script runner to enable execution of file-based 
scripts:

C#

SubprocessScriptRunner.RunAsync is roughly equivalent to the following:

C#

};
// Via constructor
var skillsProvider = new AgentSkillsProvider(
    Path.Combine(AppContext.BaseDirectory, "skills"), 
    fileOptions: fileOptions);
// Via builder
var skillsProvider = new AgentSkillsProviderBuilder()
    .UseFileSkill(Path.Combine(AppContext.BaseDirectory, "skills"), options: 
fileOptions)
    .Build();

Script execution

var skillsProvider = new AgentSkillsProvider( 
    Path.Combine(AppContext.BaseDirectory, "skills"),
    SubprocessScriptRunner.RunAsync);

// Simplified equivalent of what SubprocessScriptRunner.RunAsync does internally 
using System.Diagnostics;
using System.Text.Json;
static async Task<object?> RunAsync(
    AgentFileSkill skill, 
    AgentFileSkillScript script, 
    JsonElement? args,
    IServiceProvider? serviceProvider, 
    CancellationToken cancellationToken)
{
    var psi = new ProcessStartInfo("python3") 
    {
        RedirectStandardOutput = true, 
        UseShellExecute = false,
    }; 
    psi.ArgumentList.Add(script.FullPath);


The runner runs each discovered script as a local subprocess. File-based scripts expect arguments 
as a JSON array of strings - each array element becomes a positional command-line argument.

In addition to file-based skills discovered from SKILL.md files, you can define skills entirely in 
code using AgentInlineSkill. Code-defined skills are useful when:
Skill content is generated dynamically (for example, reading from a database or 
environment).
You want to keep skill definitions alongside the application code that uses them.
You need resources that execute logic at read time rather than serving static files.
Skill definitions need to be constructed at runtime from data - for example, creating a 
personalized skill for each user session based on their role or permissions.
A skill needs to close over call-site state (local variables, closures) rather than resolve 
services from a DI container.

    if (args is { ValueKind: JsonValueKind.Array } json) 
    {
        foreach (var element in json.EnumerateArray()) 
        {
            psi.ArgumentList.Add(element.GetString()!); 
        }
    }
    using var process = Process.Start(psi)!;
    string output = await process.StandardOutput.ReadToEndAsync(cancellationToken); 
    await process.WaitForExitAsync(cancellationToken);
    return output.Trim();
}

２ Warning
SubprocessScriptRunner is provided for demonstration purposes only. For production use, 
consider adding:
Sandboxing (for example, containers or isolated execution environments) 
Resource limits (CPU, memory, wall-clock timeout)
Input validation and allow-listing of executable scripts
Structured logging and audit trails
Code-defined skills

Basic code skill


Create an AgentInlineSkill with a name, description, and instructions. Attach resources using
.AddResource():

C#

Pass a factory delegate to .AddResource() to compute the content at runtime. The delegate is 
invoked each time the agent reads the resource:

C#

using Microsoft.Agents.AI;
var codeStyleSkill = new AgentInlineSkill(
    name: "code-style",
    description: "Coding style guidelines and conventions for the team", 
    instructions: """
        Use this skill when answering questions about coding style, conventions, or 
best practices for the team.
        1. Read the style-guide resource for the full set of rules.
        2. Answer based on those rules, quoting the relevant guideline where helpful. 
        """)
    .AddResource( 
        "style-guide",
        """
        # Team Coding Style Guide
        - Use 4-space indentation (no tabs)
        - Maximum line length: 120 characters
        - Use type annotations on all public methods 
        """);
var skillsProvider = new AgentSkillsProvider(codeStyleSkill);
Dynamic resources

var projectInfoSkill = new AgentInlineSkill(
    name: "project-info",
    description: "Project status and configuration information", 
    instructions: """
        Use this skill for questions about the current project.
        1. Read the environment resource for deployment configuration details. 
        2. Read the team-roster resource for information about team members. 
        """)
    .AddResource("environment", () => 
    {
        string env = Environment.GetEnvironmentVariable("APP_ENV") ?? "development"; 
        string region = Environment.GetEnvironmentVariable("APP_REGION") ?? "us-east-
1";
        return $"Environment: {env}, Region: {region}";
    }) 
    .AddResource(


Use .AddScript() to register a delegate as an executable script. Code-defined scripts run in-
process as direct delegate calls. No script runner is needed. The delegate's typed parameters are 
automatically converted into a JSON Schema that the agent uses to pass arguments:

C#

        "team-roster",
        "Alice Chen (Tech Lead), Bob Smith (Backend Engineer)");
Code-defined scripts

using System.Text.Json;
var unitConverterSkill = new AgentInlineSkill(
    name: "unit-converter",
    description: "Convert between common units using a conversion factor", 
    instructions: """
        Use this skill when the user asks to convert between units.
        1. Review the conversion-table resource to find the correct factor.
        2. Use the convert script, passing the value and factor from the table. 
        3. Present the result clearly with both units.
        """)
    .AddResource( 
        "conversion-table",
        """
        # Conversion Tables
        Formula: **result = value × factor**
        | From       | To         | Factor   | 
        |------------|------------|----------|
        | miles      | kilometers | 1.60934  | 
        | kilometers | miles      | 0.621371 | 
        | pounds     | kilograms  | 0.453592 | 
        | kilograms  | pounds     | 2.20462  | 
        """)
    .AddScript("convert", (double value, double factor) => 
    {
        double result = Math.Round(value * factor, 4);
        return JsonSerializer.Serialize(new { value, factor, result });
    });
var skillsProvider = new AgentSkillsProvider(unitConverterSkill);

７ Note
To combine code-defined skills with file-based or class-based skills in a single provider, use
AgentSkillsProviderBuilder - see Provider construction.


Class-based skills let you bundle all skill components - name, description, instructions, resources, 
and scripts - into a single C# class. This makes them easy to package and distribute as NuGet 
packages - teams can author and ship skills independently, and consumers add them with dotnet 
add package and a single .UseSkill() call. Derive from AgentClassSkill<T> (where T is your 
class), then annotate properties with [AgentSkillResource] and methods with
[AgentSkillScript] for automatic discovery:

C#

Class-based skills

using System.ComponentModel; 
using System.Text.Json;
using Microsoft.Agents.AI;
internal sealed class UnitConverterSkill : AgentClassSkill<UnitConverterSkill>
{
    public override AgentSkillFrontmatter Frontmatter { get; } = new(
        "unit-converter",
        "Convert between common units using a multiplication factor. Use when asked to 
convert miles, kilometers, pounds, or kilograms.");
    protected override string Instructions => """
        Use this skill when the user asks to convert between units.
        1. Review the conversion-table resource to find the correct factor.
        2. Use the convert script, passing the value and factor from the table. 
        3. Present the result clearly with both units.
        """;
    [AgentSkillResource("conversion-table")]
    [Description("Lookup table of multiplication factors for common unit 
conversions.")]
    public string ConversionTable => """
        # Conversion Tables
        Formula: **result = value × factor**
        | From       | To         | Factor   | 
        |------------|------------|----------|
        | miles      | kilometers | 1.60934  | 
        | kilometers | miles      | 0.621371 | 
        | pounds     | kilograms  | 0.453592 | 
        | kilograms  | pounds     | 2.20462  | 
        """;
    [AgentSkillScript("convert")]
    [Description("Multiplies a value by a conversion factor and returns the result as 
JSON.")]
    private static string ConvertUnits(double value, double factor)
    {
        double result = Math.Round(value * factor, 4);


Register the class-based skill with AgentSkillsProvider:

C#

When the [AgentSkillResource] attribute is applied to a property or method, its return value is 
used as the resource content when the agent reads the resource - use a method when the 
content needs to be computed at read time. When [AgentSkillScript] is applied to a method, 
the method is invoked when the agent calls the script. Use [Description] from
System.ComponentModel to describe each resource and script for the agent.

Skills can be discovered from MCP (Model Context Protocol) servers that expose skill resources 
under the skill:// URI scheme. The MCP server advertises skills via a skill://index.json 
discovery document, and the framework fetches skill content on demand.
MCP-based skills support two index entry types:
skill-md - The skill's SKILL.md and sibling resources are fetched on demand from the MCP 
server.
archive - The skill is distributed as a ZIP archive that the framework downloads and 
unpacks locally.

        return JsonSerializer.Serialize(new { value, factor, result }); 
    }
}

var skill = new UnitConverterSkill();
var skillsProvider = new AgentSkillsProvider(skill);

７ Note
AgentClassSkill<T> also supports overriding Resources and Scripts as collections for 
scenarios where attribute-based discovery does not fit.
MCP-based skills
７ Note
MCP-based skills require the Microsoft.Agents.AI.Mcp NuGet package. The MCP skills API is 
experimental and may change in future releases.


Use the UseMcpSkills extension method on AgentSkillsProviderBuilder to add an MCP skills 
source:

C#

For archive-type skills, use AgentMcpSkillsSourceOptions (from the Microsoft.Agents.AI.Mcp 
package) to configure extraction behavior:

C#

Basic usage

using Microsoft.Agents.AI;
using ModelContextProtocol.Client;
// Connect to the MCP server
await using McpClient client = await McpClient.CreateAsync(
    new StdioClientTransport(new() 
    {
        Name = "skills-server",
        Command = "dotnet",
        Arguments = [skillsServerPath, "--server"], 
    }));
// Build a skills provider that discovers skills over MCP 
var skillsProvider = new AgentSkillsProviderBuilder()
    .UseMcpSkills(client) 
    .Build();
// Create an agent with the MCP skills
AIAgent agent = new AzureOpenAIClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetResponsesClient()
    .AsAIAgent(new ChatClientAgentOptions 
    {
        Name = "SkillsAgent",
        ChatOptions = new()
        {
            Instructions = "You are a helpful assistant. Use available skills to 
answer the user.",
        },
        AIContextProviders = [skillsProvider], 
    },
    model: deploymentName);
Archive-type skills

var skillsProvider = new AgentSkillsProviderBuilder() 
    .UseMcpSkills(client, new AgentMcpSkillsSourceOptions
    {
        ArchiveSkillsDirectory = Path.Combine(AppContext.BaseDirectory, "extracted-


AgentMcpSkillsSourceOptions exposes the following properties to control archive extraction:
ArchiveSkillsDirectory - Base directory for extracted archives. Defaults to a unique 
subdirectory under the current working directory, generated per source instance to prevent
collisions between multiple sources.
ArchiveResourceExtensions - Allowed extensions for resources in extracted archives.
Defaults to .md, .json, .yaml, .yml, .csv, .xml, .txt.
ArchiveResourceSearchDepth - How deep to search for resources within each extracted skill
directory. Defaults to 2.
ArchiveMaxFileCount - Maximum files per archive. Archives exceeding this limit are skipped.
Defaults to 20.
ArchiveMaxSizeBytes - Maximum download size per archive. Defaults to 1 MB.
ArchiveMaxUncompressedSizeBytes - Maximum total uncompressed size per archive. Defaults 
to 1 MB.
If multiple archive members resolve to the same extracted file, the Agent Framework keeps the 
first member's content, skips later colliding members with a warning, and continues skill 
discovery.

An AgentSkillsProvider retrieves skills from one or more sources - objects that implement 
AgentSkillsSource. Sources fall into two categories: leaf sources that discover or hold skills (such
as AgentFileSkillsSource for file-based skills), and decorators that transform the output of 
another source (aggregation, deduplication, caching, and filtering). You can also create a custom 
source.
Every source implements a single method - GetSkillsAsync(AgentSkillsSourceContext context, 
CancellationToken cancellationToken = default). The AgentSkillsSourceContext carries

skills"),
        ArchiveMaxFileCount = 50,
        ArchiveMaxSizeBytes = 2 * 1024 * 1024, // 2 MB 
    })
    .Build();

） Important
Scripts bundled in archive-type skills are never executed. This is a deliberate security 
measure - executable content from remote MCP servers requires explicit trust.
Skill sources


information about the current request:
Agent - the AIAgent instance requesting skills.
Session - the AgentSession associated with the invocation, or null when there is no
session.
This context is available throughout the source pipeline, so a FilteringAgentSkillsSource 
predicate or a custom source can base its logic on it - for example, returning a different set of 
skills depending on the requesting agent.

Discovers skills from SKILL.md files on disk. Accepts one or more directory paths, an optional 
script runner, and optional AgentFileSkillsSourceOptions (documented in File-based skills).

C#

Wraps AgentSkill instances (code-defined or class-based) in memory.

C#

Combines multiple sources into one. Skills are returned in registration order with no 
deduplication or filtering applied.

C#

Leaf sources
AgentFileSkillsSource

var source = new AgentFileSkillsSource( 
    [Path.Combine(AppContext.BaseDirectory, "skills")],
    scriptRunner: SubprocessScriptRunner.RunAsync,
    options: new AgentFileSkillsSourceOptions { SearchDepth = 3 });

AgentInMemorySkillsSource

var source = new AgentInMemorySkillsSource([volumeConverterSkill, 
temperatureConverter]);
Combinators
AggregatingAgentSkillsSource

var aggregated = new AggregatingAgentSkillsSource([fileSource, inMemorySource]);


Decorators wrap an inner source and transform its output. They can be chained to build a 
pipeline.

Removes duplicate skill names (case-insensitive, first occurrence wins). Duplicates are logged at 
warning level.

C#

Caches the skill list returned by the inner source. Concurrent callers are serialized per cache key 
so only one fetch runs at a time. Accepts optional CachingAgentSkillsSourceOptions:
RefreshInterval ( TimeSpan?) - when set, cached results expire after this interval and the 
inner source is re-invoked. When null (the default), cached results never expire.
CacheIsolationKeySelector ( Func<AgentSkillsSourceContext, string?>?) - returns a cache 
key to isolate cached results by context (for example, per tenant). When null, all callers 
share a single cache bucket.

C#

Applies a predicate to include or exclude skills. The predicate receives the skill and an
AgentSkillsSourceContext.

C#

Decorators

DeduplicatingAgentSkillsSource

var deduplicated = new DeduplicatingAgentSkillsSource(innerSource);

CachingAgentSkillsSource

var cached = new CachingAgentSkillsSource(innerSource, new 
CachingAgentSkillsSourceOptions
{
    RefreshInterval = TimeSpan.FromMinutes(5) 
});

FilteringAgentSkillsSource

var filtered = new FilteringAgentSkillsSource(
    innerSource,
    (skill, context) => skill.Frontmatter.Name != "experimental-skill");


When the built-in sources do not cover your scenario, implement your own. Subclass 
AgentSkillsSource for a leaf source (one that produces skills from a new origin such as a
database or remote service), or subclass DelegatingAgentSkillsSource for a decorator that 
transforms another source's output.

Derive from AgentSkillsSource and implement GetSkillsAsync. The AgentSkillsSourceContext 
argument lets the source tailor its result to the current request - for example, returning a different 
set of skills depending on the requesting agent. Override Dispose(bool) if the source owns 
resources such as a client or connection.

C#

Derive from DelegatingAgentSkillsSource, call InnerSource.GetSkillsAsync, and transform or 
observe the result. This is the same pattern the built-in caching, deduplication, and filtering 
decorators use. For example, a decorator that records how many skills were returned per request 
without changing the result:

C#

Custom sources

Leaf source

public sealed class TenantSkillsSource : AgentSkillsSource
{
    private readonly ISkillStore _store;
    public TenantSkillsSource(ISkillStore store) 
    {
        _store = store;
    }
    public override async Task<IList<AgentSkill>> GetSkillsAsync(
        AgentSkillsSourceContext context, 
        CancellationToken cancellationToken = default)
    {
        // Use the requesting agent to decide which skills to load.
        var tenantId = context.Agent.Name ?? "default";
        return await _store.GetSkillsForTenantAsync(tenantId, cancellationToken);
    }
}
Custom decorator

public sealed class MetricsAgentSkillsSource : DelegatingAgentSkillsSource
{


Both custom sources can be passed to AgentSkillsProvider directly or nested inside a larger 
pipeline, just like the built-in sources.

AgentSkillsProvider is the component that exposes skills to an agent. It wraps one or more 
sources and registers the load_skill, read_skill_resource, and run_skill_script tools. There
are three ways to create one:
1. AgentSkillsProviderBuilder - composes multiple skill types into one provider with 
automatic aggregation, deduplication, caching, and optional filtering. Best for scenarios that
combine file-based, code-defined, class-based, and MCP-based skills.
2. Direct source composition - construct the source pipeline yourself using the public
AgentSkillsSource classes. No automatic caching or deduplication is applied - you control 
the full pipeline. Best when you need control over ordering, conditional logic, or custom 
decorator behavior.
3. Convenience constructors - create a provider from a file path or skill instance(s) directly.
Automatically applies deduplication and caching. Best for single-source scenarios.

Use AgentSkillsProviderBuilder when you need any of the following:

    private readonly ILogger<MetricsAgentSkillsSource> _logger;
    public MetricsAgentSkillsSource( 
        AgentSkillsSource innerSource,
        ILogger<MetricsAgentSkillsSource> logger) 
        : base(innerSource)
    {
        _logger = logger;
    }
    public override async Task<IList<AgentSkill>> GetSkillsAsync(
        AgentSkillsSourceContext context, 
        CancellationToken cancellationToken = default)
    {
        var skills = await base.GetSkillsAsync(context, cancellationToken);
        _logger.LogInformation(
            "Returned {SkillCount} skills to agent {AgentName}.", 
            skills.Count,
            context.Agent.Name);
        return skills;
    }
}

Provider construction

Using AgentSkillsProviderBuilder


Mixed skill types - combine file-based, code-defined ( AgentInlineSkill), class-based 
( AgentClassSkill), and MCP-based skills in a single provider.
Skill filtering - include or exclude skills using a predicate.

Combine multiple skill types in one provider by chaining UseFileSkill, UseSkill, UseMcpSkills, 
and UseFileScriptRunner:

C#

Use UseFilter to include only the skills that meet your criteria - for example, to load skills from a 
shared directory but exclude experimental ones:

C#

When the builder does not offer the control you need, compose source classes yourself and pass 
the resulting pipeline to AgentSkillsProvider. See Skill sources for the full list of available 
sources and their options.

Mixed skill types

var skillsProvider = new AgentSkillsProviderBuilder() 
    .UseFileSkill(Path.Combine(AppContext.BaseDirectory, "skills"))  // file-based 
skills
    .UseSkill(volumeConverterSkill)                                  // 
AgentInlineSkill
    .UseSkill(temperatureConverter)                                  // 
AgentClassSkill
    .UseMcpSkills(mcpClient)                                         // MCP-based 
skills
    .UseFileScriptRunner(SubprocessScriptRunner.RunAsync)            // runner for 
file scripts 
    .Build();
Skill filtering

var approvedSkillNames = new HashSet<string> { "expense-report", "code-style" };
var skillsProvider = new AgentSkillsProviderBuilder() 
    .UseFileSkill(Path.Combine(AppContext.BaseDirectory, "skills"))
    .UseFilter((skill, context) => 
approvedSkillNames.Contains(skill.Frontmatter.Name))
    .Build();
Composing sources directly


The following example builds a comparable multi-source pipeline, but gives you explicit control 
over each decorator:

C#

For single-source scenarios, use the AgentSkillsProvider constructors directly. These 
automatically apply deduplication and caching without requiring a builder or manual source 
composition.
From a file path:

C#

From skill instances:

// 1. Create the leaf sources
var fileSource = new AgentFileSkillsSource(
    [Path.Combine(AppContext.BaseDirectory, "skills")], 
    SubprocessScriptRunner.RunAsync);
var inMemorySource = new AgentInMemorySkillsSource(
    [volumeConverterSkill, temperatureConverter]);
// 2. Aggregate them into one source
var aggregated = new AggregatingAgentSkillsSource([fileSource, inMemorySource]);
// 3. Add deduplication and caching decorators
var deduplicated = new DeduplicatingAgentSkillsSource(aggregated); 
var cached = new CachingAgentSkillsSource(deduplicated);
// 4. Create the provider, transferring source ownership 
var skillsProvider = new AgentSkillsProvider(
    cached,
    options: new AgentSkillsProviderOptions(), 
    ownsSource: true);

７ Note
When ownsSource is true, disposing the provider also disposes the entire source pipeline. 
Set it to false if you manage the source lifecycle yourself.
Convenience constructors

var skillsProvider = new AgentSkillsProvider( 
    Path.Combine(AppContext.BaseDirectory, "skills"),
    scriptRunner: SubprocessScriptRunner.RunAsync);


C#

By default, the builder wraps the source pipeline with a CachingAgentSkillsSource that caches the 
list of skills returned by the underlying sources. Once the skills are resolved on the first request, 
subsequent requests reuse the cached list without re-querying the sources. To disable caching
(for example, during development when skill definitions change frequently), use
DisableCaching() on the builder:

C#

All tools exposed by AgentSkillsProvider ( load_skill, read_skill_resource, run_skill_script) 
require approval by default. When a tool call requires approval, the agent pauses and returns a
ToolApprovalRequestContent instead of executing immediately. Use UseToolApproval middleware 
with auto-approval rules to selectively bypass prompts for trusted operations:

C#

var skillsProvider = new AgentSkillsProvider(volumeConverterSkill, 
temperatureConverter);
Caching behavior

var skillsProvider = new AgentSkillsProviderBuilder() 
    .UseFileSkill(Path.Combine(AppContext.BaseDirectory, "skills"))
    .UseFileScriptRunner(SubprocessScriptRunner.RunAsync) 
    .DisableCaching()
    .Build();

７ Note
Disabling caching is useful during development when skill content changes frequently. In 
production, leave caching enabled (the default) for better performance.
Tool approval

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var skillsProvider = new AgentSkillsProvider( 
    Path.Combine(AppContext.BaseDirectory, "skills"),
    SubprocessScriptRunner.RunAsync);
AIAgent agent = new AzureOpenAIClient(new Uri(endpoint), new DefaultAzureCredential())


To auto-approve all skill tools including script execution:

C#

Use AgentSkillsProviderOptions to disable approval for individual tools, removing them from the 
approval flow entirely:

C#

When some tools require approval and others do not in the same response, the model may call 
both types simultaneously. Set EnableNonApprovalRequiredFunctionBypassing so that approval-
free tools execute immediately while the user is prompted only for the remaining ones:

    .GetResponsesClient()
    .AsAIAgent(new ChatClientAgentOptions 
    {
        Name = "SkillsAgent",
        ChatOptions = new() { Instructions = "You are a helpful assistant." }, 
        AIContextProviders = [skillsProvider],
    },
    model: deploymentName) 
    .AsBuilder()
    .UseToolApproval(new ToolApprovalAgentOptions 
    {
        // Auto-approve read-only skill tools (load_skill, read_skill_resource). 
        // run_skill_script still requires explicit user approval. 
        AutoApprovalRules = [AgentSkillsProvider.ReadOnlyToolsAutoApprovalRule],
    }) 
    .Build();

.UseToolApproval(new ToolApprovalAgentOptions
{
    AutoApprovalRules = [AgentSkillsProvider.AllToolsAutoApprovalRule],
})
Disabling approval for specific tools

var skillsProvider = new AgentSkillsProvider( 
    Path.Combine(AppContext.BaseDirectory, "skills"),
    SubprocessScriptRunner.RunAsync, 
    options: new AgentSkillsProviderOptions 
    {
        DisableLoadSkillApproval = true,
        DisableReadSkillResourceApproval = true,
        // DisableRunSkillScriptApproval remains false - scripts still require 
approval
    });


C#

When tools require approval (and no auto-approval rule matches), the agent returns 
ToolApprovalRequestContent items that must be approved or rejected before continuing:

C#

AIAgent agent = new AzureOpenAIClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetResponsesClient()
    .AsAIAgent(new ChatClientAgentOptions 
    {
        Name = "SkillsAgent",
        ChatOptions = new() { Instructions = "You are a helpful assistant." }, 
        AIContextProviders = [skillsProvider], 
        EnableNonApprovalRequiredFunctionBypassing = true,
    },
    model: deploymentName) 
    .AsBuilder()
    .UseToolApproval() 
    .Build();
Handling approval requests

AgentSession session = await agent.CreateSessionAsync();
AgentResponse response = await agent.RunAsync("Convert 26.2 miles to kilometers", 
session);
List<ToolApprovalRequestContent> approvalRequests = response.Messages
    .SelectMany(m => m.Contents) 
    .OfType<ToolApprovalRequestContent>() 
    .ToList();
while (approvalRequests.Count > 0)
{
    List<ChatMessage> userInputResponses = approvalRequests
        .ConvertAll(request =>
        {
            var toolCall = (FunctionCallContent)request.ToolCall; 
            Console.WriteLine($"Approve {toolCall.Name}? (Y/N)"); 
            bool approved = Console.ReadLine()?.Equals("Y", 
StringComparison.OrdinalIgnoreCase) ?? false;
            return new ChatMessage(ChatRole.User, [request.CreateResponse(approved)]);
        });
    response = await agent.RunAsync(userInputResponses, session); 
    approvalRequests = response.Messages
        .SelectMany(m => m.Contents) 
        .OfType<ToolApprovalRequestContent>() 
        .ToList();
}


By default, when a skill script execution fails, the exception propagates to the underlying 
FunctionInvokingChatClient. If its IncludeDetailedErrors property is set to true, the exception
message is forwarded to the model, enabling it to self-correct by retrying with different 
arguments:

C#

If you cannot configure FunctionInvokingChatClient directly, set 
AgentSkillsProviderOptions.IncludeDetailedErrors instead. This catches the exception at the
skills provider level and returns the error message directly to the model:

C#

Script error details

AIAgent agent = new AzureOpenAIClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetResponsesClient() 
    .AsAIAgent(
        options: new ChatClientAgentOptions 
        {
            Name = "SkillsAgent",
            ChatOptions = new()
            {
                Instructions = "You are a helpful assistant.",
            },
            AIContextProviders = [skillsProvider], 
        },
        model: deploymentName,
        clientFactory: client => client
            .AsBuilder()
            .UseFunctionInvocation(configure: (c) => c.IncludeDetailedErrors = true) 
            .Build());

var skillsProvider = new AgentSkillsProvider( 
    Path.Combine(AppContext.BaseDirectory, "skills"),
    SubprocessScriptRunner.RunAsync, 
    options: new AgentSkillsProviderOptions 
    {
        IncludeDetailedErrors = true, 
    });

２ Warning
Either approach may disclose raw exception details to the model. Exception messages can 
contain sensitive information such as connection strings, file paths, or internal service names.


By default, the skills provider injects a system prompt that lists available skills and instructs the 
agent to use load_skill and read_skill_resource. You can customize this prompt:

C#

Skill resource and script functions can receive external application context supplied at runtime.
Skill resource and script delegates can declare an IServiceProvider parameter that the Agent 
Framework injects automatically. This lets skills resolve registered application services on 
demand.

Register your application services and pass the built IServiceProvider to the agent via the
services parameter:

C#

Additionally, if skills or scripts originate from untrusted sources, a maliciously crafted script 
could throw an exception whose message embeds a prompt-injection payload.
Custom system prompt

var skillsProvider = new AgentSkillsProvider(
    skillPath: Path.Combine(AppContext.BaseDirectory, "skills"),
    options: new AgentSkillsProviderOptions 
    {
        SkillsInstructionPrompt = """
            You have skills available. Here they are:
            {skills}
            When a task matches a skill, use load_skill to retrieve instructions, 
            then read_skill_resource for referenced resources, and run_skill_script 
for scripts.
            """
    });

７ Note
The custom template must contain {skills} as the placeholder for the generated skills list. 
Literal braces must be escaped as {{ and }}.
Injecting services and runtime arguments

Setup


Declare IServiceProvider as a parameter in AddResource or AddScript delegates - the framework 
resolves and injects it automatically when the agent reads a resource or runs a script:

C#

Annotate methods with [AgentSkillResource] or [AgentSkillScript] and declare an 
IServiceProvider parameter - the framework discovers these members via reflection and injects

using Microsoft.Extensions.DependencyInjection;
// Register application services
ServiceCollection services = new(); 
services.AddSingleton<ConversionService>();
IServiceProvider serviceProvider = services.BuildServiceProvider();
// Create the agent and pass the service provider
AIAgent agent = new AzureOpenAIClient(new Uri(endpoint), new DefaultAzureCredential())
    .GetResponsesClient() 
    .AsAIAgent(
        options: new ChatClientAgentOptions 
        {
            Name = "ConverterAgent",
            ChatOptions = new() { Instructions = "You are a helpful assistant." }, 
            AIContextProviders = [skillsProvider],
        },
        model: deploymentName,
        services: serviceProvider);
Code-defined skills with DI

var distanceSkill = new AgentInlineSkill(
    name: "distance-converter",
    description: "Convert between distance units (miles and kilometers).", 
    instructions: """
        Use this skill when the user asks to convert between miles and kilometers. 
        1. Read the distance-table resource for conversion factors.
        2. Use the convert script to compute the result.
        """)
    .AddResource("distance-table", (IServiceProvider sp) => 
    {
        return sp.GetRequiredService<ConversionService>().GetDistanceTable();
    })
    .AddScript("convert", (double value, double factor, IServiceProvider sp) => 
    {
        return sp.GetRequiredService<ConversionService>().Convert(value, factor); 
    });
Class-based skills with DI


the service provider automatically:

C#
internal sealed class WeightConverterSkill : AgentClassSkill<WeightConverterSkill>
{
    public override AgentSkillFrontmatter Frontmatter { get; } = new(
        "weight-converter",
        "Convert between weight units (pounds and kilograms).");
    protected override string Instructions => """
        Use this skill when the user asks to convert between pounds and kilograms.
        1. Read the weight-table resource for conversion factors. 
        2. Use the convert script to compute the result.
        """;
    [AgentSkillResource("weight-table")]
    [Description("Lookup table of multiplication factors for weight conversions.")] 
    private static string GetWeightTable(IServiceProvider serviceProvider)
    {
        return serviceProvider.GetRequiredService<ConversionService> 
().GetWeightTable();
    }
    [AgentSkillScript("convert")]
    [Description("Multiplies a value by a conversion factor and returns the result as 
JSON.")]
    private static string Convert(double value, double factor, IServiceProvider 
serviceProvider)
    {
        return serviceProvider.GetRequiredService<ConversionService>().Convert(value, 
factor);
    }
}

 Tip
Class-based skills can also resolve dependencies through their constructor. Register the skill 
class in the ServiceCollection and resolve it from the container instead of calling new 
directly:

C#

This is useful when the skill class itself needs injected services beyond what the resource and 
script delegates use.

services.AddSingleton<WeightConverterSkill>();
var weightSkill = serviceProvider.GetRequiredService<WeightConverterSkill>();


Agent Skills should be treated like any third-party code you bring into your project.Because skill 
instructions are injected into the agent's context - and skills can include scripts - applying the 
same level of review and governance you would to an open-source dependency is essential.
Review before use - Read all skill content ( SKILL.md, scripts, and resources) before 
deploying. Verify that a script's actual behavior matches its stated intent. Check for 
adversarial instructions that attempt to bypass safety guidelines, exfiltrate data, or modify
agent configuration files.
Source trust - Only install skills from trusted authors or vetted internal contributors. Prefer 
skills with clear provenance, version control, and active maintenance. Watch for 
typosquatted skill names that mimic popular packages.
Sandboxing - Run skills that include executable scripts in isolated environments. Limit 
filesystem, network, and system-level access to only what the skill requires. Require explicit 
user confirmation before executing potentially sensitive operations.
Audit and logging - Record which skills are loaded, which resources are read, and which 
scripts are executed. This gives you an audit trail to trace agent behavior back to specific 
skill content if something goes wrong.

Agent Skills and Agent Framework Workflows both extend what agents can do, but they work in 
fundamentally different ways. Choose the approach that best matches your requirements:
Control - With a skill, the AI decides how to execute the instructions. This is ideal when you 
want the agent to be creative or adaptive. With a workflow, you explicitly define the 
execution path. Use workflows when you need deterministic, predictable behavior. 
Resilience - A skill runs within a single agent turn. If something fails, the entire operation 
must be retried. Workflows support checkpointing, so they can resume from the last 
successful step after a failure. Choose workflows when the cost of re-executing the entire 
process is high.
Side effects - Skills are suitable when operations are idempotent or low-risk. Prefer 
workflows when steps produce side effects (sending emails, charging payments) that should 
not be repeated on retry.
Complexity - Skills are best for focused, single-domain tasks that one agent can handle. 
Workflows are better suited for multi-step business processes that coordinate multiple 
agents, human approvals, or external system integrations.

Security best practices

When to use skills vs. workflows


Agent Skills specification 
