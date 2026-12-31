Semantic Kernel to Agent Framework 
Migration Guide

Simplified API: Reduced complexity and boilerplate code.
Better Performance: Optimized object creation and memory usage. 
Unified Interface: Consistent patterns across different AI providers. 
Enhanced Developer Experience: More intuitive and discoverable APIs.
The following sections summarize the key differences between Semantic Kernel Agent Framework 
and Microsoft Agent Framework to help you migrate your code.

C#

Agent Framework namespaces are under Microsoft.Agents.AI. Agent Framework uses the core 
AI message and content types from Microsoft.Extensions.AI for communication between 
components.

C#

Benefits of Microsoft Agent Framework

1. Namespace Updates
Semantic Kernel

using Microsoft.SemanticKernel;
using Microsoft.SemanticKernel.Agents;
Agent Framework

using Microsoft.Extensions.AI; 
using Microsoft.Agents.AI;
2. Agent Creation Simplification
Semantic Kernel


Every agent in Semantic Kernel depends on a Kernel instance and has an empty Kernel if not 
provided.

C#

Microsoft Foundry requires an agent resource to be created in the cloud before creating a local 
agent class that uses it.

C#

Agent creation in Agent Framework is made simpler with extensions provided by all main 
providers.

C#

 Kernel kernel = Kernel 
    .AddOpenAIChatClient(modelId, apiKey)
    .Build();
 ChatCompletionAgent agent = new() { Instructions = ParrotInstructions, Kernel = 
kernel };

PersistentAgentsClient azureAgentClient = 
AzureAIAgent.CreateAgentsClient(azureEndpoint, new DefaultAzureCredential());
PersistentAgent definition = await azureAgentClient.Administration.CreateAgentAsync(
    deploymentName,
    instructions: ParrotInstructions);
AzureAIAgent agent = new(definition, azureAgentClient);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Agent Framework

AIAgent openAIAgent = chatClient.AsAIAgent(instructions: ParrotInstructions); 
AIAgent azureFoundryAgent = aiProjectClient.AsAIAgent(model: deploymentName, 
instructions: ParrotInstructions);


Additionally, for hosted agent providers you can also use the AsAIAgent method to retrieve an 
agent from an existing hosted agent record.

C#

The caller has to know the thread type and create it manually.

C#

The agent is responsible for creating the session.

C#

This case applies exclusively to a few AI providers that still provide hosted threads.

Threads have a self deletion method.
OpenAI Assistants Provider:

AIAgent openAIAssistantAgent = await assistantClient.CreateAIAgentAsync(instructions: 
ParrotInstructions);

ProjectsAgentRecord agentRecord = await 
aiProjectClient.AgentAdministrationClient.GetAgentAsync(agentName); 
AIAgent azureFoundryAgent = aiProjectClient.AsAIAgent(agentRecord);
3. Agent Thread/Session Creation
Semantic Kernel

// Create a thread for the agent conversation.
AgentThread thread = new OpenAIAssistantAgentThread(this.AssistantClient); 
AgentThread thread = new AzureAIAgentThread(this.Client);
AgentThread thread = new OpenAIResponseAgentThread(this.Client);
Agent Framework

// New.
AgentSession session = await agent.CreateSessionAsync();
4. Hosted Agent Thread/Session Cleanup

Semantic Kernel


C#

Agent Framework doesn't have a chat history or session deletion API in the AgentSession type as 
not all providers support hosted chat history or chat history deletion.
If you require chat history deletion and the provider allows it, the caller should keep track of the 
created sessions and delete their associated chat hsitory later when necessary via the provider's 
SDK.
OpenAI Assistants Provider:

C#

To expose a function as a tool, you must:
1. Decorate the function with a [KernelFunction] attribute.
2. Have a Plugin class or use the KernelPluginFactory to wrap the function. 
3. Have a Kernel to add your plugin to.
4. Pass the Kernel to the agent.

C#

await thread.DeleteAsync();
Agent Framework
７ Note
OpenAI Responses introduced a new conversation model that simplifies how conversations 
are handled. This change simplifies hosted chat history management compared to the now 
deprecated OpenAI Assistants model. For more information, see the OpenAI Assistants
migration guide .

await assistantClient.DeleteThreadAsync(session.ConversationId); 
5. Tool Registration
Semantic Kernel

KernelFunction function = KernelFunctionFactory.CreateFromMethod(GetWeather); 
KernelPlugin plugin = KernelPluginFactory.CreateFromFunctions("KernelPluginName", 


In Agent Framework, in a single call you can register tools directly in the agent creation process.

C#

Key differences can be seen in the method names from Invoke to Run, return types, and 
parameters AgentRunOptions.

The Non-Streaming uses a streaming pattern 
IAsyncEnumerable<AgentResponseItem<ChatMessageContent>> for returning multiple agent
messages.

C#

The Non-Streaming returns a single AgentResponse with the agent response that can contain 
multiple messages. The text result of the run is available in AgentResponse.Text or
AgentResponse.ToString(). All messages created as part of the response are returned in the 
AgentResponse.Messages list. This might include tool call messages, function results, reasoning
updates, and final results.

C#

[function]);
Kernel kernel = ... // Create kernel 
kernel.Plugins.Add(plugin);
ChatCompletionAgent agent = new() { Kernel = kernel, ... };
Agent Framework

AIAgent agent = chatClient.AsAIAgent(tools: [AIFunctionFactory.Create(GetWeather)]); 
6. Agent Non-Streaming Invocation

Semantic Kernel

await foreach (AgentResponseItem<ChatMessageContent> result in 
agent.InvokeAsync(userInput, thread, agentOptions))
{
    Console.WriteLine(result.Message);
}
Agent Framework


The key differences are in the method names from Invoke to Run, return types, and parameters
AgentRunOptions.

C#

Agent Framework has a similar streaming API pattern, with the key difference being that it returns
AgentResponseUpdate objects that include more agent-related information per update.
All updates produced by any service underlying the AIAgent are returned. The textual result of 
the agent is available by concatenating the AgentResponse.Text values.

C#

Problem: Semantic Kernel plugin methods need [KernelFunction] attributes.

C#

AgentResponse agentResponse = await agent.RunAsync(userInput, session); 
7. Agent Streaming Invocation

Semantic Kernel

await foreach (StreamingChatMessageContent update in 
agent.InvokeStreamingAsync(userInput, thread))
{
    Console.Write(update);
}
Agent Framework

await foreach (AgentResponseUpdate update in agent.RunStreamingAsync(userInput, 
session))
{
    Console.Write(update); // Update is ToString() friendly
}
8. Tool Function Signatures

public class MenuPlugin
{
    [KernelFunction] // Required.


Solution: Agent Framework can use methods directly without attributes.

C#

Problem: Complex options setup in Semantic Kernel.

C#

Solution: Simplified options in Agent Framework.

C#

A Kernel registration is required in the service container to be able to create an agent, as every 
agent abstraction needs to be initialized with a Kernel property.

    public static MenuItem[] GetMenu() => ...;
}

public class MenuTools
{
    [Description("Get menu items")] // Optional description. 
    public static MenuItem[] GetMenu() => ...;
}
9. Options Configuration

OpenAIPromptExecutionSettings settings = new() { MaxTokens = 1000 }; 
AgentInvokeOptions options = new() { KernelArguments = new(settings) };

ChatClientAgentRunOptions options = new(new() { MaxOutputTokens = 1000 });

） Important
This example shows passing implementation-specific options to a ChatClientAgent. Not all 
AIAgents support ChatClientAgentRunOptions. ChatClientAgent is provided to build agents
based on underlying inference services, and therefore supports inference options like
MaxOutputTokens.
10. Dependency Injection
Semantic Kernel


Semantic Kernel uses the Agent type as the base abstraction class for agents.

C#

Agent Framework provides the AIAgent type as the base abstraction class.

C#

Semantic Kernel provides specific agent classes for various services, for example:
ChatCompletionAgent for use with chat-completion-based inference services. 
OpenAIAssistantAgent for use with the OpenAI Assistants service. 
AzureAIAgent for use with the Foundry Agent Service.

Agent Framework supports all the mentioned services via a single agent type, ChatClientAgent.
ChatClientAgent can be used to build agents using any underlying service that provides an SDK 
that implements the IChatClient interface.

services.AddKernel().AddProvider(...); 
serviceContainer.AddKeyedSingleton<SemanticKernel.Agents.Agent>(
    TutorName,
    (sp, key) =>
        new ChatCompletionAgent() 
        {
            // Passing the kernel is required.
            Kernel = sp.GetRequiredService<Kernel>(), 
        });
Agent Framework

services.AddKeyedSingleton<AIAgent>(() => client.AsAIAgent(...)); 
11. Agent Type Consolidation
Semantic Kernel

Agent Framework

Next steps
Quickstart Guide


Last updated on 08/25/2026


Semantic Kernel to Agent Framework 
Migration Samples
See the Semantic Kernel repository for detailed per agent type code samples showing the 
Agent Framework equivalent code for Semantic Kernel features.

Last updated on 09/08/2026

Next steps
Support


A2A SDK v1 Migration Guide
The Agent Framework's A2A integration packages have been updated to use A2A SDK v1, 
replacing the previous v0.3 dependency. This is a breaking change that affects both the A2A 
Agent (client-side) and A2A Hosting (server-side) packages.
This guide covers the changes you need to make to migrate your existing code.

Area Old New
Server 
registration

Not needed (handled by
MapA2A)

builder.AddA2AServer("agent-name")

Endpoint 
mapping

app.MapA2A(agent, path, 
agentCard) (various overloads)

app.MapA2AHttpJson("agent-name", path) 
app.MapA2AJsonRpc("agent-name", path)
Agent card Inline parameter in MapA2A() app.MapWellKnownAgentCard(card) 
Hosting
options

A2AHostingOptions A2AServerRegistrationOptions

Protocol 
selection

JSON-RPC only, not 
configurable

HTTP+JSON preferred, JSON-RPC fallback. Configurable 
via A2AClientOptions.PreferredBindings

Package: Microsoft.Agents.AI.A2A

The factory methods for creating an AIAgent from A2A endpoints
( A2ACardResolver.GetAIAgentAsync(), AgentCard.AsAIAgent(), A2AClient.AsAIAgent()) now accept 
an optional A2AClientOptions parameter for configuring client behavior. This parameter did not 
exist before.

７ Note
This guide covers changes to the Agent Framework's A2A abstraction layer.
Quick reference

ﾉ Expand table

A2A Agent

Factory method signature changes


Before:

C#

After:

C#

Protocol selection is a new capability.
You can explicitly control which protocol binding is used via A2AClientOptions.PreferredBindings:

C#

AIAgent agent = await resolver.GetAIAgentAsync();

A2AClientOptions options = new()
{
    PreferredBindings = [ProtocolBindingNames.HttpJson]
};
AIAgent agent = await resolver.GetAIAgentAsync(options: options);
Protocol selection
） Important
The default protocol has changed. Previously, the A2A Agent always used JSON-RPC (via
A2AClient). Now, the default is HTTP+JSON with JSON-RPC as a fallback. If the remote 
agent supports both bindings, requests will silently switch to HTTP+JSON. Set
A2AClientOptions.PreferredBindings to [ProtocolBindingNames.JsonRpc] to preserve the 
previous behavior.

A2AClientOptions options = new()
{
    // Explicitly prefer JSON-RPC to maintain previous behavior 
    PreferredBindings = [ProtocolBindingNames.JsonRpc]
};
AIAgent agent = await resolver.GetAIAgentAsync(options: options);

７ Note
The remote A2A agent must support the selected protocol binding.


Packages:
Microsoft.Agents.AI.Hosting.A2A - Core hosting logic (server registration, request 
handling, session management).
Microsoft.Agents.AI.Hosting.A2A.AspNetCore - ASP.NET Core endpoint mapping for A2A 
protocol bindings. This package transitively includes the core package.

A2A server registration is now a separate, explicit step. Previously, MapA2A handled server setup, 
endpoint mapping, and agent card serving in one call. Now you register the A2A server during 
service configuration, map endpoints, and serve the agent card separately.
Before:
MapA2A combined all three concerns. It had overloads for different ways to reference the agent, 
with optional AgentCard and Action<ITaskManager> parameters:

C#

The AIAgent class also had a MapA2A extension method in the Microsoft.Agents.AI.Hosting.A2A 
package that returned an ITaskManager:

C#

A2A Hosting

Server registration

// Using an IHostedAgentBuilder
app.MapA2A(agentBuilder, "/a2a/weather-agent");
app.MapA2A(agentBuilder, "/a2a/weather-agent", agentCard); 
app.MapA2A(agentBuilder, "/a2a/weather-agent", configureTaskManager); 
app.MapA2A(agentBuilder, "/a2a/weather-agent", agentCard, configureTaskManager);
// Using an agent name string
app.MapA2A("weather-agent", "/a2a/weather-agent");
app.MapA2A("weather-agent", "/a2a/weather-agent", agentCard); 
app.MapA2A("weather-agent", "/a2a/weather-agent", configureTaskManager); 
app.MapA2A("weather-agent", "/a2a/weather-agent", agentCard, configureTaskManager);
// Using an AIAgent instance
app.MapA2A(agent, "/a2a/weather-agent");
app.MapA2A(agent, "/a2a/weather-agent", agentCard);
app.MapA2A(agent, "/a2a/weather-agent", configureTaskManager); 
app.MapA2A(agent, "/a2a/weather-agent", agentCard, configureTaskManager);
// Using an ITaskManager directly 
app.MapA2A(taskManager, "/a2a/weather-agent");


After:
Server registration and endpoint mapping are now separate steps. AddA2AServer registers the 
server, and MapA2AHttpJson / MapA2AJsonRpc map protocol-specific endpoints:

C#

For details on how AddA2AServer works and how to override its defaults, see A2A Hosting.

Each mapping method has overloads for IHostedAgentBuilder, AIAgent, or string agentName:
Before:

C#

// Using AIAgent extension method
ITaskManager taskManager = agent.MapA2A(); 
ITaskManager taskManager = agent.MapA2A(agentCard);

７ Note
The ITaskManager return value is no longer exposed. Use AddA2AServer(agent) instead; the 
underlying IAgentHandler is resolved internally by the A2A server.

// Using an IHostedAgentBuilder (returned by AddAIAgent)
var agentBuilder = builder.AddAIAgent("weather-agent", instructions: "You are a 
helpful weather assistant.");
agentBuilder.AddA2AServer();
// Using an agent name string 
builder.AddA2AServer("weather-agent");
// Using an AIAgent instance 
builder.AddA2AServer(agent);
// Using IServiceCollection directly 
builder.Services.AddA2AServer("weather-agent"); 
builder.Services.AddA2AServer(agent);

Endpoint mapping

app.MapA2A(agentBuilder, path: "/a2a/weather-agent", agentCard: new()
{
    Name = "WeatherAgent",
    Description = "A helpful weather assistant.", 
    Version = "1.0"
});


After:

C#

You can map both bindings simultaneously so that clients can choose their preferred transport.

Agent card configuration has moved from an inline parameter on MapA2A to a dedicated call. The 
card is served at the A2A standard well-known path.
Before:

C#

After:

C#

// Using an IHostedAgentBuilder
app.MapA2AHttpJson(agentBuilder, "/a2a/weather-agent");  // HTTP+JSON 
app.MapA2AJsonRpc(agentBuilder, "/a2a/weather-agent");   // JSON-RPC
// Using an AIAgent instance 
app.MapA2AHttpJson(agent, "/a2a/weather-agent"); 
app.MapA2AJsonRpc(agent, "/a2a/weather-agent");
// Using an agent name string 
app.MapA2AHttpJson("weather-agent", "/a2a/weather-agent"); 
app.MapA2AJsonRpc("weather-agent", "/a2a/weather-agent");

Agent card

app.MapA2A(agentBuilder, path: "/a2a/weather-agent", agentCard: new()
{
    Name = "WeatherAgent",
    Description = "A helpful weather assistant.", 
    Version = "1.0"
});

app.MapWellKnownAgentCard(new AgentCard
{
    Name = "WeatherAgent",
    Description = "A helpful weather assistant.", 
    SupportedInterfaces =
    [
        new AgentInterface
        {
            Url = "http://localhost:5000/a2a/weather-agent", 
            ProtocolBinding = ProtocolBindingNames.HttpJson, 
            ProtocolVersion = "1.0",
        }


Before:

C#

After:

C#

    ] 
});

７ Note
MapWellKnownAgentCard is provided by the A2A SDK package ( A2A.AspNetCore), not the 
Agent Framework hosting packages.

 Tip
Only one agent card can be served per host via the well-known path. Other agents can still 
be reached directly by URL. See Agent Discovery for more options.
Full before and after example

using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Hosting;
var builder = WebApplication.CreateBuilder(args);
var weatherAgentBuilder = builder.AddAIAgent("weather-agent", 
    instructions: "You are a helpful weather assistant.",
    description: "A helpful weather assistant.");
var app = builder.Build();
app.MapA2A(weatherAgentBuilder, path: "/a2a/weather-agent", agentCard: new()
{
    Name = "WeatherAgent",
    Description = "A helpful weather assistant.", 
    Version = "1.0"
});
app.Run();

using A2A;
using A2A.AspNetCore;
using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Hosting;


Old New
MapA2A(agent, path, agentCard) AddA2AServer("name") + MapA2AHttpJson("name",
path) / MapA2AJsonRpc("name", path) +
MapWellKnownAgentCard(card)
Microsoft.Agents.AI.Hosting.A2A.AIAgentExtensions.MapA2A Consolidated into
A2AServerServiceCollectionExtensions.AddA2AServer
A2AHostingOptions Renamed to A2AServerRegistrationOptions

var builder = WebApplication.CreateBuilder(args);
// 1. Register the agent (unchanged).
var weatherAgentBuilder = builder.AddAIAgent("weather-agent",
    instructions: "You are a helpful weather assistant.", 
    description: "A helpful weather assistant.");
// 2. Register the A2A server for the agent. 
weatherAgentBuilder.AddA2AServer();
var app = builder.Build();
// 3. Map A2A protocol endpoints.
app.MapA2AHttpJson(weatherAgentBuilder, "/a2a/weather-agent");  // HTTP+JSON 
app.MapA2AJsonRpc(weatherAgentBuilder, "/a2a/weather-agent");   // JSON-RPC
// 4. Serve a minimal agent card for discovery. 
app.MapWellKnownAgentCard(new AgentCard
{
    Name = "WeatherAgent",
    Description = "A helpful weather assistant.", 
    SupportedInterfaces =
    [
        new AgentInterface
        {
            Url = "http://localhost:5000/a2a/weather-agent", 
            ProtocolBinding = ProtocolBindingNames.HttpJson, 
            ProtocolVersion = "1.0",
        }
    ] 
});
app.Run();
Removed and renamed APIs
ﾉ Expand table

See also


A2A agent service - full reference for consuming remote A2A agents 
A2A hosting - expose Agent Framework agents through A2A
A2A Hosting - full reference for the new hosting API
A2A Protocol Specification

Last updated on 08/25/2026


Microsoft.Agents.AI Namespace

Name Description
A2AJsonUtilities Provides utility methods and configurations for JSON serialization operations for
A2A agent types.
AdditionalProperties 
Extensions

Contains extension methods to allow storing and retrieving properties using the 
type name of the property as the key.

AgentAbstractionsJson 
Utilities

Provides utility methods and configurations for JSON serialization operations 
within the Microsoft Agent Framework.
AgentClassSkill<TSelf> Abstract base class for defining skills as C# classes that bundle all components
together.
AgentEvaluation 
Extensions

Extension methods for evaluating agents, responses, and workflow runs.

AgentEvaluationResults Aggregate evaluation results across multiple items.
AgentFileSkill An AgentSkill discovered from a filesystem directory backed by a SKILL.md file. 
AgentFileSkillFilter
Context

Provides contextual information about a discovered file to the ScriptFilter and 
ResourceFilter predicates.
AgentFileSkillScript A file-path-backed skill script. Represents a script file on disk that requires an
external runner to run.
AgentFileSkillsSource A skill source that discovers skills from filesystem directories containing SKILL.md
files.
AgentFileSkillsSource 
Options

Configuration options for file-based skill sources.

AgentFileStore Provides an abstract base class for file storage operations.
AgentInlineSkill A skill defined entirely in code with resources (static values or delegates) and
scripts (delegates).
AgentInMemorySkills 
Source

A skill source that holds AgentSkill instances in memory.

AgentModeProvider An AIContextProvider that tracks the agent's operating mode (e.g., "plan" or 
"execute") in the session state and provides tools for querying and switching

Classes

ﾉ Expand table


Name Description
modes.
AgentModeProvider 
Options

Options controlling the behavior of AgentModeProvider.

AgentModeProvider 
Options.AgentMode

Represents an agent operating mode with a name and description.

AgentResponse Represents the response to an AIAgent run request, containing messages and
metadata about the interaction.
AgentResponse<T> Represents the response of the specified type T to an AIAgent run request. 
AgentResponse
Extensions

Provides extension methods for AgentResponse and AgentResponseUpdate 
instances to create or extract native OpenAI response objects from the Microsoft 
Agent Framework responses.
AgentResponseUpdate Represents a single streaming response chunk from an AIAgent. 
AgentRunContext Provides context for an in-flight agent run.
AgentRunOptions Provides optional parameters and configuration settings for controlling agent
run behavior.
AgentSession Base abstraction for all agent threads.
AgentSessionExtensions Provides extension methods for AgentSession.
AgentSessionStateBag Provides a thread-safe key-value store for managing session-scoped state with
support for type-safe access and JSON serialization options.
AgentSessionStateBag 
JsonConverter

Custom JSON converter for AgentSessionStateBag that serializes and deserializes 
the internal dictionary contents rather than the container object's public 
properties.
AgentSkill Abstract base class for all agent skills.
AgentSkillFrontmatter Represents the YAML frontmatter metadata parsed from a SKILL.md file. 
AgentSkillResource Abstract base class for skill resources. A resource provides supplementary
content (references, assets) to a skill.
AgentSkillResource 
Attribute

Marks a property or method as a skill resource that is automatically discovered 
by AgentClassSkill<TSelf>.
AgentSkillScript Abstract base class for skill scripts. A script represents an executable action
associated with a skill.
AgentSkillScript 
Attribute

Marks a method as a skill script that is automatically discovered by 
AgentClassSkill<TSelf>.


Name Description
AgentSkillsProvider An AIContextProvider that exposes agent skills from one or more
AgentSkillsSource instances.
AgentSkillsProvider 
Builder

Fluent builder for constructing an AgentSkillsProvider backed by a composite 
source. Intended for advanced scenarios where the simple AgentSkillsProvider 
constructors are insufficient.

AgentSkillsProvider 
Options

Configuration options for AgentSkillsProvider.

AgentSkillsSource Abstract base class for skill sources. A skill source provides skills from a specific
origin (filesystem, remote server, database, in-memory, etc.).
AgentSkillsSource 
Context

Provides contextual information about the agent and session to an 
AgentSkillsSource when retrieving skills.

AggregatingAgentSkills 
Source

A skill source that aggregates multiple child sources, preserving their registration 
order.

AggregatorPrompt 
AgentFactory

Provides a PromptAgentFactory which aggregates multiple agent factories.

AIAgent Provides the base abstraction for all AI agents, defining the core interface for
agent interactions and conversation management.
AIAgentBuilder Provides a builder for creating pipelines of AIAgents. 
AIAgentExtensions Provides extensions for AIAgent.
AIAgentMetadata Provides metadata information about an AIAgent instance. 
AIAgentWithOpen
AIExtensions

Provides extension methods for AIAgent to simplify interaction with OpenAI chat 
messages and return native OpenAI OpenAI.Chat.ChatCompletion responses.
AIContext Represents additional context information that can be dynamically provided to AI
models during agent invocations.
AIContextProvider Provides an abstract base class for components that enhance AI context during
agent invocations.
AIContextProvider. 
InvokedContext

Contains the context information provided to 
InvokedCoreAsync(AIContextProvider+InvokedContext, CancellationToken).

AIContextProvider. 
InvokingContext

Contains the context information provided to 
InvokingCoreAsync(AIContextProvider+InvokingContext, CancellationToken).
AIJudgeLoopEvaluator A LoopEvaluator that uses a separate judge chat client to decide whether the 
user's original request has been fully addressed, continuing the loop (with the
judge's gap analysis as feedback) while the answer is "no".


Name Description
AIJudgeLoopEvaluator 
Options

Provides configuration options for AIJudgeLoopEvaluator.

AlwaysApproveTool 
ApprovalResponse 
Content

Wraps a ToolApprovalResponseContent with additional "always approve" 
settings, enabling the ToolApprovalAgent middleware to record standing 
approval rules so that future matching tool calls are auto-approved without user
interaction.

BackgroundAgents 
Provider

An AIContextProvider that enables an agent to delegate work to background 
agents asynchronously.

BackgroundAgents 
ProviderOptions

Options controlling the behavior of BackgroundAgentsProvider.

BackgroundTask 
CompletionLoop 
Evaluator

A LoopEvaluator that keeps re-invoking the wrapped agent until a 
BackgroundAgentsProvider reports that no background tasks are still running.

BackgroundTask 
CompletionLoop 
EvaluatorOptions

Provides configuration options for BackgroundTaskCompletionLoopEvaluator.

BackgroundTaskInfo Represents the metadata and result of a background task managed by the
BackgroundAgentsProvider.
CachingAgentSkills 
Source

A skill source decorator that caches the result of the inner source's 
GetSkillsAsync(AgentSkillsSourceContext, CancellationToken) call, returning the 
cached list on subsequent invocations.

CachingAgentSkills 
SourceOptions

Options for configuring CachingAgentSkillsSource.

ChatClientAgent Provides an AIAgent that delegates to an IChatClient implementation. 
ChatClientAgentOptions Represents metadata for a chat client agent, including its identifier, name,
instructions, and description.
ChatClientAgentRun 
Options

Provides specialized run options for ChatClientAgent instances, extending the 
base agent run options with chat-specific configuration.
ChatClientAgentSession Provides a thread implementation for use with ChatClientAgent. 
ChatClientPromptAgent
Factory

Provides an PromptAgentFactory which creates instances of ChatClientAgent.

ChatHistoryMemory 
Provider

A context provider that stores all chat history in a vector store and is able to 
retrieve related chat history later to augment the current conversation.

ChatHistoryMemory 
Provider.State

Represents the state of a ChatHistoryMemoryProvider stored in the StateBag.


Name Description
ChatHistoryMemory 
ProviderOptions

Options controlling the behavior of ChatHistoryMemoryProvider.

ChatHistoryMemory 
ProviderScope

Allows scoping of chat history for the ChatHistoryMemoryProvider.

ChatHistoryProvider Provides an abstract base class for fetching chat messages from, and adding chat
messages to, chat history for the purposes of agent execution.
ChatHistoryProvider. 
InvokedContext

Contains the context information provided to 
InvokedCoreAsync(ChatHistoryProvider+InvokedContext, CancellationToken).

ChatHistoryProvider. 
InvokingContext

Contains the context information provided to 
InvokingCoreAsync(ChatHistoryProvider+InvokingContext, CancellationToken).
ChatMessageExtensions Contains extension methods for ChatMessage 
CompletionMarkerLoop
Evaluator

A LoopEvaluator that stops the loop once a configured marker string appears in 
the agent's latest response, and otherwise continues with feedback asking the 
agent to keep working and to emit the marker when done.

CompletionMarkerLoop 
EvaluatorOptions

Provides configuration options for CompletionMarkerLoopEvaluator.

ConversationSplitters Built-in conversation splitters for common evaluation patterns. 
CosmosChatHistory
Provider

Provides a Cosmos DB implementation of the ChatHistoryProvider abstract class.

CosmosChatHistory 
Provider.State

Represents the per-session state of a CosmosChatHistoryProvider stored in the 
StateBag.

CosmosDBChat 
Extensions

Provides extension methods for integrating Cosmos DB chat message storage 
with the Agent Framework.

DeduplicatingAgent 
SkillsSource

A skill source decorator that removes duplicate skills by name, keeping only the 
first occurrence.
DelegateLoopEvaluator A LoopEvaluator that delegates the re-invocation decision and feedback to a
user-supplied callback.
DelegatingAgentSkills 
Source

Provides an abstract base class for skill sources that delegate operations to an 
inner source while allowing for extensibility and customization.
DelegatingAIAgent Provides an abstract base class for AI agents that delegate operations to an inner
agent instance while allowing for extensibility and customization.
EvalCheckResult Result of a single check on a single evaluation item. 
EvalChecks Built-in check functions for common evaluation patterns.


Name Description
EvalItem Provider-agnostic data for a single evaluation item.
EvalItemResult Per-item result from a Foundry evaluation run, with individual evaluator scores
and error details.
EvalScoreResult A single evaluator's score on one evaluation item.
ExpectedToolCall A tool call that an agent is expected to make.
FileAccessProvider An AIContextProvider that provides file access tools to an agent for writing,
reading, deleting, listing, searching, and editing files.
FileAccessProvider 
Options

Options controlling the behavior of FileAccessProvider.

FileLineEdit Represents a single whole-line replacement used by the file access and file
memory replace_lines tools.
FileListEntry Represents a file entry returned by the FileMemoryProvider list (ls) tool,
containing the file name, its entry type, and an optional description.
FileMemoryProvider An AIContextProvider that provides file-based memory tools to an agent for
storing, retrieving, modifying, listing, deleting, and searching files.
FileMemoryProvider 
Options

Options controlling the behavior of FileMemoryProvider.

FileMemoryState Represents the state of the FileMemoryProvider, stored in the session's
AgentSessionStateBag.
FileSearchMatch Represents a match found within a file during a search operation. 
FileSearchResult Represents a result from searching files, containing the file name, a content
snippet, and matching lines.
FileStoreEntry Represents a single direct child of a directory in an AgentFileStore, returned by
ListChildrenAsync(String, CancellationToken).
FileSystemAgentFile 
Store

A file-system-backed implementation of AgentFileStore that stores files on disk 
under a configurable root directory.

FilteringAgentSkills 
Source

A skill source decorator that filters skills using a caller-supplied predicate.

FunctionEvaluator Factory for creating EvalCheck delegates from typed lambda functions. 
FunctionInvocation
DelegatingAgentBuilder
Extensions

Provides extension methods for configuring and customizing AIAgentBuilder 
instances.


Name Description
GeneratedEvaluatorRef A reference to a generated rubric evaluator that already exists in the provider's
registry.
InMemoryAgentFile 
Store

An in-memory implementation of AgentFileStore that stores files in a dictionary.

InMemoryChatHistory 
Provider

Provides an in-memory implementation of ChatHistoryProvider with support for 
message reduction.

InMemoryChatHistory 
Provider.State

Represents the state of a InMemoryChatHistoryProvider stored in the StateBag.

InMemoryChatHistory 
ProviderOptions

Represents configuration options for InMemoryChatHistoryProvider.

LocalEvaluator Evaluator that runs check functions locally without API calls. 
LoggingAgent A delegating AI agent that logs agent operations to an ILogger. 
LoggingAgentBuilder
Extensions

Provides extension methods for adding logging support to AIAgentBuilder 
instances.
LoopAgent A DelegatingAIAgent that re-invokes the wrapped agent in a loop until the
configured LoopEvaluator set decides to stop.
LoopAgentOptions Provides configuration options for LoopAgent.
LoopContext Provides the per-run state that a LoopEvaluator uses to decide whether a
LoopAgent should re-invoke the wrapped agent and what feedback to provide.
LoopEvaluation Represents the result produced by a LoopEvaluator after an agent iteration: 
whether the LoopAgent should re-invoke the wrapped agent and, optionally, the
feedback or explicit messages that should inform the next iteration.
LoopEvaluator Provides the abstract base class for the component that decides, after each agent
iteration, whether a LoopAgent should re-invoke the wrapped agent and what 
feedback to provide.
MessageAIContext 
Provider

Provides an abstract base class for components that enhance AI context during 
agent invocations by supplying additional chat messages.

MessageAIContext 
Provider.Invoking 
Context

Contains the context information provided to 
InvokingCoreAsync(MessageAIContextProvider+InvokingContext, 
CancellationToken).

MessageInjectingChat 
Client

A delegating chat client that supports injecting messages into the function 
execution loop.
OpenTelemetryAgent Provides a delegating AIAgent implementation that implements the
OpenTelemetry Semantic Conventions for Generative AI systems.


Name Description
OpenTelemetryAgent 
BuilderExtensions

Provides extension methods for adding OpenTelemetry instrumentation to 
AIAgentBuilder instances.
PerEvaluatorResult Per-evaluator pass/fail breakdown from an evaluation run. 
PromptAgentFactory Represents a factory for creating AIAgent instances. 
ProviderSession
State<TState>

Provides strongly-typed state management for providers, enabling reading and 
writing of provider-specific state to and from an AgentSession's 
AgentSessionStateBag.
RubricScore A single dimension's score from a rubric-based evaluator run. 
TextSearchProvider A text search context provider that performs a search over external knowledge
and injects the formatted results into the AI invocation context, or exposes a 
search tool for on-demand use. This provider can be used to enable Retrieval 
Augmented Generation (RAG) on an agent.
TextSearchProvider.Text 
SearchProviderState

Represents the per-session state of a TextSearchProvider stored in the StateBag.

TextSearchProvider.Text 
SearchResult

Represents a single retrieved text search result.

TextSearchProvider 
Options

Options controlling the behavior of TextSearchProvider.

TodoCompletionLoop 
Evaluator

A LoopEvaluator that keeps re-invoking the wrapped agent until a TodoProvider 
has no remaining (incomplete) todo items, optionally only while the agent is 
operating in one of a configured set of modes tracked by an 
AgentModeProvider.

TodoCompletionLoop 
EvaluatorOptions

Provides configuration options for TodoCompletionLoopEvaluator.

TodoItem Represents a single todo item managed by the TodoProvider.
TodoProvider An AIContextProvider that provides todo management tools and instructions to
an agent for tracking work items during long-running complex tasks.
TodoProviderOptions Options controlling the behavior of TodoProvider.
ToolApprovalAgent A DelegatingAIAgent middleware that implements "don't ask again" tool
approval behavior and queues multiple approval requests to present them to the 
caller one at a time.
ToolApprovalAgent 
BuilderExtensions

Provides extension methods for adding tool approval middleware to 
AIAgentBuilder instances.


Name Description
ToolApprovalAgent 
Options

Options for configuring the ToolApprovalAgent middleware.

ToolApprovalRequest 
ContentExtensions

Provides extension methods on ToolApprovalRequestContent for creating 
AlwaysApproveToolApprovalResponseContent instances that instruct the 
ToolApprovalAgent middleware to record standing approval rules.

YamlAgentFactory 
Extensions

Extension methods for PromptAgentFactory to support YAML based agent 
definitions.

Name Description
AgentRequestMessage 
SourceAttribution

Represents attribution information for the source of an agent request message 
for a specific run, including the component type and identifier.

AgentRequestMessage 
SourceType

Represents the source of an agent request message.

Name Description
IAgentEvaluator Batch-oriented evaluator interface for agent evaluation.
IConversationSplitter Strategy for splitting a conversation into query and response halves for evaluation.

Name Description
BackgroundTaskStatus Represents the status of a background task managed by the
BackgroundAgentsProvider.
ChatHistoryMemoryProviderOptions.Search 
Behavior

Behavior choices for the provider.

Structs

ﾉ Expand table

Interfaces

ﾉ Expand table

Enums

ﾉ Expand table


Name Description
InMemoryChatHistoryProviderOptions.Chat 
ReducerTriggerEvent

Defines the events that can trigger a reducer in the 
InMemoryChatHistoryProvider.

TextSearchProviderOptions.TextSearch 
Behavior

Behavior choices for the provider.

ToolCalledMode Specifies how ToolCalledCheck(ToolCalledMode, String[])
matches tool names.

Name Description
AgentFileSkillScriptRunner Delegate for running file-based skill scripts.
EvalCheck Delegate for a synchronous evaluation check on a single item.

Delegates

ﾉ Expand table


agent_framework Package

a2a
ag_ui 
anthropic 
azure 
chatkit 
declarative 
devui
lab
mem0 
microsoft 
ollama 
openai 
redis

exceptions 
observability
Classes

AIFunction A tool that wraps a Python function to make it callable by AI models.

Packages

ﾉ Expand table

Modules

ﾉ Expand table

ﾉ Expand table


This class wraps a Python function to make it callable by AI models 
with automatic parameter validation and JSON schema generation.
Initialize the AIFunction.
AgentExecutor built-in executor that wraps an agent for handling messages.
AgentExecutor adapts its behavior based on the workflow execution 
mode:
run_stream(): Emits incremental AgentRunUpdateEvent events 
as the agent produces tokens
run(): Emits a single AgentRunEvent containing the complete 
response
The executor automatically detects the mode via 
WorkflowContext.is_streaming().
Initialize the executor with a unique identifier. 
AgentExecutorRequest A request to an agent executor.
AgentExecutorResponse A response from an agent executor.
AgentInputRequest Request for human input before an agent runs in high-level builder
workflows.
Emitted via RequestInfoEvent when a workflow pauses before an 
agent executes. The response is injected into the conversation as a 
user message to steer the agent's behavior.
This is the standard request type used by .with_request_info() on 
SequentialBuilder, ConcurrentBuilder, GroupChatBuilder, and 
HandoffBuilder.
AgentMiddleware Abstract base class for agent middleware that can intercept agent
invocations.
Agent middleware allows you to intercept and modify agent 
invocations before and after execution. You can inspect messages, 
modify context, override results, or terminate execution early.

AgentProtocol A protocol for an agent that can be invoked.

７ Note
AgentMiddleware is an abstract base class. You must 
subclass it and implement
the process() method to create custom agent 
middleware.


This protocol defines the interface that all agents must implement, 
including properties for identification and methods for execution.

AgentRunContext Context object for agent middleware invocations.
This context is passed through the agent middleware pipeline and
contains all information about the agent invocation.
Initialize the AgentRunContext.
AgentRunEvent Event triggered when an agent run is completed.
Initialize the agent run event.
AgentRunResponse Represents the response to an Agent run request.
Provides one or more response messages and metadata about the 
response. A typical response will contain a single message, but may 
contain multiple messages in scenarios involving function calls, RAG 
retrievals, or complex logic.
Initialize an AgentRunResponse.
AgentRunResponseUpdate Represents a single streaming response chunk from an Agent.
Initialize an AgentRunResponseUpdate. 
AgentRunUpdateEvent Event triggered when an agent is streaming messages.
Initialize the agent streaming event.
AgentThread The Agent thread class, this can represent both a locally managed
thread or a thread managed by the service.
An AgentThread maintains the conversation state and message history 
for an agent interaction. It can either use a service-managed thread 
(via service_thread_id) or a local message store (via message_store), 
but not both.

７ Note
Protocols use structural subtyping (duck typing). Classes 
don't need
to explicitly inherit from this protocol to be considered 
compatible.
This allows you to create completely custom agents 
without using
any Agent Framework base classes.


Initialize an AgentThread, do not use this method manually, always 
use: agent.get_new_thread().

AggregateContextProvider A ContextProvider that contains multiple context providers.
It delegates events to multiple context providers and aggregates
responses from those events before returning. This allows you to 
combine multiple context providers into a single provider.

Initialize the AggregateContextProvider with context providers. 
BaseAgent Base class for all Agent Framework agents.
This class provides core functionality for agent implementations, 
including context providers, middleware support, and thread 
management.

Initialize a BaseAgent instance. 
BaseAnnotation Base class for all AI Annotation types.

７ Note
Either service_thread_id or message_store may be set, 
but not both.

７ Note
An AggregateContextProvider is created automatically 
when you pass a single context
provider or a sequence of context providers to the agent 
constructor.

７ Note
BaseAgent cannot be instantiated directly as it doesn't 
implement the
run(), run_stream(), and other methods required by 
AgentProtocol.
Use a concrete implementation like ChatAgent or create 
a subclass.


Initialize BaseAnnotation. 
BaseChatClient Base class for chat clients.
This abstract base class provides core functionality for chat client 
implementations, including middleware support, message preparation, 
and tool normalization.

Initialize a BaseChatClient instance. 
BaseContent Represents content used by AI services.
Initialize BaseContent.
Case Runtime wrapper combining a switch-case predicate with its target.
Each Case couples a boolean predicate with the executor that should 
handle the message when the predicate evaluates to True. The runtime 
keeps this lightweight container separate from the serialisable 
SwitchCaseEdgeGroupCase so that execution can operate with live 
callables without polluting persisted state.
ChatAgent A Chat Client Agent.
This is the primary agent implementation that uses a chat client to 
interact with language models. It supports tools, context providers, 
middleware, and both streaming and non-streaming responses.
Initialize a ChatAgent instance.

７ Note
BaseChatClient cannot be instantiated directly as it's an 
abstract base class.
Subclasses must implement _inner_get_response() and 
_inner_get_streaming_response().

７ Note
The set of parameters from frequency_penalty to 
request_kwargs are used to
call the chat client. They can also be passed to both run 
methods.
When both are set, the ones passed to the run methods 
take precedence.


ChatClientProtocol A protocol for a chat client that can generate responses. 
This protocol defines the interface that all chat clients must
implement, including methods for generating both streaming and 
non-streaming responses.

ChatContext Context object for chat middleware invocations.
This context is passed through the chat middleware pipeline and 
contains all information about the chat request.
Initialize the ChatContext. 
ChatMessage Represents a chat message.
Initialize ChatMessage.
ChatMessageStore An in-memory implementation of ChatMessageStoreProtocol that
stores messages in a list.
This implementation provides a simple, list-based storage for chat 
messages with support for serialization and deserialization. It 
implements all the required methods of the ChatMessageStoreProtocol 
protocol.
The store maintains messages in memory and provides methods to 
serialize and deserialize the state for persistence purposes.
Create a ChatMessageStore for use in a thread. 
ChatMessageStoreProtocol Defines methods for storing and retrieving chat messages associated
with a specific thread.
Implementations of this protocol are responsible for managing the 
storage of chat messages, including handling large volumes of data by 
truncating or summarizing messages as necessary.
ChatMiddleware Abstract base class for chat middleware that can intercept chat client
requests.
Chat middleware allows you to intercept and modify chat client 
requests before and after execution. You can modify messages, add 
system prompts, log requests, or override chat responses.

７ Note
Protocols use structural subtyping (duck typing). Classes 
don't need
to explicitly inherit from this protocol to be considered 
compatible.


ChatOptions Common request settings for AI services.
Initialize ChatOptions.
ChatResponse Represents the response to a chat request.
Initializes a ChatResponse with the provided parameters. 
ChatResponseUpdate Represents a single streaming response chunk from a ChatClient.
Initializes a ChatResponseUpdate with the provided parameters. 
CheckpointStorage Protocol for checkpoint storage backends.
CitationAnnotation Represents a citation annotation.
Initialize CitationAnnotation.
ConcurrentBuilder High-level builder for concurrent agent workflows.
participants([...]) accepts a list of AgentProtocol (recommended) 
or Executor.
register_participants([...]) accepts a list of factories for 
AgentProtocol (recommended)
or Executor factories
build() wires: dispatcher -> fan-out -> participants -> fan-in -> 
aggregator.
with_aggregator(...) overrides the default aggregator with an 
Executor or callback.
register_aggregator(...) accepts a factory for an Executor as 
custom aggregator.
Usage:

Python

７ Note
ChatMiddleware is an abstract base class. You must 
subclass it and implement
the process() method to create custom chat middleware.

   from agent_framework import ConcurrentBuilder
   # Minimal: use default aggregator (returns 
list[ChatMessage])
   workflow = 


ConcurrentBuilder().participants([agent1, agent2, 
agent3]).build()
   # With agent factories 
   workflow = 
ConcurrentBuilder().register_participants([create_age 
nt1, create_agent2, create_agent3]).build()

   # Custom aggregator via callback (sync or async). 
The callback receives
   # list[AgentExecutorResponse] and its return value 
becomes the workflow's output.
   def summarize(results: 
list[AgentExecutorResponse]) -> str:
       return " | 
".join(r.agent_run_response.messages[-1].text for r 
in results)

   workflow = 
ConcurrentBuilder().participants([agent1, agent2, 
agent3]).with_aggregator(summarize).build()

   # Custom aggregator via a factory 
   class MyAggregator(Executor):
       @handler
       async def aggregate(self, results: 
list[AgentExecutorResponse], ctx: 
WorkflowContext[Never, str]) -> None:
           await ctx.yield_output(" | 
".join(r.agent_run_response.messages[-1].text for r 
in results))

   workflow = ( 
       ConcurrentBuilder()
       .register_participants([create_agent1, 
create_agent2, create_agent3])
       .register_aggregator(lambda: 
MyAggregator(id="my_aggregator"))
       .build()
   )

   # Enable checkpoint persistence so runs can resume 
   workflow = 
ConcurrentBuilder().participants([agent1, agent2, 
agent3]).with_checkpointing(storage).build()
   # Enable request info before aggregation 
   workflow = 
ConcurrentBuilder().participants([agent1, 
agent2]).with_request_info().build()


Context A class containing any context that should be provided to the AI
model as supplied by a ContextProvider.
Each ContextProvider has the ability to provide its own context for 
each invocation. The Context class contains the additional context 
supplied by the ContextProvider. This context will be combined with 
context supplied by other providers before being passed to the AI 
model. This context is per invocation, and will not be stored as part of 
the chat history.
Create a new Context object. 
ContextProvider Base class for all context providers.
A context provider is a component that can be used to enhance the 
AI's context management. It can listen to changes in the conversation 
and provide additional context to the AI model just before invocation.

DataContent Represents binary data content with an associated media type (also
known as a MIME type).

Initializes a DataContent instance.

７ Note
ContextProvider is an abstract base class. You must 
subclass it and implement
the invoking() method to create a custom context 
provider. Ideally, you should
also implement the invoked() and thread_created() 
methods to track conversation
state, but these are optional.

） Important
This is for binary data that is represented as a data URI, 
not for online resources.
Use UriContent for online resources.

） Important


Default Runtime representation of the default branch in a switch-case group.
The default branch is invoked only when no other case predicates 
match. In practice it is guaranteed to exist so that routing never 
produces an empty target.
Edge Model a directed, optionally-conditional hand-off between two
executors.
Each Edge captures the minimal metadata required to move a
message from one executor to another inside the workflow graph. It 
optionally embeds a boolean predicate that decides if the edge should 
be taken at runtime. By serialising the edge down to primitives we can 
reconstruct the topology of a workflow irrespective of the original 
Python process.
Initialize a fully-specified edge between two workflow executors. 
EdgeDuplicationError Exception raised when duplicate edges are detected in the workflow.
ErrorContent Represents an error.
Remarks: Typically used for non-fatal errors, where something went 
wrong as part of the operation, but the operation was still able to 
continue.
Initializes an ErrorContent instance.
Executor Base class for all workflow executors that process messages and
perform computations.
Overview
Executors are the fundamental building blocks of workflows, 
representing individual processing units that receive messages, 
perform operations, and produce outputs. Each executor is uniquely 
identified and can handle specific message types through decorated 
handler methods.
Type System
Executors have a rich type system that defines their capabilities: 
Input Types

This is for binary data that is represented as a data URI, 
not for online resources.
Use UriContent for online resources.


The types of messages an executor can process, discovered from 
handler method signatures:

Python

Access via the input_types property. 
Output Types
The types of messages an executor can send to other executors via 
ctx.send_message():

Python

Access via the output_types property. 
Workflow Output Types
The types of data an executor can emit as workflow-level outputs via 
ctx.yield_output():

Python

Access via the workflow_output_types property.

   class MyExecutor(Executor):
       @handler
       async def handle_string(self, message: str, 
ctx: WorkflowContext) -> None:
           # This executor can handle 'str' input 
types

   class MyExecutor(Executor):
       @handler
       async def handle_data(self, message: str, ctx: 
WorkflowContext[int | bool]) -> None:
           # This executor can send 'int' or 'bool' 
messages

   class MyExecutor(Executor):
       @handler
       async def process(self, message: str, ctx: 
WorkflowContext[int, str]) -> None:
           # Can send 'int' messages AND yield 'str' 
workflow outputs


Handler Discovery
Executors discover their capabilities through decorated methods: 
@handler Decorator
Marks methods that process incoming messages:

Python

Sub-workflow Request Interception
Use @handler methods to intercept sub-workflow requests:

Python

Context Types
Handler methods receive different WorkflowContext variants based on 
their type annotations:
WorkflowContext (no type parameters)

   class MyExecutor(Executor):
       @handler
       async def handle_text(self, message: str, ctx: 
WorkflowContext[str]) -> None:
           await ctx.send_message(message.upper())

   class ParentExecutor(Executor):
       @handler
       async def handle_subworkflow_request(
           self,
           request: SubWorkflowRequestMessage, 
           ctx: 
WorkflowContext[SubWorkflowResponseMessage],
       ) -> None:
           if self.is_allowed(request.domain):
               response = 
request.create_response(data=True)
               await ctx.send_message(response, 
target_id=request.executor_id)
           else:
               await 
ctx.request_info(request.source_event, 
response_type=request.source_event.response_type)


For handlers that only perform side effects without sending messages 
or yielding outputs:

Python

WorkflowContext[T_Out]
Enables sending messages of type T_Out via ctx.send_message():

Python

WorkflowContext[T_Out, T_W_Out]
Enables both sending messages (T_Out) and yielding workflow outputs 
(T_W_Out):

Python

Function Executors
Simple functions can be converted to executors using the @executor 
decorator:

   class LoggingExecutor(Executor):
       @handler
       async def log_message(self, msg: str, ctx: 
WorkflowContext) -> None:
           print(f"Received: {msg}")  # Only logging, 
no outputs

   class ProcessorExecutor(Executor):
       @handler
       async def handler(self, msg: str, ctx: 
WorkflowContext[int]) -> None:
           await ctx.send_message(42)  # Can send int 
messages

   class DualOutputExecutor(Executor):
       @handler
       async def handler(self, msg: str, ctx: 
WorkflowContext[int, str]) -> None:
           await ctx.send_message(42)  # Send int 
message
           await ctx.yield_output("done")  # Yield 
str workflow output


Python

Sub-workflow Composition
Executors can contain sub-workflows using WorkflowExecutor. Sub-
workflows can make requests that parent workflows can intercept. See 
WorkflowExecutor documentation for details on workflow composition 
patterns and request/response handling.
State Management
Executors can contain states that persist across workflow runs and 
checkpoints. Override the on_checkpoint_save and 
on_checkpoint_restore methods to implement custom state 
serialization and restoration logic.
Implementation Notes
Do not call execute() directly - it's invoked by the workflow 
engine
Do not override execute() - define handlers using decorators 
instead
Each executor must have at least one @handler method 
Handler method signatures are validated at initialization time
Initialize the executor with a unique identifier.

ExecutorCompletedEvent Event triggered when an executor handler is completed.
Initialize the executor event with an executor ID and optional data.
ExecutorEvent Base class for executor events.

   @executor
   async def process_text(text: str, ctx: 
WorkflowContext[str]) -> None:
       await ctx.send_message(text.upper())

   # Or with custom ID: 
   @executor(id="text_processor") 
   def sync_process(text: str, ctx: 
WorkflowContext[str]) -> None: 
       ctx.send_message(text.lower())  # Sync 
functions run in thread pool


Initialize the executor event with an executor ID and optional data. 
ExecutorFailedEvent Event triggered when an executor handler raises an error. 
ExecutorInvokedEvent Event triggered when an executor handler is invoked.
Initialize the executor event with an executor ID and optional data. 
FanInEdgeGroup Represent a converging set of edges that feed a single downstream
executor.
Fan-in groups are typically used when multiple upstream stages 
independently produce messages that should all arrive at the same 
downstream processor.
Build a fan-in mapping that merges several sources into one target. 
FanOutEdgeGroup Represent a broadcast-style edge group with optional selection logic.
A fan-out forwards a message produced by a single source executor
to one or more downstream executors. At runtime we may further 
narrow the targets by executing a selection_func that inspects the 
payload and returns the subset of ids that should receive the message.
Create a fan-out mapping from a single source to many targets. 
FileCheckpointStorage File-based checkpoint storage for persistence.
Initialize the file storage.
FinishReason Represents the reason a chat response completed.
Initialize FinishReason with a value. 
FunctionApprovalRequestContent Represents a request for user approval of a function call.
Initializes a FunctionApprovalRequestContent instance. 
FunctionApprovalResponseContent Represents a response for user approval of a function call.
Initializes a FunctionApprovalResponseContent instance. 
FunctionCallContent Represents a function call request.
Initializes a FunctionCallContent instance. 
FunctionExecutor Executor that wraps a user-defined function.
This executor allows users to define simple functions (both sync and 
async) and use them as workflow executors without needing to create 
full executor classes.
Synchronous functions are executed in a thread pool using 
asyncio.to_thread() to avoid blocking the event loop.


Initialize the FunctionExecutor with a user-defined function. 
FunctionInvocationConfiguration Configuration for function invocation in chat clients.
This class is created automatically on every chat client that supports 
function invocation. This means that for most cases you can just alter 
the attributes on the instance, rather then creating a new one.
Initialize FunctionInvocationConfiguration. 
FunctionInvocationContext Context object for function middleware invocations.
This context is passed through the function middleware pipeline and 
contains all information about the function invocation.
Initialize the FunctionInvocationContext.
FunctionMiddleware Abstract base class for function middleware that can intercept function
invocations.
Function middleware allows you to intercept and modify function/tool 
invocations before and after execution. You can validate arguments, 
cache results, log invocations, or override function execution.

FunctionResultContent Represents the result of a function call. 
Initializes a FunctionResultContent instance.
GraphConnectivityError Exception raised when graph connectivity issues are detected. 
GroupChatBuilder High-level builder for manager-directed group chat workflows with
dynamic orchestration.
GroupChat coordinates multi-agent conversations using a manager 
that selects which participant speaks next. The manager can be a 
simple Python function (set_select_speakers_func) or an agent-based 
selector via set_manager. These two approaches are mutually 
exclusive.
Core Workflow:
1. Define participants: list of agents (uses their .name) or dict
mapping names to agents

７ Note
FunctionMiddleware is an abstract base class. You must 
subclass it and implement
the process() method to create custom function 
middleware.


2. Configure speaker selection: set_select_speakers_func OR
set_manager (not both)
3. Optional: set round limits, checkpointing, termination conditions
4. Build and run the workflow
Speaker Selection Patterns:
Pattern 1: Simple function-based selection (recommended)

Python

Pattern 2: LLM-based selection

Python

   from agent_framework import GroupChatBuilder, 
GroupChatStateSnapshot

   def select_next_speaker(state: 
GroupChatStateSnapshot) -> str | None:
       # state contains: task, participants, 
conversation, history, round_index
       if state["round_index"] >= 5:
           return None  # Finish
       last_speaker = state["history"][-1].speaker if 
state["history"] else None
       if last_speaker == "researcher":
           return "writer"
       return "researcher"

   workflow = ( 
       GroupChatBuilder()
       .set_select_speakers_func(select_next_speaker) 
       .participants([researcher_agent, 
writer_agent])  # Uses agent.name
       .build()
   )

   from agent_framework import ChatAgent 
   from agent_framework.azure import 
AzureOpenAIChatClient
   manager_agent = 
AzureOpenAIChatClient().create_agent(
       instructions="Coordinate the conversation and 
pick the next speaker.",
       name="Coordinator",
       temperature=0.3,


Pattern 3: Request info for mid-conversation feedback

Python

Participant Specification:
Two ways to specify participants:
List form: [agent1, agent2] - uses agent.name attribute for 
participant names
Dict form: {name1: agent1, name2: agent2} - explicit name 
control
Keyword form: participants(name1=agent1, name2=agent2) -
explicit name control
State Snapshot Structure:

       seed=42,
       max_tokens=500,
   )
   workflow = ( 
       GroupChatBuilder()
       .set_manager(manager_agent, 
display_name="Coordinator")
       .participants([researcher, writer])  # Or use 
dict: researcher=r, writer=w
       .with_max_rounds(10)
       .build()
   )

   from agent_framework import GroupChatBuilder
   # Pause before all participants 
   workflow = (
       GroupChatBuilder()
       .set_select_speakers_func(select_next_speaker) 
       .participants([researcher, writer]) 
       .with_request_info()
       .build()
   )
   # Pause only before specific participants 
   workflow = (
       GroupChatBuilder()
       .set_select_speakers_func(select_next_speaker) 
       .participants([researcher, writer, editor]) 
       .with_request_info(agents=[editor])  # Only 
pause before editor responds
       .build()
   )


The GroupChatStateSnapshot passed to set_select_speakers_func 
contains:
task: ChatMessage - Original user task
participants: dict[str, str] - Mapping of participant names to 
descriptions
conversation: tuple[ChatMessage, ...] - Full conversation history 
history: tuple[GroupChatTurn, ...] - Turn-by-turn record with 
speaker attribution
round_index: int - Number of manager selection rounds so far 
pending_agent: str | None - Name of agent currently processing 
(if any)
Important Constraints:
Cannot combine set_select_speakers_func and set_manager
Participant names must be unique
When using list form, agents must have a non-empty name 
attribute
Initialize the GroupChatBuilder.
GroupChatDirective Instruction emitted by a group chat manager implementation.
HandoffBuilder Fluent builder for conversational handoff workflows with coordinator
and specialist agents.
The handoff pattern enables a coordinator agent to route requests to 
specialist agents. Interaction mode controls whether the workflow 
requests user input after each agent response or completes 
autonomously once agents finish responding. A termination condition 
determines when the workflow should stop requesting input and 
complete.
Routing Patterns:
Single-Tier (Default): Only the coordinator can hand off to specialists. 
By default, after any specialist responds, control returns to the user for 
more input. This creates a cyclical flow: user -> coordinator -> 
[optional specialist] -> user -> coordinator -> ... Use 
with_interaction_mode("autonomous") to skip requesting additional 
user input and yield the final conversation when an agent responds 
without delegating.
Multi-Tier (Advanced): Specialists can hand off to other specialists 
using .add_handoff(). This provides more flexibility for complex 
workflows but is less controllable than the single-tier pattern. Users 
lose real-time visibility into intermediate steps during specialist-to-
specialist handoffs (though the full conversation history including all 
handoffs is preserved and can be inspected afterward).
Key Features:


Automatic handoff detection: The coordinator invokes a 
handoff tool whose
arguments (for example {"handoff_to": "shipping_agent"}) identify 
the specialist to receive control.
Auto-generated tools: By default the builder synthesizes 
handoff_to_<agent> tools for the coordinator, so you don't 
manually define placeholder functions.
Full conversation history: The entire conversation (including any 
ChatMessage.additional_properties) is preserved and passed to 
each agent.
Termination control: By default, terminates after 10 user 
messages. Override with .with_termination_condition(lambda 
conv: ...) for custom logic (e.g., detect "goodbye").
Interaction modes: Choose human_in_loop (default) to prompt 
users between agent turns, or autonomous to continue routing 
back to agents without prompting for user input until a handoff 
occurs or a termination/turn limit is reached (default 
autonomous turn limit: 50).
Checkpointing: Optional persistence for resumable workflows.
Usage (Single-Tier):

Python

   from agent_framework import HandoffBuilder 
   from agent_framework.openai import 
OpenAIChatClient
   chat_client = OpenAIChatClient()
   # Create coordinator and specialist agents 
   coordinator = chat_client.create_agent(
       instructions=(
           "You are a frontline support agent. Assess 
the user's issue and decide "
           "whether to hand off to 'refund_agent' or 
'shipping_agent'. When delegation is "
           "required, call the matching handoff tool 
(for example `handoff_to_refund_agent`)."
       ),
       name="coordinator_agent", 
   )
   refund = chat_client.create_agent( 
       instructions="You handle refund requests. Ask 
for order details and process refunds.",
       name="refund_agent",
   )
   shipping = chat_client.create_agent(


Multi-Tier Routing with .add_handoff():

Python

       instructions="You resolve shipping issues. 
Track packages and update delivery status.",
       name="shipping_agent", 
   )
   # Build the handoff workflow - default single-tier 
routing
   workflow = ( 
       HandoffBuilder(
           name="customer_support",
           participants=[coordinator, refund, 
shipping],
       )
       .set_coordinator(coordinator) 
       .build()
   )
   # Run the workflow
   events = await workflow.run_stream("My package 
hasn't arrived yet")
   async for event in events:
       if isinstance(event, RequestInfoEvent):
           # Request user input
           user_response = input("You: ")
           await 
workflow.send_response(event.data.request_id, 
user_response)

   # Enable specialist-to-specialist handoffs with 
fluent API
   workflow = ( 
       HandoffBuilder(participants=[coordinator, 
replacement, delivery, billing]) 
       .set_coordinator(coordinator)
       .add_handoff(coordinator, [replacement, 
delivery, billing])  # Coordinator routes to all
       .add_handoff(replacement, [delivery, billing])  
# Replacement delegates to delivery/billing
       .add_handoff(delivery, billing)  # Delivery 
escalates to billing
       .build()
   )
   # Flow: User → Coordinator → Replacement → 
Delivery → Back to User
   # (Replacement hands off to Delivery without 
returning to user)


Use Participant Factories for State Isolation: 
Custom Termination Condition:

Python

Checkpointing:

Python

Initialize a HandoffBuilder for creating conversational handoff 
workflows.
The builder starts in an unconfigured state and requires you to call:
1. .participants([...]) - Register agents
2. or .participant_factories({...}) - Register agent/executor factories 
3. .set_coordinator(...) - Designate which agent receives initial user
input
4. .build() - Construct the final Workflow

   # Terminate when user says goodbye or after 5 
exchanges
   workflow = ( 
       HandoffBuilder(participants=[coordinator, 
refund, shipping]) 
       .set_coordinator(coordinator)
       .with_termination_condition(
           lambda conv: (
               sum(1 for msg in conv if 
msg.role.value == "user") >= 5
               or any("goodbye" in msg.text.lower() 
for msg in conv[-2:])
           )
       )
       .build()
   )

   from agent_framework import 
InMemoryCheckpointStorage
   storage = InMemoryCheckpointStorage() 
   workflow = (
       HandoffBuilder(participants=[coordinator, 
refund, shipping])
       .set_coordinator(coordinator) 
       .with_checkpointing(storage) 
       .build()
   )


Optional configuration methods allow you to customize context 
management, termination logic, and persistence.

HandoffUserInputRequest Request message emitted when the workflow needs fresh user input. 
Note: The conversation field is intentionally excluded from checkpoint
serialization to prevent duplication. The conversation is preserved in 
the coordinator's state and will be reconstructed on restore. See issue 
#2667.
HostedCodeInterpreterTool Represents a hosted tool that can be specified to an AI service to
enable it to execute generated code.
This tool does not implement code interpretation itself. It serves as a 
marker to inform a service that it is allowed to execute generated code 
if the service is capable of doing so.
Initialize the HostedCodeInterpreterTool. 
HostedFileContent Represents a hosted file content.
Initializes a HostedFileContent instance.
HostedFileSearchTool Represents a file search tool that can be specified to an AI service to
enable it to perform file searches.
Initialize a FileSearchTool. 
HostedMCPSpecificApproval Represents the specific mode for a hosted tool.
When using this mode, the user must specify which tools always or 
never require approval. This is represented as a dictionary with two 
optional keys:
HostedMCPTool Represents a MCP tool that is managed and executed by the service.

７ Note
Participants must have stable names/ids because the 
workflow maps the
handoff tool arguments to these identifiers. Agent 
names should match
the strings emitted by the coordinator's handoff tool 
(e.g., a tool that
outputs {"handoff_to": "billing"} requires an agent named 
billing).


Create a hosted MCP tool. 
HostedVectorStoreContent Represents a hosted vector store content.
Initializes a HostedVectorStoreContent instance. 
HostedWebSearchTool Represents a web search tool that can be specified to an AI service to
enable it to perform web searches.
Initialize a HostedWebSearchTool. 
InMemoryCheckpointStorage In-memory checkpoint storage for testing and development.
Initialize the memory storage.
InProcRunnerContext In-process execution context for local execution and optional
checkpointing.
Initialize the in-process execution context. 
MCPStdioTool MCP tool for connecting to stdio-based MCP servers.
This class connects to MCP servers that communicate via standard 
input/output, typically used for local processes.
Initialize the MCP stdio tool.

MCPStreamableHTTPTool MCP tool for connecting to HTTP-based MCP servers.
This class connects to MCP servers that communicate via streamable
HTTP/SSE.
Initialize the MCP streamable HTTP tool.

７ Note
The arguments are used to create a 
StdioServerParameters object,
which is then used to create a stdio client. See 
mcp.client.stdio.stdio_client
and mcp.client.stdio.stdio_server_parameters for more 
details.

７ Note
The arguments are used to create a streamable HTTP 
client.


MCPWebsocketTool MCP tool for connecting to WebSocket-based MCP servers.
This class connects to MCP servers that communicate via WebSocket.
Initialize the MCP WebSocket tool.

MagenticBuilder Fluent builder for creating Magentic One multi-agent orchestration
workflows.
Magentic One workflows use an LLM-powered manager to coordinate 
multiple agents through dynamic task planning, progress tracking, and 
adaptive replanning. The manager creates plans, selects agents, 
monitors progress, and determines when to replan or complete.
The builder provides a fluent API for configuring participants, the 
manager, optional plan review, checkpointing, and event callbacks.
Human-in-the-loop Support: Magentic provides specialized HITL 
mechanisms via:
.with_plan_review() - Review and approve/revise plans before 
execution
.with_human_input_on_stall() - Intervene when workflow stalls 
Tool approval via FunctionApprovalRequestContent - Approve 
individual tool calls
These emit MagenticHumanInterventionRequest events that provide 
structured decision options (APPROVE, REVISE, CONTINUE, REPLAN, 
GUIDANCE) appropriate for Magentic's planning-based orchestration.

See mcp.client.streamable_http.streamablehttp_client for 
more details.
Any extra arguments passed to the constructor will be 
passed to the
streamable HTTP client constructor.

７ Note
The arguments are used to create a WebSocket client. 
See mcp.client.websocket.websocket_client for more 
details.
Any extra arguments passed to the constructor will be 
passed to the
WebSocket client constructor.


Usage:

Python

With custom manager:

Python

   from agent_framework import MagenticBuilder, 
StandardMagenticManager
   from azure.ai.projects.aio import AIProjectClient
   # Create manager with LLM client 
   project_client = 
AIProjectClient.from_connection_string(...)
   chat_client = 
project_client.inference.get_chat_completions_client(
)
   # Build Magentic workflow with agents 
   workflow = (
       MagenticBuilder()
       .participants(researcher=research_agent, 
writer=writing_agent, coder=coding_agent) 
       
.with_standard_manager(chat_client=chat_client, 
max_round_count=20, max_stall_count=3)
       .with_plan_review(enable=True) 
       .with_checkpointing(checkpoint_storage) 
       .build()
   )
   # Execute workflow
   async for message in workflow.run("Research and 
write article about AI agents"):
       print(message.text)

   # Create custom manager subclass
   class MyCustomManager(MagenticManagerBase):
       async def plan(self, context: MagenticContext) 
-> ChatMessage:
           # Custom planning logic
           ...

   manager = MyCustomManager() 
   workflow = 
MagenticBuilder().participants(agent1=agent1, 
agent2=agent2).with_standard_manager(manager).build()


MagenticContext Context for the Magentic manager.
MagenticManagerBase Base class for the Magentic One manager. 
ManagerDirectiveModel Pydantic model for structured manager directive output.
Create a new model by parsing and validating input data from 
keyword arguments.
Raises [ValidationError][pydantic_core.ValidationError] if the input data 
cannot be validated to form a valid model.
self is explicitly positional-only to allow self as a field name. 
ManagerSelectionRequest Request sent to manager agent for next speaker selection.
This dataclass packages the full conversation state and task context for 
the manager agent to analyze and make a speaker selection decision.
ManagerSelectionResponse Response from manager agent with speaker selection decision. 
The manager agent must produce this structure (or compatible 
dict/JSON) to communicate its decision back to the orchestrator.
Create a new model by parsing and validating input data from 
keyword arguments.
Raises [ValidationError][pydantic_core.ValidationError] if the input data 
cannot be validated to form a valid model.
self is explicitly positional-only to allow self as a field name. 
Message A class representing a message in the workflow.
OrchestrationState Unified state container for orchestrator checkpointing.
This dataclass standardizes checkpoint serialization across all three
group chat patterns while allowing pattern-specific extensions via 
metadata.
Common attributes cover shared orchestration concerns (task, 
conversation, round tracking). Pattern-specific state goes in the 
metadata dict.
RequestInfoEvent Event triggered when a workflow executor requests external
information.
Initialize the request info event.
RequestInfoInterceptor Internal executor that pauses workflow for human input before agent
runs.


This executor is inserted into the workflow graph by builders when 
.with_request_info() is called. It intercepts AgentExecutorRequest 
messages BEFORE the agent runs and pauses the workflow via 
ctx.request_info() with an AgentInputRequest.
When a response is received, the response handler injects the input as 
a user message into the conversation and forwards the request to the 
agent.
The optional agent_filter parameter allows limiting which agents 
trigger the pause. If the target agent's ID is not in the filter set, the 
request is forwarded without pausing.
Initialize the request info interceptor executor.
Role Describes the intended purpose of a message within a chat
interaction.
Properties: SYSTEM: The role that instructs or sets the behavior of the 
AI system. USER: The role that provides user input for chat 
interactions. ASSISTANT: The role that provides responses to system-
instructed, user-prompted input. TOOL: The role that provides 
additional information and references in response to tool use 
requests.
Initialize Role with a value.
Runner A class to run a workflow in Pregel supersteps.
Initialize the runner with edges, shared state, and context. 
RunnerContext Protocol for the execution context used by the runner.
A single context that supports messaging, events, and optional 
checkpointing. If checkpoint storage is not configured, checkpoint 
methods may raise.
SequentialBuilder High-level builder for sequential agent/executor workflows with
shared context.
participants([...]) accepts a list of AgentProtocol (recommended) 
or Executor instances
register_participants([...]) accepts a list of factories for 
AgentProtocol (recommended)
or Executor factories
Executors must define a handler that consumes 
list[ChatMessage] and sends out a list[ChatMessage]
The workflow wires participants in order, passing a 
list[ChatMessage] down the chain
Agents append their assistant messages to the conversation


Custom executors can transform/summarize and return a 
list[ChatMessage]
The final output is the conversation produced by the last 
participant

Usage:

Python

SharedState A class to manage shared state in a workflow.
SharedState provides thread-safe access to workflow state data that 
needs to be shared across executors during workflow execution.
Reserved Keys: The following keys are reserved for internal framework 
use and should not be modified by user code:

   from agent_framework import SequentialBuilder
   # With agent instances 
   workflow = 
SequentialBuilder().participants([agent1, agent2, 
summarizer_exec]).build()
   # With agent factories 
   workflow = (
       
SequentialBuilder().register_participants([create_age 
nt1, create_agent2, create_summarizer_exec]).build()
   )
   # Enable checkpoint persistence 
   workflow = 
SequentialBuilder().participants([agent1, 
agent2]).with_checkpointing(storage).build()
   # Enable request info for mid-workflow feedback 
(pauses before each agent)
   workflow = 
SequentialBuilder().participants([agent1, 
agent2]).with_request_info().build()
   # Enable request info only for specific agents 
   workflow = (
       SequentialBuilder()
       .participants([agent1, agent2, agent3]) 
       .with_request_info(agents=[agent2])  # Only 
pause before agent2
       .build()
   )


_executor_state: Stores executor state for checkpointing 
(managed by Runner)

Initialize the shared state.
SingleEdgeGroup Convenience wrapper for a solitary edge, keeping the group API
uniform.
Create a one-to-one edge group between two executors. 
StandardMagenticManager Standard Magentic manager that performs real LLM calls via a
ChatAgent.
The manager constructs prompts that mirror the original Magentic 
One orchestration:
Facts gathering
Plan creation
Progress ledger in JSON
Facts update and plan update on reset 
Final answer synthesis
Initialize the Standard Magentic Manager. 
SubWorkflowRequestMessage Message sent from a sub-workflow to an executor in the parent
workflow to request information.
This message wraps a RequestInfoEvent emitted by the executor in the 
sub-workflow.
SubWorkflowResponseMessage Message sent from a parent workflow to a sub-workflow via
WorkflowExecutor to provide requested information.
This message wraps the response data along with the original 
RequestInfoEvent emitted by the sub-workflow executor.
SuperStepCompletedEvent Event triggered when a superstep ends.
Initialize the superstep event. 
SuperStepStartedEvent Event triggered when a superstep starts.
Initialize the superstep event.

２ Warning
Do not use keys starting with underscore (_) as they may 
be reserved for
internal framework operations.


SwitchCaseEdgeGroup Fan-out variant that mimics a traditional switch/case control flow.
Each case inspects the message payload and decides whether it 
should handle the message. Exactly one case-or the default branch-
returns a target at runtime, preserving single-dispatch semantics.
Configure a switch/case routing structure for a single source executor. 
SwitchCaseEdgeGroupCase Persistable description of a single conditional branch in a switch-case.
Unlike the runtime Case object this serialisable variant stores only the 
target identifier and a descriptive name for the predicate. When the 
underlying callable is unavailable during deserialisation we substitute
a proxy placeholder that fails loudly, ensuring the missing dependency 
is immediately visible.
Record the routing metadata for a conditional case branch. 
SwitchCaseEdgeGroupDefault Persistable descriptor for the fallback branch of a switch-case group.
The default branch is guaranteed to exist and is invoked when every 
other case predicate fails to match the payload.
Point the default branch toward the given executor identifier. 
TextContent Represents text content in a chat.
Initializes a TextContent instance. 
TextReasoningContent Represents text reasoning content in a chat.
Remarks: This class and TextContent are superficially similar, but 
distinct.
Initializes a TextReasoningContent instance. 
TextSpanRegion Represents a region of text that has been annotated.
Initialize TextSpanRegion.
ToolMode Defines if and how tools are used in a chat request.
Initialize ToolMode. 
ToolProtocol Represents a generic tool.
This protocol defines the interface that all tools must implement to be 
compatible with the agent framework. It is implemented by various 
tool classes such as HostedMCPTool, HostedWebSearchTool, and 
AIFunction's. A AIFunction is usually created by the ai_function 
decorator.


Since each connector needs to parse tools differently, users can pass a 
dict to specify a service-specific tool when no abstraction is available.
TypeCompatibilityError Exception raised when type incompatibility is detected between
connected executors.
UriContent Represents a URI content.

Initializes a UriContent instance.
Remarks: This is used for content that is identified by a URI, such as an 
image or a file. For (binary) data URIs, use DataContent instead.
UsageContent Represents usage information associated with a chat request and
response.
Initializes a UsageContent instance.
UsageDetails Provides usage details about a request/response.
Initializes the UsageDetails instance.
Workflow A graph-based execution engine that orchestrates connected
executors.
Overview
A workflow executes a directed graph of executors connected via edge 
groups using a Pregel-like model, running in supersteps until the 
graph becomes idle. Workflows are created using the WorkflowBuilder 
class - do not instantiate this class directly.
Execution Model
Executors run in synchronized supersteps where each executor:
Is invoked when it receives messages from connected edge
groups
Can send messages to downstream executors via 
ctx.send_message()
Can yield workflow-level outputs via ctx.yield_output() 
Can emit custom events via ctx.add_event()

） Important
This is used for content that is identified by a URI, such 
as an image or a file.
For (binary) data URIs, use DataContent instead.


Messages between executors are delivered at the end of each 
superstep and are not visible in the event stream. Only workflow-level 
events (outputs, custom events) and status events are observable to 
callers.
Input/Output Types
Workflow types are discovered at runtime by inspecting:
Input types: From the start executor's input types
Output types: Union of all executors' workflow output types 
Access these via the input_types and output_types properties.
Execution Methods
The workflow provides two primary execution APIs, each supporting 
multiple scenarios:
run(): Execute to completion, returns WorkflowRunResult with all 
events
run_stream(): Returns async generator yielding events as they 
occur
Both methods support:
Initial workflow runs: Provide message parameter
Checkpoint restoration: Provide checkpoint_id (and optionally 
checkpoint_storage)
HIL continuation: Provide responses to continue after 
RequestInfoExecutor requests
Runtime checkpointing: Provide checkpoint_storage to 
enable/override checkpointing for this run
State Management
Workflow instances contain states and states are preserved across calls 
to run and run_stream. To execute multiple independent runs, create 
separate Workflow instances via WorkflowBuilder.
External Input Requests
Executors within a workflow can request external input using 
ctx.request_info():
1. Executor calls ctx.request_info() to request input
2. Executor implements response_handler() to process the response 
3. Requests are emitted as RequestInfoEvent instances in the event
stream


4. Workflow enters IDLE_WITH_PENDING_REQUESTS state 
5. Caller handles requests and provides responses via the
send_responses or send_responses_streaming methods
6. Responses are routed to the requesting executors and response
handlers are invoked
Checkpointing
Checkpointing can be configured at build time or runtime: 
Build-time (via WorkflowBuilder): workflow = 
WorkflowBuilder().with_checkpointing(storage).build()
Runtime (via run/run_stream parameters): result = await 
workflow.run(message, checkpoint_storage=runtime_storage)
When enabled, checkpoints are created at the end of each superstep, 
capturing:
Executor states
Messages in transit
Shared state Workflows can be paused and resumed across 
process restarts using checkpoint storage.
Composition
Workflows can be nested using WorkflowExecutor, which wraps a child 
workflow as an executor. The nested workflow's input/output types 
become part of the WorkflowExecutor's types. When invoked, the 
WorkflowExecutor runs the nested workflow to completion and 
processes its outputs.
Initialize the workflow with a list of edges.
WorkflowAgent An Agent subclass that wraps a workflow and exposes it as an agent.
Initialize the WorkflowAgent. 
WorkflowBuilder A builder class for constructing workflows.
This class provides a fluent API for defining workflow graphs by 
connecting executors with edges and configuring execution 
parameters. Call build to create an immutable Workflow instance.
Initialize the WorkflowBuilder with an empty list of edges and no 
starting executor.
WorkflowCheckpoint Represents a complete checkpoint of workflow state.
Checkpoints capture the full execution state of a workflow at a specific
point, enabling workflows to be paused and resumed.


WorkflowCheckpointSummary Human-readable summary of a workflow checkpoint. 
WorkflowContext Execution context that enables executors to interact with workflows
and other executors.
Overview
WorkflowContext provides a controlled interface for executors to send 
messages, yield outputs, manage state, and interact with the broader 
workflow ecosystem. It enforces type safety through generic 
parameters while preventing direct access to internal runtime 
components.
Type Parameters
The context is parameterized to enforce type safety for different 
operations:
WorkflowContext (no parameters)
For executors that only perform side effects without sending messages 
or yielding outputs:

Python

WorkflowContext[T_Out]
Enables sending messages of type T_Out to other executors:

Python

７ Note
The shared_state dict may contain reserved keys 
managed by the framework.
See SharedState class documentation for details on 
reserved keys.

   async def log_handler(message: str, ctx: 
WorkflowContext) -> None:
       print(f"Received: {message}")  # Only side 
effects


WorkflowContext[T_Out, T_W_Out]
Enables both sending messages (T_Out) and yielding workflow outputs 
(T_W_Out):

Python

Union Types
Multiple types can be specified using union notation:

Python

Initialize the executor context with the given workflow context. 
WorkflowErrorDetails Structured error information to surface in error events/results. 
WorkflowEvent Base class for workflow events.
Initialize the workflow event with optional data.
WorkflowExecutor An executor that wraps a workflow to enable hierarchical workflow
composition.
Overview

   async def processor(message: str, ctx: 
WorkflowContext[int]) -> None:
       result = len(message)
       await ctx.send_message(result)  # Send int to 
downstream executors

   async def dual_output(message: str, ctx: 
WorkflowContext[int, str]) -> None:
       await ctx.send_message(42)  # Send int message 
       await ctx.yield_output("complete")  # Yield 
str workflow output

   async def flexible(message: str, ctx: 
WorkflowContext[int | str, bool | dict]) -> None:
       await ctx.send_message("text")  # or send 42 
       await ctx.yield_output(True)  # or yield 
{"status": "done"}


WorkflowExecutor makes a workflow behave as a single executor 
within a parent workflow, enabling nested workflow architectures. It 
handles the complete lifecycle of sub-workflow execution including 
event processing, output forwarding, and request/response 
coordination between parent and child workflows.
Execution Model
When invoked, WorkflowExecutor:
1. Starts the wrapped workflow with the input message
2. Runs the sub-workflow to completion or until it needs external
input
3. Processes the sub-workflow's complete event stream after
execution
4. Forwards outputs to the parent workflow as messages
5. Handles external requests by routing them to the parent
workflow
6. Accumulates responses and resumes sub-workflow execution
Event Stream Processing
WorkflowExecutor processes events after sub-workflow completion: 
Output Forwarding
All outputs from the sub-workflow are automatically forwarded to the 
parent:
When allow_direct_output is False (default):
Python

When allow_direct_output is True: 
Request/Response Coordination
When sub-workflows need external information:

   # An executor in the sub-workflow yields outputs 
   await ctx.yield_output("sub-workflow result")
   # WorkflowExecutor forwards to parent via 
ctx.send_message()
   # Parent receives the output as a regular message


Python

State Management
WorkflowExecutor maintains execution state across request/response 
cycles:
Tracks pending requests by request_id
Accumulates responses until all expected responses are received 
Resumes sub-workflow execution with complete response batch 
Handles concurrent executions and multiple pending requests
Type System Integration
WorkflowExecutor inherits its type signature from the wrapped 
workflow:
Input Types
Matches the wrapped workflow's start executor input types:

Python

   # An executor in the sub-workflow makes request 
   request = MyDataRequest(query="user info")
   # WorkflowExecutor captures RequestInfoEvent and 
wraps it in a SubWorkflowRequestMessage
   # then send it to the receiving executor in parent 
workflow. The executor in parent workflow
   # can handle the request locally or forward it to 
an external source.
   # The WorkflowExecutor tracks the pending request, 
and implements a response handler.
   # When the response is received, it executes the 
response handler to accumulate responses
   # and resume the sub-workflow when all expected 
responses are received.
   # The response handler expects a 
SubWorkflowResponseMessage wrapping the response 
data.

   # If sub-workflow accepts str, WorkflowExecutor 
accepts str
   workflow_executor = WorkflowExecutor(my_workflow, 
id="wrapper")
   assert workflow_executor.input_types == 
my_workflow.input_types


Output Types
Combines sub-workflow outputs with request coordination types:

Python

Error Handling
WorkflowExecutor propagates sub-workflow failures: 
Captures WorkflowFailedEvent from sub-workflow
Converts to WorkflowErrorEvent in parent context
Provides detailed error information including sub-workflow ID
Concurrent Execution Support
WorkflowExecutor fully supports multiple concurrent sub-workflow 
executions:
Per-Execution State Isolation
Each sub-workflow invocation creates an isolated ExecutionContext:

Python

Request/Response Coordination
Responses are correctly routed to the originating execution:

   # Includes all sub-workflow output types
   # Plus SubWorkflowRequestMessage if sub-workflow 
can make requests
   output_types = workflow.output_types + 
[SubWorkflowRequestMessage]  # if applicable

   # Multiple concurrent invocations are supported 
   workflow_executor = WorkflowExecutor(my_workflow, 
id="concurrent_executor")
   # Each invocation gets its own execution context 
   # Execution 1: processes input_1 independently
   # Execution 2: processes input_2 independently
   # No state interference between executions


Each execution tracks its own pending requests and expected 
responses
Request-to-execution mapping ensures responses reach the 
correct sub-workflow
Response accumulation is isolated per execution
Automatic cleanup when execution completes
Memory Management
Unlimited concurrent executions supported
Each execution has unique UUID-based identification 
Cleanup of completed execution contexts 
Thread-safe state management for concurrent access
Important Considerations
Shared Workflow Instance: All concurrent executions use the same 
underlying workflow instance. For proper isolation, ensure that the 
wrapped workflow and its executors are stateless.

Python

Integration with Parent Workflows
Parent workflows can intercept sub-workflow requests: 
Implementation Notes
Sub-workflows run to completion before processing their results 
Event processing is atomic - all outputs are forwarded before 
requests
Response accumulation ensures sub-workflows receive
complete response batches
Execution state is maintained for proper resumption after 
external requests
Concurrent executions are fully isolated and do not interfere 
with each other
Initialize the WorkflowExecutor.

   # Avoid: Stateful executor with instance variables 
   class StatefulExecutor(Executor):
       def __init__(self):
           super().__init__(id="stateful")
           self.data = []  # This will be shared 
across concurrent executions!


WorkflowFailedEvent Built-in lifecycle event emitted when a workflow run terminates with
an error.
WorkflowOutputEvent Event triggered when a workflow executor yields output.
Initialize the workflow output event.
WorkflowRunResult Container for events generated during non-streaming workflow
execution.
Overview
Represents the complete execution results of a workflow run, 
containing all events generated from start to idle state. Workflows 
produce outputs incrementally through ctx.yield_output() calls during 
execution.
Event Structure
Maintains separation between data-plane and control-plane events: 
Data-plane events: Executor invocations, completions, outputs,
and requests (in main list)
Control-plane events: Status timeline accessible via 
status_timeline() method
Key Methods
get_outputs(): Extract all workflow outputs from the execution 
get_request_info_events(): Retrieve external input requests made 
during execution
get_final_state(): Get the final workflow state (IDLE, 
IDLE_WITH_PENDING_REQUESTS, etc.)
status_timeline(): Access the complete status event history

WorkflowStartedEvent Built-in lifecycle event emitted when a workflow run begins.
Initialize the workflow event with optional data. 
WorkflowStatusEvent Built-in lifecycle event emitted for workflow run state transitions.
Initialize the workflow status event with a new state and optional data. 
WorkflowValidationError Base exception for workflow validation errors.
WorkflowViz A class for visualizing workflows using graphviz and Mermaid.
Initialize the WorkflowViz with a workflow.


Enums

MagenticHumanInterventionDecision Decision options for human intervention responses. 
MagenticHumanInterventionKind The kind of human intervention being requested. 
ValidationTypeEnum Enumeration of workflow validation types.
WorkflowEventSource Identifies whether a workflow event came from the framework or an
executor.
Use FRAMEWORK for events emitted by built-in orchestration paths 
—even when the code that raises them lives in runner-related 
modules—and EXECUTOR for events surfaced by developer-
provided executor implementations.
WorkflowRunState Run-level state of a workflow execution.
Semantics:
STARTED: Run has been initiated and the workflow context has
been created. This is an initial state before any meaningful 
work is performed. In this codebase we emit a dedicated 
WorkflowStartedEvent for telemetry, and typically advance the 
status directly to IN_PROGRESS. Consumers may still rely on 
STARTED for state machines that need an explicit pre-work 
phase.
IN_PROGRESS: The workflow is actively executing (e.g., the 
initial message has been delivered to the start executor or a 
superstep is running). This status is emitted at the beginning 
of a run and can be followed by other statuses as the run 
progresses.
IN_PROGRESS_PENDING_REQUESTS: Active execution while 
one or more request-for-information operations are 
outstanding. New work may still be scheduled while requests 
are in flight.
IDLE: The workflow is quiescent with no outstanding requests 
and no more work to do. This is the normal terminal state for 
workflows that have finished executing, potentially having 
produced outputs along the way. 
IDLE_WITH_PENDING_REQUESTS: The workflow is paused 
awaiting external input (e.g., emitted a RequestInfoEvent). This 
is a non-terminal state; the workflow can resume when 
responses are supplied.
FAILED: Terminal state indicating an error surfaced. 
Accompanied by a WorkflowFailedEvent with structured error 
details.

ﾉ Expand table


CANCELLED: Terminal state indicating the run was cancelled 
by a caller or orchestrator. Not currently emitted by default 
runner paths but included for integrators/orchestrators that 
support cancellation.

Decorator to mark a function as agent middleware.
This decorator explicitly identifies a function as agent middleware, which processes 
AgentRunContext objects.

Python

Parameters

Name Description
func 
Required*

Callable[[AgentRunContext, Callable[[AgentRunContext], Awaitable[None]]], 
Awaitable[None]]
The middleware function to mark as agent middleware.

Returns

Type Description
Callable[[AgentRunContext, Callable[[AgentRunContext], 
Awaitable[None]]], Awaitable[None]]

The same function with agent 
middleware marker.

Examples
Python

Functions
agent_middleware

agent_middleware(func: Callable[[AgentRunContext, Callable[[AgentRunContext], 
Awaitable[None]]], Awaitable[None]]) -> Callable[[AgentRunContext, 
Callable[[AgentRunContext], Awaitable[None]]], Awaitable[None]]

ﾉ Expand table

ﾉ Expand table


Decorate a function to turn it into a AIFunction that can be passed to models and executed 
automatically.
This decorator creates a Pydantic model from the function's signature, which will be used to 
validate the arguments passed to the function and to generate the JSON schema for the 
function's parameters.
To add descriptions to parameters, use the Annotated type from typing with a string 
description as the second argument. You can also use Pydantic's Field class for more 
advanced configuration.

Python

   from agent_framework import agent_middleware, AgentRunContext, ChatAgent

   @agent_middleware
   async def logging_middleware(context: AgentRunContext, next):
       print(f"Before: {context.agent.name}") 
       await next(context)
       print(f"After: {context.result}")

   # Use with an agent
   agent = ChatAgent(chat_client=client, name="assistant", 
middleware=logging_middleware)
ai_function

７ Note
When approval_mode is set to "always_require", the function will not be executed
until explicit approval is given, this only applies to the auto-invocation flow.
It is also important to note that if the model returns multiple function calls, some that 
require approval
and others that do not, it will ask approval for all of them.

ai_function(func: Callable[[...], ReturnT | Awaitable[ReturnT]] | None = None, *, 
name: str | None = None, description: str | None = None, approval_mode: 
Literal['always_require', 'never_require'] | None = None, max_invocations: int | 
None = None, max_invocation_exceptions: int | None = None, additional_properties: 


Parameters

Name Description
func Callable[[...], <xref:agent_framework._tools.ReturnT> |
Awaitable[<xref:agent_framework._tools.ReturnT>]] | None 
The function to decorate.
Default value: None
name 
Required*

str | None

description 
Required*

str | None

approval_mode 
Required*

Literal['always_require', 'never_require'] | None

max_invocations 
Required*

int | None

max_invocation_exceptions 
Required*

int | None

additional_properties 
Required*

dict[str, Any] | None

Keyword-Only Parameters

Name Description
name The name of the function. If not provided, the function's __name__
attribute will be used. 
Default value: None
description A description of the function. If not provided, the function's docstring
will be used.
Default value: None
approval_mode Whether or not approval is required to run this tool. Default is that
approval is not needed.

dict[str, Any] | None = None) -> AIFunction[Any, ReturnT] | 
Callable[[Callable[[...], ReturnT | Awaitable[ReturnT]]], AIFunction[Any, 
ReturnT]]

ﾉ Expand table

ﾉ Expand table


Name Description
Default value: None
max_invocations The maximum number of times this function can be invoked. If None,
there is no limit, should be at least 1. 
Default value: None
max_invocation_exceptions The maximum number of exceptions allowed during invocations. If
None, there is no limit, should be at least 1. 
Default value: None
additional_properties Additional properties to set on the function.
Default value: None
Returns

Type Description
AIFunction[Any, <xref:agent_framework._tools.ReturnT>] | Callable[[Callable[[…], 
<xref:agent_framework._tools.ReturnT> | 
Awaitable[<xref:agent_framework._tools.ReturnT>]]], AIFunction[Any, 
<xref:agent_framework._tools.ReturnT>]]
Examples
Python

ﾉ Expand table

   from agent_framework import ai_function 
   from typing import Annotated

   @ai_function
   def ai_function_example(
       arg1: Annotated[str, "The first argument"], 
       arg2: Annotated[int, "The second argument"],
   ) -> str:
       # An example function that takes two arguments and returns a string.
       return f"arg1: {arg1}, arg2: {arg2}"

   # the same function but with approval required to run 
   @ai_function(approval_mode="always_require")
   def ai_function_example(
       arg1: Annotated[str, "The first argument"], 
       arg2: Annotated[int, "The second argument"],
   ) -> str:


Decorator to mark a function as chat middleware.
This decorator explicitly identifies a function as chat middleware, which processes 
ChatContext objects.

Python

Parameters

Name Description
func 
Required*

Callable[[ChatContext, Callable[[ChatContext], Awaitable[None]]], Awaitable[None]] 
The middleware function to mark as chat middleware.

Returns

Type Description
Callable[[ChatContext, Callable[[ChatContext], 
Awaitable[None]]], Awaitable[None]]

The same function with chat 
middleware marker.

       # An example function that takes two arguments and returns a string. 
       return f"arg1: {arg1}, arg2: {arg2}"

   # With custom name and description
   @ai_function(name="custom_weather", description="Custom weather function") 
   def another_weather_func(location: str) -> str:
       return f"Weather in {location}"

   # Async functions are also supported
   @ai_function
   async def async_get_weather(location: str) -> str:
       '''Get weather asynchronously.''' 
       # Simulate async operation
       return f"Weather in {location}"
chat_middleware

chat_middleware(func: Callable[[ChatContext, Callable[[ChatContext], 
Awaitable[None]]], Awaitable[None]]) -> Callable[[ChatContext, 
Callable[[ChatContext], Awaitable[None]]], Awaitable[None]]

ﾉ Expand table

ﾉ Expand table


Examples
Python

Factory function to create the appropriate edge runner for an edge group.

Python

Parameters

Name Description
edge_group 
Required*

<xref:agent_framework._workflows._edge.EdgeGroup> 
The edge group to create a runner for.

executors 
Required*

dict[str, Executor]
Map of executor IDs to executor instances.

Returns

Type Description
<xref:agent_framework._workflows._edge_runner.EdgeRunner> The appropriate EdgeRunner instance.

   from agent_framework import chat_middleware, ChatContext, ChatAgent

   @chat_middleware
   async def logging_middleware(context: ChatContext, next):
       print(f"Messages: {len(context.messages)}") 
       await next(context)
       print(f"Response: {context.result}")

   # Use with an agent
   agent = ChatAgent(chat_client=client, name="assistant", 
middleware=logging_middleware)
create_edge_runner

create_edge_runner(edge_group: EdgeGroup, executors: dict[str, Executor]) -> 
EdgeRunner

ﾉ Expand table

ﾉ Expand table


Decorator that converts a standalone function into a FunctionExecutor instance.
The @executor decorator is designed for standalone module-level functions only. For class-
based executors, use the Executor base class with @handler on instance methods.
Supports both synchronous and asynchronous functions. Synchronous functions are executed 
in a thread pool to avoid blocking the event loop.

Usage:

Python

Python

executor

） Important
Use @executor for standalone functions (module-level or local functions)
Do NOT use @executor with staticmethod or classmethod
For class-based executors, subclass Executor and use @handler on instance methods

   # Standalone async function (RECOMMENDED): 
   @executor(id="upper_case")
   async def to_upper(text: str, ctx: WorkflowContext[str]):
       await ctx.send_message(text.upper())

   # Standalone sync function (runs in thread pool): 
   @executor
   def process_data(data: str):
       return data.upper()

   # For class-based executors, use @handler instead: 
   class MyExecutor(Executor):
       def __init__(self):
           super().__init__(id="my_executor")
       @handler
       async def process(self, data: str, ctx: WorkflowContext[str]):
           await ctx.send_message(data.upper())


Parameters

Name Description
func Callable[[...], Any] | None
The function to decorate (when used without parentheses) 
Default value: None
id
Required*

str | None
Optional custom ID for the executor. If None, uses the function name.
Keyword-Only Parameters

Name Description
id Default value: None
Returns

Type Description
Callable[[Callable[[…], Any]], FunctionExecutor] | 
FunctionExecutor

A FunctionExecutor instance that can be wired into 
a Workflow.

Exceptions

Type Description
ValueError If used with staticmethod or classmethod (unsupported pattern)

Decorator to mark a function as function middleware.

executor(func: Callable[[...], Any] | None = None, *, id: str | None = None) -> 
Callable[[Callable[[...], Any]], FunctionExecutor] | FunctionExecutor

ﾉ Expand table

ﾉ Expand table

ﾉ Expand table

ﾉ Expand table

function_middleware


This decorator explicitly identifies a function as function middleware, which processes 
FunctionInvocationContext objects.

Python

Parameters

Name Description
func 
Required*

Callable[[FunctionInvocationContext, Callable[[FunctionInvocationContext], 
Awaitable[None]]], Awaitable[None]]
The middleware function to mark as function middleware.

Returns

Type Description
Callable[[FunctionInvocationContext, 
Callable[[FunctionInvocationContext], Awaitable[None]]], 
Awaitable[None]]

The same function with function 
middleware marker.

Examples
Python

function_middleware(func: Callable[[FunctionInvocationContext, 
Callable[[FunctionInvocationContext], Awaitable[None]]], Awaitable[None]]) -> 
Callable[[FunctionInvocationContext, Callable[[FunctionInvocationContext], 
Awaitable[None]]], Awaitable[None]]

ﾉ Expand table

ﾉ Expand table

   from agent_framework import function_middleware, FunctionInvocationContext, 
ChatAgent

   @function_middleware
   async def logging_middleware(context: FunctionInvocationContext, next):
       print(f"Calling: {context.function.name}") 
       await next(context)
       print(f"Result: {context.result}")

   # Use with an agent


Python

Parameters

Name Description
checkpoint 
Required*

WorkflowCheckpoint

Returns

Type Description
WorkflowCheckpointSummary

Get a logger with the specified name, defaulting to 'agent_framework'.

Python

Parameters

Name Description
name str
The name of the logger. Defaults to 'agent_framework'. 
Default value: "agent_framework"

   agent = ChatAgent(chat_client=client, name="assistant", 
middleware=logging_middleware)
get_checkpoint_summary

get_checkpoint_summary(checkpoint: WorkflowCheckpoint) -> 
WorkflowCheckpointSummary

ﾉ Expand table

ﾉ Expand table

get_logger

get_logger(name: str = 'agent_framework') -> Logger

ﾉ Expand table


Returns

Type Description
Logger The configured logger instance.

Decorator to register a handler for an executor.

Python

Parameters

Name Description
func 
Required*

Callable[[<xref:agent_framework._workflows._executor.ExecutorT>, Any, 
<xref:agent_framework._workflows._executor.ContextT>], Awaitable[Any]] 
The function to decorate. Can be None when used without parameters.

Returns

Type Description
Callable[[<xref:agent_framework._workflows._executor.ExecutorT>, Any, 
<xref:agent_framework._workflows._executor.ContextT>], 
Awaitable[Any]]

The decorated function with 
handler metadata.

Examples
@handler async def handle_string(self, message: str, ctx: WorkflowContext[str]) -> None:
...
@handler async def handle_data(self, message: dict, ctx: WorkflowContext[str | int]) -> None:

ﾉ Expand table

handler

handler(func: Callable[[ExecutorT, Any, ContextT], Awaitable[Any]]) -> 
Callable[[ExecutorT, Any, ContextT], Awaitable[Any]]

ﾉ Expand table

ﾉ Expand table


...

Prepare the values of the function call results.

Python

Parameters

Name Description
content 
Required*

TextContent | DataContent | TextReasoningContent | UriContent | FunctionCallContent | 
FunctionResultContent | ErrorContent | UsageContent | HostedFileContent | 
HostedVectorStoreContent | FunctionApprovalRequestContent | 
FunctionApprovalResponseContent | Any | list[TextContent | DataContent | 
TextReasoningContent | UriContent | FunctionCallContent | FunctionResultContent | 
ErrorContent | UsageContent | HostedFileContent | HostedVectorStoreContent | 
FunctionApprovalRequestContent | FunctionApprovalResponseContent | Any]

Returns

Type Description
str

Prepend "agent-framework" to the User-Agent in the headers.
When user agent telemetry is disabled through the AGENT_FRAMEWORK_USER_AGENT_DISABLED 
environment variable, the User-Agent header will not include the agent-framework

prepare_function_call_results

prepare_function_call_results(content: TextContent | DataContent | 
TextReasoningContent | UriContent | FunctionCallContent | FunctionResultContent | 
ErrorContent | UsageContent | HostedFileContent | HostedVectorStoreContent | 
FunctionApprovalRequestContent | FunctionApprovalResponseContent | Any | 
list[TextContent | DataContent | TextReasoningContent | UriContent | 
FunctionCallContent | FunctionResultContent | ErrorContent | UsageContent | 
HostedFileContent | HostedVectorStoreContent | FunctionApprovalRequestContent | 
FunctionApprovalResponseContent | Any]) -> str

ﾉ Expand table

ﾉ Expand table

prepend_agent_framework_to_user_agent


information. It will be sent back as is, or as an empty dict when None is passed.

Python

Parameters

Name Description
headers dict[str, Any] | None
The existing headers dictionary. 
Default value: None
Returns

Type Description
dict[str, 
Any]

A new dict with "User-Agent" set to "agent-framework-python/{version}" if headers is None. 
The modified headers dictionary with "agent-framework-python/{version}" prepended to the 
User-Agent.
Examples
Python

Decorator to register a handler to handle responses for a request.

prepend_agent_framework_to_user_agent(headers: dict[str, Any] | None = None) -> 
dict[str, Any]

ﾉ Expand table

ﾉ Expand table

   from agent_framework import prepend_agent_framework_to_user_agent
   # Add agent-framework to new headers
   headers = prepend_agent_framework_to_user_agent() 
   print(headers["User-Agent"])  # "agent-framework-python/0.1.0"
   # Prepend to existing headers
   existing = {"User-Agent": "my-app/1.0"}
   headers = prepend_agent_framework_to_user_agent(existing) 
   print(headers["User-Agent"])  # "agent-framework-python/0.1.0 my-app/1.0"
response_handler


Python

Parameters

Name Description
func 
Required*

Callable[[<xref:agent_framework._workflows._request_info_mixin.ExecutorT>, Any, Any, 
<xref:agent_framework._workflows._request_info_mixin.ContextT>], Awaitable[None]] 
The function to decorate.

Returns

Type Description
Callable[[<xref:agent_framework._workflows._request_info_mixin.ExecutorT 
>, Any, Any, 
<xref:agent_framework._workflows._request_info_mixin.ContextT>], 
Awaitable[None]]

The decorated function 
with handler metadata.

Examples
Python

response_handler(func: Callable[[ExecutorT, Any, Any, ContextT], Awaitable[None]]) 
-> Callable[[ExecutorT, Any, Any, ContextT], Awaitable[None]]

ﾉ Expand table

ﾉ Expand table

   @handler
   async def run(self, message: int, context: WorkflowContext[str]) -> None:
       # Example of a handler that sends a request 
       ...
       # Send a request with a `CustomRequest` payload and expect a `str` 
response.
       await context.request_info(CustomRequest(...), str)

   @response_handler
   async def handle_response(
       self,
       original_request: CustomRequest, 
       response: str,
       context: WorkflowContext[str], 
   ) -> None:
       # Example of a response handler for the above request 
       ...


Setup the logging configuration for the agent framework.

Python

Returns

Type Description
None

Class decorator that adds middleware support to an agent class.
This decorator adds middleware functionality to any agent class. It wraps the run() and
run_stream() methods to provide middleware execution.
The middleware execution can be terminated at any point by setting the context.terminate 
property to True. Once set, the pipeline will stop executing further middleware as soon as 
control returns to the pipeline.

   @response_handler
   async def handle_response(
       self,
       original_request: CustomRequest, 
       response: dict,
       context: WorkflowContext[int], 
   ) -> None:
       # Example of a response handler for a request expecting a dict response 
       ...
setup_logging

setup_logging() -> None

ﾉ Expand table

use_agent_middleware

７ Note
This decorator is already applied to built-in agent classes. You only need to use
it if you're creating custom agent implementations.


Python

Parameters

Name Description
agent_class 
Required*

type[<xref:TAgent>]
The agent class to add middleware support to.

Returns

Type Description
type[~<xref:TAgent>] The modified agent class with middleware support.
Examples
Python

Class decorator that adds middleware support to a chat client class.
This decorator adds middleware functionality to any chat client class. It wraps the 
get_response() and get_streaming_response() methods to provide middleware execution.

use_agent_middleware(agent_class: type[TAgent]) -> type[TAgent]

ﾉ Expand table

ﾉ Expand table

   from agent_framework import use_agent_middleware

   @use_agent_middleware 
   class CustomAgent:
       async def run(self, messages, **kwargs):
           # Agent implementation
           pass
       async def run_stream(self, messages, **kwargs):
           # Streaming implementation
           pass
use_chat_middleware


Python

Parameters

Name Description
chat_client_class 
Required*

type[<xref:TChatClient>]
The chat client class to add middleware support to.

Returns

Type Description
type[~<xref:TChatClient>] The modified chat client class with middleware support.
Examples
Python

７ Note
This decorator is already applied to built-in chat client classes. You only need to use
it if you're creating custom chat client implementations.

use_chat_middleware(chat_client_class: type[TChatClient]) -> type[TChatClient]

ﾉ Expand table

ﾉ Expand table

   from agent_framework import use_chat_middleware

   @use_chat_middleware 
   class CustomChatClient:
       async def get_response(self, messages, **kwargs):
           # Chat client implementation
           pass
       async def get_streaming_response(self, messages, **kwargs):
           # Streaming implementation
           pass


Class decorator that enables tool calling for a chat client.
This decorator wraps the get_response and get_streaming_response methods to automatically 
handle function calls from the model, execute them, and return the results back to the model 
for further processing.

Python

Parameters

Name Description
chat_client 
Required*

type[<xref:TChatClient>]
The chat client class to decorate.

Returns

Type Description
type[~<xref:TChatClient>] The decorated chat client class with function invocation enabled.
Exceptions

Type Description
ChatClientInitializationError If the chat client does not have the required methods.
Examples
Python

use_function_invocation

use_function_invocation(chat_client: type[TChatClient]) -> type[TChatClient]

ﾉ Expand table

ﾉ Expand table

ﾉ Expand table

   from agent_framework import use_function_invocation, BaseChatClient


Convenience function to validate a workflow graph.

Python

Parameters

Name Description
edge_groups 
Required*

Sequence[<xref:agent_framework._workflows._edge.EdgeGroup>] 
list of edge groups in the workflow

executors 
Required*

dict[str, Executor]
Map of executor IDs to executor instances

start_executor 
Required*

Executor
The starting executor (can be instance or ID)

Returns

Type Description
None

   @use_function_invocation
   class MyCustomClient(BaseChatClient):
       async def get_response(self, messages, **kwargs):
           # Implementation here
           pass
       async def get_streaming_response(self, messages, **kwargs):
           # Implementation here
           pass

   # The client now automatically handles function calls 
   client = MyCustomClient()
validate_workflow_graph

validate_workflow_graph(edge_groups: Sequence[EdgeGroup], executors: dict[str, 
Executor], start_executor: Executor) -> None

ﾉ Expand table

ﾉ Expand table


Exceptions

Type Description
WorkflowValidationError If any validation fails

ﾉ Expand table


Support for Agent Framework
👋 Welcome! There are a variety of ways to get supported in the Agent Framework world.

Your preference What's available
Read the docs This learning site is the home of the latest information for developers 
Visit the repo Our open-source GitHub repository is available for perusal and
suggestions
Report an issue Create a new issue to report bugs or request features 
Start a discussion Open a discussion to ask questions or share ideas 
Connect with the Agent
Framework Team

Visit our GitHub Discussions to get supported quickly with our CoC 
actively enforced
Office Hours We will be hosting regular office hours; the calendar invites and cadence
are located here: Community.MD

Last updated on 08/25/2026

ﾉ Expand table

Next steps
FAQ


Frequently Asked Questions

Microsoft Agent Framework is an open-source SDK for building AI agents that can reason, use 
tools, and interact with users and other agents. It supports multiple AI providers and languages.

Agent Framework currently supports .NET (C#) and Python.

Yes, Agent Framework is open source and available on GitHub .

Yes. Install the Microsoft-maintained agent-framework-builder-python skill for compatible coding 
agents such as GitHub Copilot, Claude Code, Cursor, and Codex. It's Python-only and separate 
from Agent Skills that an Agent Framework application loads at runtime.
GitHub CLI skill management is in preview. Preview the skill before installing it, choose the 
intended coding-agent client and project or user scope, and pin @python-1.23.0 when 
reproducibility matters.

Your preference What's available
Read the docs This learning site is the home of the latest information for
developers
Visit the repo Our open-source GitHub repository is available for perusal and
suggestions

General
What is Agent Framework?

What languages are supported?

Is Agent Framework open source?

Can a coding agent help me build a Python Agent 
Framework application?

Getting Help

ﾉ Expand table


Your preference What's available
Connect with the Agent Framework 
Team

Visit our GitHub Discussions

Office Hours We host regular office hours; details at Community.MD

Last updated on 10/26/2026

Next steps
Troubleshooting


Troubleshooting
This page covers common issues and solutions when working with Agent Framework.

Ensure you have the correct credentials configured for your AI provider. For Azure OpenAI, verify:
Azure CLI is installed and authenticated ( az login)
User has the Cognitive Services OpenAI User or Cognitive Services OpenAI Contributor 
role

Ensure you're using .NET 8.0 SDK or later. Run dotnet --version to check your installed version.

If you can't find a solution here, visit our GitHub Discussions for community support.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

７ Note
This page is being restructured. Common troubleshooting scenarios will be added.
Common Issues
Authentication Errors

Package Installation Issues

Getting Help

Next steps
FAQ


Upgrade guides
These guides cover breaking changes and migration steps between Agent Framework versions:
Migrate to MCP 2.x
Python workflow checkpoint replayability in 1.13.0 
Workflow APIs and Request-Response System in Python 
Python Options based on TypedDicts
2026 Python Significant Changes

Last updated on 10/26/2026

Next steps
FAQ


Migrate to MCP 2.x
Agent Framework Python 1.23.0 introduces three changes that can require code updates:
MCP integrations move to the MCP SDK 2.x high-level client lifecycle.
AG-UI endpoint registration requires an explicit authorization ownership mode.
DockerShellTool.extra_run_args is renamed to unsafe_extra_run_args.
The release also adds allowlisted A2A run-context forwarding, an opt-in provider compatibility 
option for sequential agents, and broader Python 3.15 support.

If you use the standard metapackage, upgrade it directly:

Bash

If you install individual packages, upgrade the packages used by the application in one operation. 
Agent Framework packages don't all share the same numeric version, so don't force every 
integration package to 1.23.0. Keep --pre only when the command includes an alpha or beta 
package.
Avoid running old and new workers against the same persisted sessions, histories, snapshots, or 
checkpoints during the upgrade. Python 1.22 introduced serialized hosted and merge_mode fields 
that older runtimes can't read.

Agent Framework 1.23 uses mcp>=2.2.0,<3 and treats the MCP SDK's high-level Client as the 
primary connection.

For most applications, continue to pass a URL or command to an Agent Framework MCP tool. 
Agent Framework creates, enters, reconnects, and closes the MCP client:

Python

Upgrade the package cohort together

python -m pip install --upgrade "agent-framework==1.23.0"

Migrate MCP connections

Keep simple framework-owned connections


Use the tool as an async context manager when your application controls its lifetime, or attach it 
to an Agent whose lifetime is managed with async with.

Use this pattern when the application must configure or reuse the MCP SDK client:

Python

The caller must enter the Client before the MCP tool connects and keep it entered for the 
complete agent or workflow run. Agent Framework doesn't close or replace a caller-owned client.
Don't combine mcp_client= with transport configuration such as url=, command=, headers, or a 
caller-owned HTTP client. These combinations mix ownership modes and fail early.

Caller-supplied ClientSession support remains as a deprecated compatibility path. It doesn't 
receive the high-level client's response caching, automatic multi-round-trip handling, or modern 
subscription behavior.
Replace code that reads MCPTool.session or passes a ClientSession with a caller-owned
mcp.Client. For high-level connections, MCPTool.session returns None.

from agent_framework import MCPStreamableHTTPTool
mcp_tool = MCPStreamableHTTPTool(
    name="microsoft-learn", 
    url="https://learn.microsoft.com/api/mcp",
)

Use a caller-owned high-level client

from agent_framework import MCPStreamableHTTPTool 
from mcp import Client
async with (
    Client(server="https://learn.microsoft.com/api/mcp") as mcp_client,
    MCPStreamableHTTPTool( 
        name="microsoft-learn",
        mcp_client=mcp_client,
    ) as mcp_tool,
):
    result = await agent.run("Find the relevant documentation.", tools=mcp_tool)

Replace low-level session access

Remove unsupported MCP features


Replace MCPWebsocketTool with MCPStreamableHTTPTool. The compatibility symbol raises 
when used.
Remove MCPTaskOptions and task_options. MCP Tasks aren't currently supported by the 
Python SDK runtime used by Agent Framework.
Don't build new integrations around sampling_callback. Server-initiated MCP sampling is 
deprecated; servers should call model-provider APIs directly.
Replace MCP hosting examples based on FastMCP with the MCP SDK 2.x MCPServer API.
For detailed lifecycle behavior, see Local MCP tools.

Every AG-UI endpoint must now declare who owns server-side state.

Use single_user=True only when every caller belongs to the same trust boundary and process-
local scope is sufficient:

Python

The generated scope changes when the endpoint is registered again. For durable single-user 
snapshots, checkpoints, or provider state, return an application-owned constant from
authorization_scope_resolver instead.

Resolve a stable scope from authenticated request context:

Python

Declare AG-UI authorization ownership

Local or single-user application

add_agent_framework_fastapi_endpoint(
    app,
    agent,
    "/agent",
    single_user=True,
)

Authenticated or shared application

import os
from fastapi import HTTPException, Security 
from fastapi.security import APIKeyHeader
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


The resolver can use FastAPI Depends, Security, headers, cookies, or Request. It must return a 
stable, nonempty scope for the principal or collaboration boundary that can access the same 
snapshots, sessions, checkpoints, detached runs, and approval state.
Authentication-only dependencies don't provide this scoping. Don't combine them with
single_user=True when different authenticated callers can reach the endpoint.
For more information, see AG-UI security considerations.

Rename the constructor argument:
Before:

Python

After:

Python

expected_api_key = os.environ["AG_UI_API_KEY"]

async def resolve_authorization_scope(
    api_key: str | None = Security(api_key_header),
) -> str:
    if api_key != expected_api_key:
        raise HTTPException(status_code=403, detail="Invalid API key.") 
    return "tenant:contoso:user:alice"

add_agent_framework_fastapi_endpoint(
    app,
    agent,
    "/agent",
    authorization_scope_resolver=resolve_authorization_scope,
)

Rename Docker shell extra arguments

DockerShellTool(extra_run_args=["--some-runtime-option"])

DockerShellTool( 
    unsafe_extra_run_args=["--some-runtime-option"],
)


These values are appended verbatim to the Docker or Podman command. They can weaken or 
bypass the tool's isolation defaults. Keep them developer-controlled, never populate them from 
user or model output, and prefer a dedicated constructor option when one exists.

Configure independent allow lists on both sides:

Python

The default is to send and accept nothing. Forwarded values must be JSON-compatible and 
aren't credentials or authorization by themselves.

Some chat-completions providers return an empty response when the input ends with an 
assistant message. Opt in only for those providers:

Python

The synthetic user continuation is added only to the invocation copy and isn't stored in the 
workflow conversation.

Review optional behavior changes
A2A forwarded context

from agent_framework.a2a import A2AAgent, A2AExecutor
client_agent = A2AAgent(
    name="remote", 
    url="https://a2a-agent.example.com", 
    forwarded_kwargs=["tenant_id", "trace"],
)
executor = A2AExecutor(
    local_agent,
    accepted_function_invocation_kwargs=["tenant_id"], 
    accepted_client_kwargs=["trace"],
)

Sequential provider compatibility

workflow = SequentialBuilder( 
    participants=[writer, reviewer],
    ensure_trailing_user_turn=True, 
).build()

Review Python version behavior


Python 1.25 supports Python 3.11 through 3.15 and no longer installs on Python 3.10. Redis is 
included in the standard installation on Python 3.15. The remaining version-specific limitation is:
Declarative Power Fx expressions aren't evaluated on Python 3.14 or 3.15.

Upgrade the complete package cohort in one operation.
Replace low-level MCP sessions with entered high-level mcp.Client instances where the 
application owns the connection.
Remove MCP WebSocket and task_options usage. Tools that require the Tasks extension 
are skipped, while tools that declare Tasks as optional continue through ordinary
tools/call requests.
Remove new server-initiated sampling usage.
Add an authorization resolver or single_user=True to every AG-UI endpoint.
Rename extra_run_args to unsafe_extra_run_args.
Review A2A forwarded context and sequential provider compatibility only when those opt-
in behaviors are needed.
Test persisted-state, approval, workflow, and hosting paths before a rolling deployment.
For the complete release summary, see Python 2026 significant changes.
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

Migration checklist


Upgrade Python workflow checkpoints 
to 1.13.0
Agent Framework 1.13.0 contains minor breaking changes to Python workflow execution. Most 
applications don't require changes. The changes affect applications that depend on exact 
superstep counts or iteration numbers, set max_iterations at the convergence boundary, inspect 
the initial message source ID, or make assumptions about checkpoint placement and ordering.

Before 1.13.0, checkpointing didn't fully meet its promise of capturing the workflow state needed 
to resume execution from any recorded boundary. The start executor ran before the superstep 
and checkpoint loop, so the earliest checkpoint contained the start executor's output and 
updated state, but not the original workflow input. Similarly, responses to request events were 
delivered and processed without first being recorded in a checkpoint. As a result, no checkpoint 
could replay the start executor from the original input or reproduce a human-in-the-loop 
continuation from the delivered response.

Version 1.13.0 closes these gaps. The start executor now runs in the first superstep, an entry 
checkpoint records the initial input before that superstep, and a response-entry checkpoint 
records delivered responses before they are processed. Together, these changes make a 
checkpointed workflow run fully replayable from its input, including human-in-the-loop 
continuations.

Background

Behavior changes

） Important
These changes don't affect checkpoints created before version 1.13.0. Existing checkpoints 
remain supported and can still be restored after upgrading.
Changes that might require action
ﾉ Expand table


Area Before 1.13.0 In 1.13.0 and later User impact
Start 
executor

The start 
executor ran 
before the 
superstep loop.

The input is queued for the start executor, 
which runs in the first superstep.

Each fresh run emits one 
additional
superstep_started and
superstep_completed 
event.

Iteration 
count

Iteration 1 
represented the 
first superstep 
after the start 
executor ran.

Iteration 1 runs the start executor. Later work 
shifts by one iteration.

A workflow that 
previously needed $N$ 
iterations now needs $N 
+ 1$.

Input 
message 
source

The initial 
message had 
the hardcoded 
source ID
"Workflow".

The initial message is delivered through the 
start executor's internal edge and has source ID
INTERNAL_SOURCE_ID(start_executor.id).

Code that reads or filters 
the initial message source 
ID must use the new 
value.

Area Before 1.13.0 In 1.13.0 and later Improvement 
Initial
checkpoint

The iteration-0 checkpoint was 
created after the start executor 
ran. It captured the executor's
output messages and updated 
state, but not the original input.

An entry checkpoint is 
created before superstep 
1. It records the original 
input queued for the start 
executor.

Restoring the entry 
checkpoint replays the 
complete run, including 
the start executor.

Response 
checkpoint

A response to a request event 
was delivered without first being 
recorded in a checkpoint.

A response-entry 
checkpoint is created after 
the response is delivered 
and before its consuming 
superstep runs.

Restoring the response-
entry checkpoint replays 
the continuation that 
consumes the response.

A fresh workflow run now produces one more pair of superstep events because the start executor 
runs in superstep 1:
superstep_started with iteration == 1 
superstep_completed with iteration == 1

Replayability improvements

ﾉ Expand table

Update superstep event handling


Subsequent executor work shifts by one superstep. Update tests, telemetry, progress indicators, 
or other code that assumes an exact event count or maps a particular executor to a fixed 
iteration.
Code that responds to event types without relying on their count or iteration doesn't need to 
change.

The max_iterations limit now includes the superstep that runs the start executor. If a workflow 
previously used its full limit, increase the configured value by one:

Python

No change is needed if the workflow already converges before reaching the configured limit.

If a start executor consumes the source ID of the initial message, replace the hardcoded
"Workflow" value with the source ID for the start executor's internal edge.
Before 1.13.0:

Python

In 1.13.0 and later:

Python

Review the maximum iteration limit

from agent_framework import WorkflowBuilder
workflow = WorkflowBuilder( 
    start_executor=start_executor,
    max_iterations=previous_max_iterations + 1, 
).build()

Update initial message source checks

is_workflow_input = ctx.source_executor_ids != ["Workflow"]

from agent_framework import INTERNAL_SOURCE_ID
is_workflow_input = ctx.source_executor_ids != [INTERNAL_SOURCE_ID(self.id)]


INTERNAL_SOURCE_ID(executor_id) currently returns "internal:<executor_id>". Use the helper 
instead of constructing this string so your code follows the framework's source ID format.

When checkpointing is enabled, every fresh run now creates an entry checkpoint at 
iteration_count == 0. This checkpoint contains the original input as an in-flight message
addressed to the start executor. Restoring it reruns the start executor and reproduces the 
complete workflow run.
After each completed superstep, the framework continues to create a checkpoint. For a run with 
$N$ supersteps, expect $N + 1$ checkpoints: the entry checkpoint followed by one checkpoint 
for each completed superstep.
Review code that assumes the iteration-0 checkpoint contains state produced by the start 
executor. That state now appears in the checkpoint created after superstep 1.

When you continue a workflow with workflow.run(responses=...), the framework now creates a 
response-entry checkpoint after queuing the responses and before running the superstep that 
consumes them. Restoring this checkpoint re-delivers the recorded responses and replays the 
rest of the workflow.
The response-entry checkpoint has the same iteration_count as the preceding checkpoint that 
contains the pending request. It is a separate checkpoint whose previous_checkpoint_id points 
to that pending-request checkpoint.

Update checkpoint handling
Initial input checkpoints

Request-response checkpoints

） Important
An iteration_count isn't guaranteed to be unique in a human-in-the-loop checkpoint 
history. Follow the previous_checkpoint_id chain to determine checkpoint order. If you need 
the latest checkpoint, use the checkpoint storage API instead of selecting the largest
iteration_count.
Migration checklist


Update assertions and event consumers that depend on exact superstep counts or iteration 
numbers.
Increase max_iterations by one only for workflows that reached the previous limit.
Replace initial source ID checks for "Workflow" with
INTERNAL_SOURCE_ID(start_executor.id).
Treat the iteration-0 checkpoint as the pre-execution input checkpoint.
Order human-in-the-loop checkpoints by lineage rather than assuming iteration_count is 
unique.
Verify that replaying an entry checkpoint and a response-entry checkpoint produces the 
expected output and side effects.
For implementation details, see Allow workflow checkpoint full replayability .

Last updated on 08/27/2026


Upgrade Guide: Workflow APIs and 
Request-Response System
This guide helps you upgrade your Python workflows to the latest API changes introduced in 
version 1.0.0b251104 .

This release includes two major improvements to the workflow system:

The workflow execution methods have been unified for simplicity:
Unified run(..., stream=True) and run() methods: Replace separate checkpoint-specific 
methods ( run_stream_from_checkpoint(), run_from_checkpoint())
Single interface: Use checkpoint_id parameter to resume from checkpoints instead of 
separate methods
Flexible checkpointing: Configure checkpoint storage at build time or override at runtime 
Clearer semantics: Mutually exclusive message (new run) and checkpoint_id (resume) 
parameters

The request-response system has been streamlined:
No more RequestInfoExecutor: Executors can now send requests directly
New @response_handler decorator: Replace RequestResponse message handlers 
Simplified request types: No inheritance from RequestInfoMessage required
Built-in capabilities: All executors automatically support request-response functionality 
Cleaner workflow graphs: Remove RequestInfoExecutor nodes from your workflows

We recommend migrating to the consolidated workflow APIs first, as this forms the foundation 
for all workflow execution patterns.

Overview of Changes

1. Consolidated Workflow Execution APIs

2. Simplified Request-Response System

Part 1: Unified Workflow Execution APIs


Before (Old API):

Python

After (New API):

Python

Key differences:
Use checkpoint_id parameter instead of separate method
Cannot provide both message and checkpoint_id (mutually exclusive) 
Must provide either message (new run) or checkpoint_id (resume)
checkpoint_storage is optional if checkpointing was configured at build time

The non-streaming run() method follows the same pattern:
Old:

Python

New:

Resuming from Checkpoints

# OLD: Separate method for checkpoint resume
async for event in workflow.run_stream_from_checkpoint(
    checkpoint_id="checkpoint-id", 
    checkpoint_storage=checkpoint_storage
):
    print(f"Event: {event}")

# NEW: Unified method with checkpoint_id parameter 
async for event in workflow.run(
    checkpoint_id="checkpoint-id",
    checkpoint_storage=checkpoint_storage,  # Optional if configured at build time 
    stream=True,
):
    print(f"Event: {event}")

Non-Streaming API

result = await workflow.run_from_checkpoint(
    checkpoint_id="checkpoint-id", 
    checkpoint_storage=checkpoint_storage
)


Python

When resuming from a checkpoint that has pending request-info events, the API re-emits these 
events automatically. You can capture and respond to them, or provide responses with
checkpoint_id in the same call.
Before (Old Behavior):

Python

After (New Behavior):

Python

result = await workflow.run( 
    checkpoint_id="checkpoint-id",
    checkpoint_storage=checkpoint_storage  # Optional if configured at build time
)
Checkpoint Resume with Pending Requests

# OLD: Could provide responses directly during resume 
responses = {
    "request-id-1": "user response data", 
    "request-id-2": "another response"
}
async for event in workflow.run_stream_from_checkpoint(
    checkpoint_id="checkpoint-id", 
    checkpoint_storage=checkpoint_storage, 
    responses=responses  # No longer supported
):
    print(f"Event: {event}")

# Capture re-emitted pending requests 
requests: dict[str, Any] = {}
async for event in workflow.run(checkpoint_id="checkpoint-id", stream=True):
    if event.type == "request_info":
        # Pending requests are automatically re-emitted
        print(f"Pending request re-emitted: {event.request_id}") 
        requests[event.request_id] = event.data
# Collect user responses
responses: dict[str, Any] = {}
for request_id, request_data in requests.items():
    response = handle_request(request_data)  # Your logic here 
    responses[request_id] = response


Here's a complete example showing checkpoint resume with pending human approval:

Python

# Send responses back to workflow
async for event in workflow.run(responses=responses, stream=True):
    if event.type == "output":
        print(f"Workflow output: {event.data}")
Complete Human-in-the-Loop Example

from agent_framework import (
    Executor,
    FileCheckpointStorage, 
    WorkflowBuilder, 
    handler,
    response_handler,
)
# ... (Executor definitions omitted for brevity)
async def run_interactive_session(
    workflow: Workflow,
    initial_message: str | None = None, 
    checkpoint_id: str | None = None,
) -> str:
    """Run workflow until completion, handling human input interactively."""
    requests: dict[str, HumanApprovalRequest] = {} 
    responses: dict[str, str] | None = None 
    completed_output: str | None = None
    while True:
        # Determine which API to call 
        if responses:
            # Send responses from previous iteration
            event_stream = workflow.run(responses=responses, stream=True) 
            requests.clear()
            responses = None
        else:
            # Start new run or resume from checkpoint 
            if initial_message:
                event_stream = workflow.run(initial_message, stream=True) 
            elif checkpoint_id:
                event_stream = workflow.run(checkpoint_id=checkpoint_id, stream=True) 
            else:
                raise ValueError("Either initial_message or checkpoint_id required")
        # Process events
        async for event in event_stream:
            if event.type == "status":
                print(event)


After migrating to the unified workflow APIs, update your request-response patterns to use the 
new integrated system.

Before:

Python

After:

Python

            if event.type == "output":
                completed_output = event.data
            if event.type == "request_info":
                if isinstance(event.data, HumanApprovalRequest):
                    requests[event.request_id] = event.data
        # Check completion
        if completed_output:
            break
        # Prompt for user input if we have pending requests 
        if requests:
            responses = prompt_for_responses(requests) 
            continue
        raise RuntimeError("Workflow stopped without completing or requesting input")
    return completed_output
Part 2: Simplified Request-Response System

1. Update Imports

from agent_framework import (
    RequestInfoExecutor, 
    RequestInfoMessage, 
    RequestResponse,
    # ... other imports
)

from agent_framework import (
    response_handler,
    # ... other imports
    # Remove: RequestInfoExecutor, RequestInfoMessage, RequestResponse
)


Before:

Python

After:

Python

Before:

Python

After:

Python

2. Update Request Types

from dataclasses import dataclass
from agent_framework import RequestInfoMessage
@dataclass
class UserApprovalRequest(RequestInfoMessage):
    """Request for user approval.""" 
    prompt: str = ""
    context: str = ""

from dataclasses import dataclass
@dataclass
class UserApprovalRequest:
    """Request for user approval.""" 
    prompt: str = ""
    context: str = ""
3. Update Workflow Graph

# Old pattern: Required RequestInfoExecutor in workflow 
approval_executor = ApprovalRequiredExecutor(id="approval") 
request_info_executor = RequestInfoExecutor(id="request_info")
workflow = ( 
    WorkflowBuilder(start_executor=approval_executor)
    .add_edge(approval_executor, request_info_executor) 
    .add_edge(request_info_executor, approval_executor) 
    .build()
)


Before:

Python

After:

Python

Before:

Python

# New pattern: Direct request-response capabilities 
approval_executor = ApprovalRequiredExecutor(id="approval")
workflow = ( 
    WorkflowBuilder(start_executor=approval_executor)
    .build()
)
4. Update Request Sending

class ApprovalRequiredExecutor(Executor):
    @handler
    async def process(self, message: str, ctx: WorkflowContext[UserApprovalRequest]) 
-> None:
        request = UserApprovalRequest( 
            prompt=f"Please approve: {message}",
            context="Important operation"
        )
        await ctx.send_message(request)

class ApprovalRequiredExecutor(Executor):
    @handler
    async def process(self, message: str, ctx: WorkflowContext) -> None:
        request = UserApprovalRequest( 
            prompt=f"Please approve: {message}",
            context="Important operation"
        )
        await ctx.request_info(request_data=request, response_type=bool)
5. Update Response Handling

class ApprovalRequiredExecutor(Executor):
    @handler
    async def handle_approval(
        self,
        response: RequestResponse[UserApprovalRequest, bool],


After:

Python

1. Simplified Interface: Single method for initial runs and checkpoint resume 
2. Clearer Semantics: Mutually exclusive parameters make intent explicit
3. Flexible Checkpointing: Configure at build time or override at runtime
4. Reduced Cognitive Load: Fewer methods to remember and maintain

1. Simplified Architecture: No need for separate RequestInfoExecutor components 
2. Type Safety: Direct type specification in request_info() calls
3. Cleaner Code: Fewer imports and simpler workflow graphs
4. Better Performance: Reduced message routing overhead
5. Enhanced Debugging: Clearer execution flow and error handling

        ctx: WorkflowContext[Never, str] 
    ) -> None:
        if response.data:
            await ctx.yield_output("Approved!")
        else:
            await ctx.yield_output("Rejected!")

class ApprovalRequiredExecutor(Executor):
    @response_handler
    async def handle_approval(
        self,
        original_request: UserApprovalRequest, 
        approved: bool,
        ctx: WorkflowContext
    ) -> None:
        if approved:
            await ctx.yield_output("Approved!")
        else:
            await ctx.yield_output("Rejected!")
Summary of Benefits
Unified Workflow APIs

Request-Response System

Testing Your Migration
Part 1 Checklist: Workflow APIs


1. Update API Calls: Replace run_stream_from_checkpoint() with run(checkpoint_id=...,
stream=True)
2. Update API Calls: Replace run_from_checkpoint() with run(checkpoint_id=...)
3. Use current resume shape: Pass responses with workflow.run(responses=..., stream=True)
or together with checkpoint_id when resuming and responding in one call
4. Add event capture: Implement logic to capture re-emitted request_info events ( event.type
== "request_info")
5. Test checkpoint resume: Verify pending requests are re-emitted and handled correctly

1. Verify Imports: Ensure no old imports remain ( RequestInfoExecutor, RequestInfoMessage,
RequestResponse)
2. Check Request Types: Confirm removal of RequestInfoMessage inheritance
3. Test Workflow Graph: Verify removal of RequestInfoExecutor nodes 
4. Validate Handlers: Ensure @response_handler decorators are applied 
5. Test End-to-End: Run complete workflow scenarios

After completing the migration:
1. Review the updated Requests and Responses Tutorial 
2. Explore advanced patterns in the User Guide
3. Check out updated samples in the repository
For additional help, refer to the Agent Framework documentation or reach out to the team and 
community.

Last updated on 08/25/2026

Part 2 Checklist: Request-Response System

Next Steps


Upgrade Guide: Chat Options as TypedDict 
with Generics
This guide helps you upgrade your Python code to the new TypedDict-based Options system 
introduced in version 1.0.0b260114 of the Microsoft Agent Framework. This is a breaking 
change that provides improved type safety, IDE autocomplete, and runtime extensibility.

This release introduces a major refactoring of how options are passed to chat clients and chat 
agents.

Previously, options were passed as direct keyword arguments on methods like get_response(),
get_streaming_response(), run(), and agent constructors:

Python

Most options are now passed through a single options parameter as a typed dictionary:

Python

Overview of Changes

How It Worked Before

# Options were individual keyword arguments 
response = await client.get_response(
    "Hello!",
    model="gpt-4", 
    temperature=0.7, 
    max_tokens=1000,
)
# For provider-specific options not in the base set, you used additional_properties 
response = await client.get_response(
    "Hello!",
    model="gpt-4", 
    additional_properties={"reasoning_effort": "medium"},
)
How It Works Now

# Most options go in a single typed dict 
response = await client.get_response(


Note: For Agents, the instructions and tools parameters remain available as direct 
keyword arguments on Agent.__init__() and client.as_agent(). For agent.run(), only
tools is available as a keyword argument:

Python

1. Consolidated Options Parameter: Most keyword arguments ( model, temperature, etc.) are
now passed via a single options dict
2. Exception for Agent Creation: instructions and tools remain available as direct keyword
arguments on Agent.__init__() and as_agent()
3. Exception for Agent Run: tools remains available as a direct keyword argument on
agent.run()
4. TypedDict-based Options: Options are defined as TypedDict classes for type safety
5. Generic Type Support: Chat clients and agents support generics for provider-specific
options, to allow runtime overloads
6. Provider-specific Options: Each provider has its own default TypedDict (e.g.,
OpenAIChatOptions, OllamaChatOptions)
7. No More additional_properties: Provider-specific parameters are now first-class typed
fields

    "Hello!",
    options={
        "model": "gpt-4",
        "temperature": 0.7,
        "max_tokens": 1000,
        "reasoning_effort": "medium",  # Provider-specific options included directly 
    },
)

# Agent creation accepts both tools and instructions as keyword arguments 
agent = Agent(
    client=client,
    tools=[my_function],
    instructions="You are a helpful assistant.", 
    default_options={"model": "gpt-4", "temperature": 0.7},
)
# agent.run() only accepts tools as a keyword argument 
response = await agent.run(
    "Hello!",
    tools=[another_function],  # Can override tools per-run
)

Key Changes


Type Safety: IDE autocomplete and type checking for all options
Provider Flexibility: Support for provider-specific parameters on day one
Cleaner Code: Consistent dict-based parameter passing
Easier Extension: Create custom options for specialized use cases (e.g., reasoning models or 
other API backends)

The most common change is converting individual keyword arguments to the options dictionary.
Before (keyword arguments):

Python

After (options dict):

Python

Benefits

