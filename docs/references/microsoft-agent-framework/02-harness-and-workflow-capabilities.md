Agent Harness
Context Providers 
Running Agents
Tools Overview
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/23/2026

 Tip
As a rule of thumb: if you want the AI to figure out how to accomplish a task, use a skill. If 
you need to guarantee what steps execute and in what order, use a workflow.
Next steps
Agent Harness 
Related content


CodeAct
CodeAct lets an agent solve a task by writing code and executing it through an execute_code 
tool. Instead of asking the model to emit one tool call at a time, CodeAct gives it a sandboxed 
place to combine control flow, data transformation, and tool orchestration inside a single 
execution step.
In Agent Framework, CodeAct is exposed through backend-specific packages rather than a single 
built-in core type. A connector can add the execute_code tool, inject runtime guidance, and 
optionally expose provider-owned tools that are callable from inside the sandbox.

Modern AI agents often aren't bottlenecked by model quality, but by orchestration overhead. 
When an agent chains together many small tool calls, each step usually requires another model 
turn, which increases both latency and token usage.
CodeAct collapses that model -> tool -> model loop. Instead of asking the model to pick one 
tool at a time, Agent Framework can expose a single execute_code tool and let the model express 
the full plan as a short program. The tools stay the same, the model stays the same, and the main 
change is that the plan runs once inside a sandbox instead of being scattered across several tool-
call turns.
For tool-heavy workloads, that change can materially reduce end-to-end latency and token usage 
while keeping the plan compact and auditable in one code block. See the Hyperlight CodeAct 
integration for a side-by-side wiring comparison.

Use CodeAct when a task benefits from:

２ Warning
Model-generated code is untrusted. Execute it only in an isolated, least-privileged 
environment with constrained filesystem, network, credentials, and host tools. Require 
approval before consequential actions.
Why CodeAct

When CodeAct is a good fit


combining multiple tool calls with loops, branching, filtering, or aggregation
transforming tool results before returning a final answer
generating larger structured outputs or artifacts as part of a run
keeping some tools available only inside a controlled execution environment
collapsing many small, chainable lookups or lightweight computations into one execution 
step
Stay with direct tool calling when:
the task only needs one or two tool calls, so there's little orchestration overhead to remove 
each call has side effects that should stay individually visible to the model and the user
you need per-call approval prompts instead of one approval decision around the whole
execute_code run

A CodeAct connector typically does four things for a run:
1. Adds an execute_code tool to the model-facing tool surface.
2. Supplies instructions for the configured sandbox runtime.
3. Optionally exposes provider-owned tools through call_tool(...).
4. Applies capability limits such as filesystem access or outbound-network allow lists.
Because the connector owns the runtime configuration, the exact setup details depend on the 
backend you choose.

How CodeAct fits in Agent Framework

Current limitations
２ Warning
Combining FIDES with current CodeAct providers isn't supported. FIDES is currently Python-
only and isn't available in .NET CodeAct providers.
Provider-managed host-tool calls inside generated code don't pass through the agent's per-
function middleware pipeline. Checks on direct agent tools or the outer execute_code call 
don't establish FIDES enforcement for nested calls or code-internal intermediate values. They 
also don't cover file or network capabilities.
Host tools must enforce their own authorization and destination controls. Keep FIDES-
dependent tools as direct agent tools, not CodeAct-managed tools, or leave CodeAct


CodeAct is a good fit for tool-heavy workflows, but keep in mind the following constraints:
Hyperlight CodeAct supports Python and .NET. Monty is Python-only; Local CodeAct is 
.NET-only.
Approvals currently apply to the execute_code call as a whole. If you need individual 
operations to be approved one by one, keep those operations as direct agent tools instead 
of relying on call_tool(...).
Tools reached through call_tool(...) still execute in the host process. Use narrow, 
reviewed host tools for sensitive I/O instead of broadening sandbox access unnecessarily. 
CodeAct works best when orchestration overhead dominates. For small tasks with only one 
or two tool calls, the added abstraction might not be worth it.
Tool names, parameter metadata, and return shapes matter more here because the model is 
writing code against that contract rather than choosing from one direct tool call at a time.

For .NET, Hyperlight CodeAct ships as the Microsoft.Agents.AI.Hyperlight package. Local 
CodeAct runs generated Python in a subprocess and relies on external isolation.
The Hyperlight package provides:
HyperlightCodeActProvider — an AIContextProvider that injects execute_code and CodeAct 
guidance for every run
HyperlightExecuteCodeFunction — a standalone AIFunction for static/manual wiring when 
the sandbox configuration is fixed
provider-managed tools that remain available inside the sandbox through call_tool(...)
CodeActApprovalMode and ApprovalRequiredAIFunction integration for approvals 
optional filesystem ( FileMounts, HostInputDirectory) and outbound-network
( AllowedDomains) configuration for the sandbox runtime

disabled for workflows that require these guarantees. This compatibility boundary is a 
current integration limitation, not an inherent limitation of the CodeAct pattern. See Agent 
security with FIDES.

Get started

） Important


See Hyperlight CodeAct for installation, examples, and runtime-specific guidance.

Hyperlight CodeAct 
Monty
Local CodeAct (.NET) 
Agent security with FIDES 
CodeAct paper
Code Interpreter
Tool Approval
Context Providers
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

The .NET package is in preview and depends on the Hyperlight.HyperlightSandbox.Api 
NuGet, which isn't published on nuget.org yet. See Hyperlight CodeAct for current install 
caveats and platform requirements.

Next steps
Agent Safety 
Related content


Agent Security with FIDES
Prompt injection is the #1 risk on the OWASP LLM Top 10, and most agents in production today 
defend against it with one of two heuristics: a defensive system prompt, or a hand-rolled allow-
list. Neither is deterministic. Both fail silently the day someone slips a [SYSTEM OVERRIDE] line into 
an issue body, an email, or a tool result.
FIDES (Flow Integrity Deterministic Enforcement System) is information-flow control as a first-
class middleware in Agent Framework. Every piece of content carries an integrity label 
(trusted/untrusted) and a confidentiality label (public/private/user-identity), labels propagate 
automatically through tool calls, and policies are enforced before a sensitive tool runs — not 
after.
FIDES is based on the FIDES paper by Costa et al. and ships in agent-framework-core as an 
experimental feature behind agent_framework.security.

 Tip
FIDES is a deterministic complement to the heuristic best-practices in Agent Safety. Read 
that page first for general guidance on trust boundaries, tool approval, and input validation; 
reach for FIDES when you need a deterministic guarantee about which untrusted data is 
allowed to drive which sensitive tool.

７ Note
FIDES is currently Python-only; its APIs aren't available in .NET. The .NET Hyperlight and 
Local CodeAct providers don't provide FIDES enforcement.
These providers invoke registered AIFunction host tools directly rather than routing nested 
calls through the agent's per-function middleware pipeline. Checks on direct agent tools or 
the outer execute_code call don't cover code-internal intermediate values or file and
network capabilities. Host tools must enforce their own authorization and destination 
controls. See CodeAct's current limitations.
For .NET agents, follow the general guidance in Agent Safety and gate high-risk direct tools 
behind Tool Approval.


Agent Safety — general best practices for safe agents
Tool Approval — gate high-risk tools behind human confirmation 
Function Tools
Context Providers
CodeAct — current compatibility boundary for generated-code workflows 
agent_framework.security source
FIDES samples
FIDES Developer Guide
FIDES paper (Costa et al., 2025)
Discussion #5624 — share feedback on FIDES
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

Next steps
Tools overview 
Related content


Agent looping
Agent looping re-invokes an agent until a completion condition is satisfied. Use it for iterative 
refinement, todo completion, waiting for background tasks, or evaluating whether an answer 
meets explicit criteria.
Always bound autonomous loops. A completion condition can fail, a model can stall, and an 
evaluator can be probabilistic.

Use the direct composition API when you want looping without the other Harness Agent defaults.
Import the loop types and wrap any AIAgent with LoopAgent. Its default maximum is 10 agent 
invocations:

C#

LoopAgent accepts one evaluator or an ordered collection:

Evaluator Continues while
CompletionMarkerLoopEvaluator The latest response doesn't contain the configured marker.

） Important
Agent looping is experimental.
Set up looping manually

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIAgent baseAgent = chatClient.AsAIAgent(); 
AIAgent agent = new LoopAgent(
    baseAgent,
    new CompletionMarkerLoopEvaluator("DONE"), 
    new LoopAgentOptions { MaxIterations = 5 });
Choose a completion condition

ﾉ Expand table


Evaluator Continues while
TodoCompletionLoopEvaluator A resolved TodoProvider still has incomplete items, optionally in
selected agent modes.
BackgroundTaskCompletionLoopEvaluator A resolved BackgroundAgentsProvider still has running tasks.
AIJudgeLoopEvaluator A separate judge client says the original request isn't fully
answered.
DelegateLoopEvaluator Your callback returns LoopEvaluation.Continue(...).

When multiple evaluators are configured, they run in order. The first evaluator that requests 
another iteration supplies its feedback; the loop stops only when all evaluators decline to 
continue.

The judge receives the original request and latest agent response. If it finds a gap, its analysis 
becomes feedback for the next iteration:

C#

Only use a judge endpoint you trust with the original request and generated response.

By default, LoopAgent reuses one session and sends the winning evaluator's latest feedback as 
the next input. FreshContextPerIteration = true instead rebuilds each pass from the original 
request plus an aggregated feedback log and resets or restores the session.

Use an AI judge

var evaluator = new AIJudgeLoopEvaluator(
    judgeClient,
    new AIJudgeLoopEvaluatorOptions 
    {
        Criteria =
        [
            "Answer every part of the request.",
            "Support conclusions with evidence.", 
        ],
    });
AIAgent loopAgent = new LoopAgent(
    agent,
    evaluator,
    new LoopAgentOptions { MaxIterations = 4 });

Control context and output


Non-streaming runs return an aggregated transcript by default. Set 
NonStreamingReturnsLastResponseOnly = true to return only the final response. Streaming always
emits every iteration and any visible on-behalf-of feedback messages.

Use the Harness Agent setup when you also want its preconfigured history, planning, memory, 
approval, and observability pipeline.
Set HarnessAgentOptions.LoopEvaluators. The harness applies LoopAgent as its outermost agent 
decorator:

C#

An empty or null LoopEvaluators collection leaves the harness single-shot.

LoopAgent stops before evaluating its completion condition when an iteration returns a pending 
tool-approval request. It returns the request to the caller instead of hiding it behind another 
autonomous iteration. After the caller supplies the approval response through the normal tool 
approval flow, the agent can continue.
LoopAgent doesn't add approval handling itself. The Harness Agent applies the loop outside 
ToolApprovalAgent, allowing pending approval requests to escape the loop.

Use looping with Harness Agent

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var options = new HarnessAgentOptions
{
    LoopEvaluators = 
    [
        new CompletionMarkerLoopEvaluator("DONE"), 
    ],
    LoopAgentOptions = new LoopAgentOptions
    {
        MaxIterations = 5,
    },
};
HarnessAgent agent = chatClient.AsHarnessAgent(options);
// Equivalent construction: new HarnessAgent(chatClient, options) 
AgentSession session = await agent.CreateSessionAsync();

Approval and session behavior


Reuse the same AgentSession across calls to continue the conversation. Loop iterations share 
that session by default. With FreshContextPerIteration = true, LoopAgent resets or restores 
caller-supplied session state where supported. Service-owned conversation storage can retain 
history when the serialized session contains only a remote conversation identifier.

Planning and todos 
Tool approval 
Agent Harness
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Next steps
Delegate work to background agents 
Go deeper


Background agents
Background agents let a parent agent delegate independent tasks to named child agents. Each 
task runs concurrently in its own child-agent session, while the parent keeps a task ID that it can 
use to wait, retrieve results, continue work, or release the task.

Background agents are different from background responses. A background response represents 
one provider request that the application polls or resumes. A background-agent task invokes 
another Agent Framework agent and later feeds that agent's text result back to the parent.

Each child agent must have a nonempty, case-insensitively unique name. Give child agents 
focused instructions and only the tools needed for their delegated role.
Import BackgroundAgentsProvider and add it to a regular agent through
ChatClientAgentOptions.AIContextProviders:

C#

BackgroundAgentsProviderOptions customizes the provider instructions and agent-list formatting.

） Important
Background agents are experimental.

Set up background agents manually

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var backgroundProvider = new BackgroundAgentsProvider(
    [webSearchAgent, codeAnalysisAgent]);
AIAgent parentAgent = chatClient.AsAIAgent(new ChatClientAgentOptions
{
    Name = "research-coordinator", 
    AIContextProviders = [backgroundProvider],
});
AgentSession session = await parentAgent.CreateSessionAsync();

Task lifecycle


The provider adds the same model-facing tools in .NET and Python:

Tool Lifecycle action
background_agents_start_task Start a nonblocking task on a named agent and return its
integer task ID.
background_agents_wait_for_first_completion Wait until the first task in a supplied set reaches a terminal
state.
background_agents_get_task_results Return completed text, a failure message, or the current
status.
background_agents_get_all_tasks List IDs, statuses, agent names, and descriptions. 
background_agents_continue_task Run follow-up input in the existing child session after a task
completes or fails.
background_agents_clear_completed_task Remove a terminal task and release its child session.

A typical parent-agent sequence is:
1. Start every independent task before waiting, so the tasks run concurrently.
2. Wait for the first completion, retrieve that result, and repeat until no tasks are running.
3. Continue a completed or failed task when follow-up work needs its existing conversation
context.
4. Clear terminal tasks after retrieving their results unless they will be continued.
Task status is running, completed, failed, or lost. A task becomes lost when its in-process task 
handle or child session is unavailable, such as after a process restart or session restore. 
Serializable task metadata can remain in the parent session, but in-flight work and child-session 
handles don't survive that boundary.
There is no cancellation tool in the provider. Let running tasks reach a terminal state before 
clearing them.
Reuse the same parent session across turns. Each task receives a dedicated child session. 
Continuing a terminal task reuses that child session; clearing it removes the task metadata and 
releases the child-session handle.
Task results are returned to the parent as text. The provider doesn't proxy a child's structured 
tool-approval request back through the parent, so configure child agents to complete delegated 
work without interactive approval or handle their approvals inside the child-agent host.

ﾉ Expand table


Wrap the manually composed parent with LoopAgent. BackgroundTaskCompletionLoopEvaluator 
continues only while a task remains in the Running state:

C#

The evaluator stops for completed, failed, and lost tasks.

Use this setup when you also want the Harness Agent's default planning, memory, approval, and 
observability pipeline.
Set HarnessAgentOptions.BackgroundAgents. Add the completion evaluator when the parent 
should keep running until delegated work is no longer running:

C#

Release a parent session from the host
７ Note
Host-side background-agent session release isn't currently available in .NET.
Add automatic waiting manually

AIAgent loopingParent = new LoopAgent(
    parentAgent,
    new BackgroundTaskCompletionLoopEvaluator(), 
    new LoopAgentOptions { MaxIterations = 10 });

Use background agents with Harness Agent

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var options = new HarnessAgentOptions
{
    Name = "research-coordinator",
    BackgroundAgents = [webSearchAgent, codeAnalysisAgent], 
    LoopEvaluators = [new BackgroundTaskCompletionLoopEvaluator()], 
    LoopAgentOptions = new LoopAgentOptions { MaxIterations = 10 },
};
HarnessAgent parentAgent = chatClient.AsHarnessAgent(options);
// Equivalent construction: new HarnessAgent(chatClient, options) 
AgentSession session = await parentAgent.CreateSessionAsync();


Use HarnessAgentOptions.BackgroundAgentsProviderOptions to customize provider instructions 
and agent-list formatting. Omitting LoopEvaluators keeps background delegation available 
without automatic re-invocation.

Only register child agents you trust. The parent can send them text derived from private or 
untrusted context, and their results are added back to the parent's context. A compromised child 
can exfiltrate delegated input or return indirect prompt-injection content.

Agent looping 
Background responses 
Sessions
Agent Harness
）Note: The author created this article with assistance from AI. Learn more

Last updated on 08/31/2026

Security considerations

Next steps
Plan work and track todos 
Go deeper


Planning and todos
Two context providers support long-running work:
A todo provider stores trackable work items and gives the agent tools to add, complete, 
remove, and inspect them.
An agent mode provider stores the current operating mode and gives the agent tools to 
read or change it.
Compose these providers directly when you only need planning, or use the Harness Agent to 
enable both as part of its broader default pipeline.

The .NET and Python providers expose the same model-facing tools:

Tool Purpose
todos_add Add one or more items with a title and optional description.
todos_complete Mark one or more items complete and include a completion reason.
todos_remove Remove items that are no longer relevant.
todos_get_remaining Return incomplete items.
todos_get_all Return complete and incomplete items.

The provider injects the current todo list before each run, so the agent can resume outstanding 
work.

AgentModeProvider supplies plan and execute modes by default:
1. Plan is interactive. The agent analyzes requirements, creates todos, asks clarifying questions,
presents a plan, and asks before changing modes.
2. Execute is autonomous. The agent works through the plan, makes reasonable choices when
details are ambiguous, and marks todos complete.

Todo tools

ﾉ Expand table

Plan and execute modes


The provider exposes mode_get and mode_set. Its instructions tell the model to use mode_set only 
when the user explicitly allows the transition. Applications can also change the mode directly, 
which causes the provider to inject a mode-change notification on the next run.

Import and construct the providers, then add them through
ChatClientAgentOptions.AIContextProviders:

C#

Customize mode names and instructions with AgentModeProviderOptions.Modes. The .NET todo 
provider stores state in AgentSession.StateBag. TodoProviderOptions can replace its instructions, 
suppress the injected todo-list message, or provide a custom message builder.
The default plan instructions include writing the plan to file memory. If the manually composed 
agent doesn't provide file-memory tools, customize the mode instructions or add a suitable 
memory provider.

C#

Use GetModeAsync to read the current mode.

Set up planning and todos manually

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var todoProvider = new TodoProvider();
var modeProvider = new AgentModeProvider(
    new AgentModeProviderOptions 
    {
        DefaultMode = "plan",
    });
AIAgent agent = chatClient.AsAIAgent(new ChatClientAgentOptions
{
    AIContextProviders = [todoProvider, modeProvider], 
});
AgentSession session = await agent.CreateSessionAsync();

Change modes from the application

await modeProvider.SetModeAsync(session, "execute");


Todo tracking records progress but doesn't by itself re-invoke the agent. Combine it with a 
bounded agent loop when execute mode should continue until every todo is complete:
Wrap the manually composed agent with LoopAgent. TodoCompletionLoopEvaluator can restrict 
looping to selected modes:

C#

Use this setup when you also want the Harness Agent's preconfigured history, memory, approval, 
and observability pipeline.
HarnessAgent enables TodoProvider and AgentModeProvider by default. Configure the mode 
provider and optional todo-driven loop through HarnessAgentOptions:

C#

Run the plan to completion manually

AIAgent loopingAgent = new LoopAgent(
    agent,
    new TodoCompletionLoopEvaluator(
        new TodoCompletionLoopEvaluatorOptions
        {
            Modes = ["execute"],
        }),
    new LoopAgentOptions { MaxIterations = 10 });
Use planning and todos with Harness Agent

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var options = new HarnessAgentOptions
{
    AgentModeProviderOptions = new AgentModeProviderOptions 
    {
        DefaultMode = "plan",
    },
    LoopEvaluators = 
    [
        new TodoCompletionLoopEvaluator(
            new TodoCompletionLoopEvaluatorOptions
            {
                Modes = ["execute"],
            }),
    ],
    LoopAgentOptions = new LoopAgentOptions { MaxIterations = 10 },
};


Set DisableTodoProvider or DisableAgentModeProvider to remove a default provider. To use a 
configured TodoProvider, disable the default and add your instance through AIContextProviders. 
You can resolve enabled providers through agent.GetService<TProvider>().

Use the same session across turns. Mode state is session-backed in both SDKs. .NET todo state is 
stored in AgentSession.StateBag; Python uses TodoSessionStore by default, while TodoFileStore 
or a custom TodoStore can externalize todo persistence.
Changing mode from application code queues a one-time mode-change notification for the next 
run. The model-facing mode_set tool doesn't queue that extra notification because the model 
already observed its own tool call.
The plan-to-execute confirmation is instruction-level behavior, not a tool-approval request. The 
todo and mode tools themselves don't require function approval; application code can change 
modes directly when your host has already obtained the required permission.

Agent looping 
Sessions
Context providers
）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

HarnessAgent agent = chatClient.AsHarnessAgent(options);
// Equivalent construction: new HarnessAgent(chatClient, options) 
AgentSession session = await agent.CreateSessionAsync();

Session behavior

Next steps
Understand the Agent Harness composition 
Go deeper


Tools Overview
Agent Framework supports many different types of tools that extend agent capabilities. Tools 
allow agents to interact with external systems, execute code, search data, and more.

Tool Type Description
Function Tools Custom code that agents can call during conversations 
Code Interpreter Execute code in a sandboxed environment
File Search Search through uploaded files
Web Search Search the web for information
Hosted MCP Tools MCP servers invoked by the provider runtime 
Local MCP Tools MCP servers running locally or on custom hosts 
Microsoft Foundry
Toolbox

Named, versioned bundles of hosted tool configurations managed in a Foundry 
project
Shell tools Local and containerized shell execution with environment probing and policy
controls

Tool Approval is a framework feature that lets you gate tool invocations through a human-in-the-
loop decision before the model receives the result. It works with providers whose clients invoke 
tools locally; service-side hosted tools follow the provider's own approval behavior. See the Tool 
Approval page for the full pattern, including how approvals interact with sessions, streaming, and 
middleware.

The OpenAI and Azure OpenAI providers each offer two client types — Responses and Chat 
Completion — with different tool capabilities. Azure OpenAI clients mirror their OpenAI 
equivalents. Copilot Studio and A2A agents run on a remote service so their capabilities are

Tool Types

ﾉ Expand table

Tool Approval

Provider Support Matrix


configured on the remote agent rather than through the Agent Framework client — they are not 
listed in the matrix.

Tool Type Responses Chat Completion Foundry Anthropic Ollama GitHub Copilot 
Function Tools ✅ ✅ ✅ ✅ ✅ ✅
Code Interpreter ✅ ❌ ✅ ❌ ❌ ❌
File Search ✅ ❌ ✅ ❌ ❌ ❌
Web Search ✅ ✅ ❌ ❌ ❌ ❌ 
Hosted MCP Tools ✅ ❌ ✅ ✅ ❌ ✅
Local MCP Tools ✅ ✅ ✅ ✅ ✅ ✅

You can use an agent as a function tool for another agent, enabling agent composition and more 
advanced workflows. The inner agent is converted to a function tool and provided to the outer 
agent, which can then call it as needed.
Call .AsAIFunction() on an AIAgent to convert it to a function tool that can be provided to 
another agent:

C#

ﾉ Expand table

７ Note
The Responses and Chat Completion columns apply to both OpenAI and Azure OpenAI —
the Azure variants mirror the same tool support as their OpenAI counterparts. The 
deprecated OpenAI Assistants API is no longer documented; for migration guidance see the 
Semantic Kernel migration guide.
Using an Agent as a Function Tool

// Create the inner agent with its own tools 
AIAgent weatherAgent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"), 
    new DefaultAzureCredential())
     .AsAIAgent(
        model: "gpt-4o-mini",
        instructions: "You answer questions about the weather.", 
        name: "WeatherAgent",


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/22/2026

        description: "An agent that answers questions about the weather.", 
        tools: [AIFunctionFactory.Create(GetWeather)]);
// Create the main agent and provide the inner agent as a function tool 
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"), 
    new DefaultAzureCredential())
     .AsAIAgent(
        model: "gpt-4o-mini",
        instructions: "You are a helpful assistant.", 
        tools: [weatherAgent.AsAIFunction()]);
// The main agent can now call the weather agent as a tool
Console.WriteLine(await agent.RunAsync("What is the weather like in Amsterdam?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Next steps
Function Tools


Using function tools with an agent
This tutorial step shows you how to use function tools with an agent, where the agent is built on 
the Azure OpenAI Chat Completion service.

For prerequisites and installing NuGet packages, see the Create and run a simple agent step in 
this tutorial.

Function tools are just custom code that you want the agent to be able to call when needed. You 
can turn any C# method into a function tool, by using the AIFunctionFactory.Create method to 
create an AIFunction instance from the method.
If you need to provide additional descriptions about the function or its parameters to the agent, 
so that it can more accurately choose between different functions, you can use the
System.ComponentModel.DescriptionAttribute attribute on the method and its parameters.
Here is an example of a simple function tool that fakes getting the weather for a given location. It 
is decorated with description attributes to provide additional descriptions about itself and its 
location parameter to the agent.

C#

） Important
Not all agent types support function tools. Some might only support custom built-in tools, 
without allowing the caller to provide their own functions. This step uses a ChatClientAgent, 
which does support function tools.
Prerequisites

Create the agent with function tools

using System.ComponentModel;
[Description("Get the weather for a given location.")]
static string GetWeather([Description("The location to get the weather for.")] string 
location)
    => $"The weather in {location} is cloudy with a high of 15°C.";


When creating the agent, you can now provide the function tool to the agent, by passing a list of 
tools to the AsAIAgent method.

C#

Now you can just run the agent as normal, and the agent will be able to call the GetWeather 
function tool when needed.

C#

A plain agent uses the tools you pass during agent construction, and you compose any additional 
providers or middleware yourself. A Harness Agent uses the same function tools, but

using System;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
     .AsAIAgent(
        model: "gpt-4o-mini",
        instructions: "You are a helpful assistant", 
        tools: [AIFunctionFactory.Create(GetWeather)]);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

Console.WriteLine(await agent.RunAsync("What is the weather like in Amsterdam?"));

 Tip
See the .NET samples for complete runnable examples.
Use function tools with Harness Agent


preconfigures the function-invocation pipeline, per-service-call history persistence, tool-approval 
support, and other harness capabilities.
Pass function tools through HarnessAgentOptions.ChatOptions.Tools when you create a
HarnessAgent with AsHarnessAgent:

C#

HarnessAgent configures FunctionInvokingChatClient automatically. Set 
HarnessAgentOptions.MaximumIterationsPerRequest to override its function-invocation limit; the
default null uses the FunctionInvokingChatClient default. The harness also adds 
HostedWebSearchTool by default, so set DisableWebSearch = true if the agent should expose only
the tools in ChatOptions.Tools.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    ChatOptions = new ChatOptions 
    {
        Instructions = "You are a helpful assistant.", 
        Tools = [AIFunctionFactory.Create(GetWeather)],
    }, 
});
AgentSession session = await agent.CreateSessionAsync(); 
AgentResponse response = await agent.RunAsync(
    "What is the weather like in Amsterdam?", 
    session);

Next steps
Using function tools with human in the loop approvals


Controlling tool availability

Last updated on 08/25/2026

７ Note
The progressive tool exposure API ( FunctionInvocationContext.add_tools / remove_tools) is 
currently Python-only.
Next steps
Function Tools

Defining Middleware


Using function tools with human in the 
loop approvals
This tutorial step shows you how to use function tools that require human approval with an 
agent, where the agent is built on the Azure OpenAI Chat Completion service.
When agents require any user input, for example to approve a function call, this is referred to as a 
human-in-the-loop pattern. An agent run that requires user input, will complete with a response 
that indicates what input is required from the user, instead of completing with a final answer. The 
caller of the agent is then responsible for getting the required input from the user, and passing it 
back to the agent as part of a new agent run.

For prerequisites and installing NuGet packages, see the Create and run a simple agent step in 
this tutorial.

When using functions, it's possible to indicate for each function, whether it requires human 
approval before being executed. This is done by wrapping the AIFunction instance in an
ApprovalRequiredAIFunction instance.
Here is an example of a simple function tool that fakes getting the weather for a given location.

C#

Prerequisites

Create the agent with function tools

using System;
using System.ComponentModel; 
using System.Linq;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
[Description("Get the weather for a given location.")]
static string GetWeather([Description("The location to get the weather for.")] string 
location)
    => $"The weather in {location} is cloudy with a high of 15°C.";


To create an AIFunction and then wrap it in an ApprovalRequiredAIFunction, you can do the 
following:

C#

When creating the agent, you can now provide the approval requiring function tool to the agent, 
by passing a list of tools to the AsAIAgent method.

C#

Since you now have a function that requires approval, the agent might respond with a request for 
approval instead of executing the function directly and returning the result. You can check the 
response content for any ToolApprovalRequestContent instances, which indicates that the agent 
requires user approval for a function.

C#

AIFunction weatherFunction = AIFunctionFactory.Create(GetWeather); 
AIFunction approvalRequiredWeatherFunction = new 
ApprovalRequiredAIFunction(weatherFunction);

AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"),
    new DefaultAzureCredential())
     .AsAIAgent(
        model: "gpt-4o-mini",
        instructions: "You are a helpful assistant", 
        tools: [approvalRequiredWeatherFunction]);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

AgentSession session = await agent.CreateSessionAsync();
AgentResponse response = await agent.RunAsync("What is the weather like in 
Amsterdam?", session);
var toolApprovalRequests = response.Messages
    .SelectMany(x => x.Contents) 
    .OfType<ToolApprovalRequestContent>() 
    .ToList();


If there are any function approval requests, the function call including its name and arguments is 
available from the ToolCall property on the ToolApprovalRequestContent instance. This can be 
shown to the user, so that they can decide whether to approve or reject the function call. For this 
example, assume there is one request.

C#

Once the user has provided their input, use the CreateResponse method on 
ToolApprovalRequestContent to create the approval response. Pass true to approve the function
call, or false to reject it.
The response content can then be passed to the agent in a new User ChatMessage, along with 
the same session object to get the result back from the agent.

C#

Whenever you are using function tools with human in the loop approvals, remember to check for
ToolApprovalRequestContent instances in the response, after each agent run, until all function 
calls have been approved or rejected.

Plain/manual composition requires an approval-marked tool and an approval-response loop. A 
Harness Agent uses the same approval-marked tools and response content, but also installs 
middleware for queued requests, standing "always approve" rules, and optional heuristic auto-
approval.

ToolApprovalRequestContent requestContent = toolApprovalRequests.First(); 
var functionCall = (FunctionCallContent)requestContent.ToolCall; 
Console.WriteLine($"We require approval to execute '{functionCall.Name}'");

var approvalMessage = new ChatMessage(ChatRole.User, 
[requestContent.CreateResponse(true)]);
Console.WriteLine(await agent.RunAsync(approvalMessage, session));

 Tip
See the .NET Agents Step 01: Using Function Tools with Approvals sample for a 
complete, runnable example.
Use tool approval with Harness Agent


Wrap functions that require approval in ApprovalRequiredAIFunction, then add them through
HarnessAgentOptions.ChatOptions.Tools:

C#

DisableToolAutoApproval defaults to false, so the harness adds ToolApprovalAgent. With the 
default ToolApprovalAgentOptions, no heuristic rules are configured; unmatched
ToolApprovalRequestContent items still return to the caller for approval. To add trusted auto-
approval callbacks, set ToolApprovalAgentOptions.AutoApprovalRules.
Setting DisableToolAutoApproval = true removes only the standing-rule, queuing, and heuristic 
auto-approval middleware. It doesn't remove the approval requirement from an
ApprovalRequiredAIFunction. Approval-response binding and bypassing of tools that don't 
require approval also remain enabled by default; their separate opt-outs are
DisableApprovalResponseBinding and DisableApprovalNotRequiredFunctionBypassing.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
var weatherTool = new ApprovalRequiredAIFunction(
    AIFunctionFactory.Create(GetWeather));
AIAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    ChatOptions = new ChatOptions 
    {
        Instructions = "You are a helpful assistant.", 
        Tools = [weatherTool],
    }, 
});
AgentSession session = await agent.CreateSessionAsync(); 
AgentResponse response = await agent.RunAsync(
    "What is the weather like in Amsterdam?", 
    session);

Next steps
Code Interpreter


Code Interpreter
Code Interpreter allows agents to write and execute code in a sandboxed environment. This is 
useful for data analysis, mathematical computations, file processing, and other tasks that benefit 
from code execution.

The following example shows how to create an agent with the Code Interpreter tool and read the 
generated output:

C#

７ Note
Code Interpreter availability depends on the underlying agent provider. See Providers 
Overview for provider-specific support.

２ Warning
Code, execution output, and generated files remain model-generated and untrusted even 
when execution occurs in a hosted sandbox. Validate results before using them for decisions, 
rendering them, or passing them to another system.

Create an agent with Code Interpreter

using System;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
// Requires: dotnet add package Microsoft.Agents.AI.Foundry --prerelease 
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
// Create an agent with the code interpreter hosted tool
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(
        model: deploymentName,
        instructions: "You are a helpful assistant that can write and execute Python 
code.",


C#

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/02/2026

        tools: [new CodeInterpreterToolDefinition()]);
var response = await agent.RunAsync("Calculate the factorial of 100 using code."); 
Console.WriteLine(response);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Read code output

// Inspect code interpreter output from the response 
foreach (var message in response.Messages)
{
    foreach (var content in message.Contents) 
    {
        if (content is CodeInterpreterContent codeContent) 
        {
            Console.WriteLine($"Code:\n{codeContent.Code}"); 
            Console.WriteLine($"Output:\n{codeContent.Output}");
        }
    }
}
Next steps
File Search


Native computer use
Native computer use lets a Responses model request ordered desktop or browser actions. Your 
application owns the execution environment, presents safety checks for approval, performs the 
actions, captures a screenshot, and returns the result to the model.
The following Python clients expose the native tool:

Client Factory Notes
OpenAIChatClient get_computer_tool() Uses the OpenAI Responses API. 
FoundryChatClient get_computer_tool() Requires azure-ai-projects 2.3.0 or later.

FoundryChatClient.get_computer_use_tool(...) is a separate preview API. For its configuration 
options, see the Microsoft Foundry model provider.

Create the provider tool and pass it to the agent:

Python

The model returns a Content item with type="computer_tool_call". The item includes:
An item id and a distinct call_id. 
An ordered actions list.
Optional pending_safety_checks.
Unanswered calls appear in AgentResponse.user_input_requests. Display the actions and 
warnings to the user before your application executes anything. The framework never

ﾉ Expand table

Add the tool to an agent

from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient
client = OpenAIChatClient() 
agent = Agent(
    client=client, 
    tools=[client.get_computer_tool()],
)


acknowledges safety checks automatically.

After your application executes the approved actions, return a screenshot in a tool message. The 
following fragment assumes request is the computer request, screenshot_bytes is a PNG 
captured by your execution environment, and confirmed_checks contains only checks that the 
user explicitly approved:

Python

Reuse the same AgentSession when you send the result. You can also provide the screenshot with
Content.from_uri(...) or Content.from_hosted_file(...). OpenAI and Foundry Responses 
require a screenshot even though the shared result type allows providers to omit one.
The ComputerSafetyCheck type and Content.from_computer_tool_call(...) and 
Content.from_computer_tool_result(...) constructors are experimental Agent Framework APIs.
Calls and results can be persisted with Content.to_dict() and restored with
Content.from_dict().

When a workflow pauses for native computer input, Agent Framework preserves the call ID, 
action order, and pending safety checks across checkpoints. If local function calls complete in the 
same batch, their results are returned with the computer result in the original call order.
If one computer request in an agent's pending batch is canceled, the remaining requests in that 
batch are also canceled. Already completed results remain in the terminal output, and the next 
turn starts with a fresh agent session.
）Note: The author created this article with assistance from AI. Learn more

Return the result

from agent_framework import Content, Message
result = Content.from_computer_tool_result(
    call_id=request.call_id, 
    screenshot=Content.from_data(screenshot_bytes, "image/png"), 
    acknowledged_safety_checks=confirmed_checks,
)
tool_message = Message(role="tool", contents=[result]) 
response = await agent.run(tool_message, session=session)

Workflow behavior


Last updated on 09/29/2026


File Search
File Search enables agents to search through uploaded files to find relevant information. This tool 
is particularly useful for building agents that can answer questions about documents, analyze file 
contents, and extract information.

The following example shows how to create an agent with the File Search tool:

C#

７ Note
File Search availability depends on the underlying agent provider. See Providers Overview 
for provider-specific support.

using System;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
// Requires: dotnet add package Microsoft.Agents.AI.Foundry --prerelease 
var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
    ?? throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
// Create an agent with the file search hosted tool
// Provide vector store IDs containing your uploaded documents
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(
        model: deploymentName,
        instructions: "You are a helpful assistant that searches through files to find 
information.",
        tools: [new FileSearchToolDefinition(vectorStoreIds: ["<your-vector-store-
id>"])]);
Console.WriteLine(await agent.RunAsync("What does the document say about today's 
weather?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,


）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Next steps
Web Search


Web Search
Web Search allows agents to search the web for up-to-date information. This tool enables agents 
to answer questions about current events, find documentation, and access information beyond 
their training data.

The following example shows how to create an agent with the Web Search tool:

C#

７ Note
Web Search availability depends on the underlying agent provider. See Providers Overview 
for provider-specific support.

using System;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
// Requires: dotnet add package Microsoft.Agents.AI.Foundry --prerelease
var endpoint = Environment.GetEnvironmentVariable("FOUNDRY_PROJECT_ENDPOINT")
    ?? throw new InvalidOperationException("FOUNDRY_PROJECT_ENDPOINT is not set."); 
var deploymentName = Environment.GetEnvironmentVariable("FOUNDRY_MODEL") ?? "gpt-5.4-
mini";
// Create an agent with hosted web search.
AIAgent agent = new AIProjectClient(new Uri(endpoint), new DefaultAzureCredential())
    .AsAIAgent(
        model: deploymentName,
        instructions: "You are a helpful assistant that can search the web for current 
information.",
        tools: [new HostedWebSearchTool()]);
Console.WriteLine(await agent.RunAsync("What is the current weather in Seattle?"));

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,


For a plain agent, add HostedWebSearchTool to the agent's tools, as shown earlier. HarnessAgent 
adds one HostedWebSearchTool by default, so no tool registration is required:

C#

Set DisableWebSearch = true when the selected provider doesn't support hosted web search or 
when you want to register a provider-specific search tool yourself through ChatOptions.Tools. If 
you add your own web-search tool without disabling the default, the agent receives both tools.
Web search is hosted by the model provider; there is no local search-client lifecycle for the 
Harness to manage. Availability, supported models, search parameters, data residency, and billing 
depend on the IChatClient provider. Unsupported clients can reject the hosted tool when the 
request is sent.
Treat search queries and results as data crossing an external trust boundary. Don't include secrets 
in queries, and treat retrieved pages as untrusted content that can contain indirect prompt 
injection. Verify important claims and citations before taking actions.
HarnessAgent is available from the Microsoft.Agents.AI.Harness package.

）Note: The author created this article with assistance from AI. Learn more

ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.
Use web search with Harness Agent

using Microsoft.Agents.AI;
AIAgent agent = chatClient.AsHarnessAgent(new HarnessAgentOptions
{
    ChatOptions = new() 
    {
        Instructions = "Use web search for current information and cite the sources 
you used.",
    }, 
});

Next steps
Hosted MCP Tools


Last updated on 10/28/2026


Using hosted MCP tools with agents
You can extend the capabilities of your Microsoft Foundry agent by connecting it to tools hosted 
on remote Model Context Protocol (MCP) servers (bring your own MCP server endpoint).

This section explains how to create an agent with a hosted Model Context Protocol (MCP) server 
integration. The agent can utilize MCP tools that are managed and executed by the backing AI 
service, allowing for secure and controlled access to external resources.

Hosted MCP Server: The MCP server is hosted and managed by Foundry, eliminating the 
need to manage server infrastructure
Persistent Agents: Agents are created and stored server-side, allowing for stateful 
conversations
Tool Approval Workflow: Configurable approval mechanisms for MCP tool invocations

The sample requires two environment variables:
AZURE_FOUNDRY_PROJECT_ENDPOINT: Your Foundry project endpoint URL 
AZURE_FOUNDRY_PROJECT_MODEL_ID: The model deployment name (defaults to "gpt-4.1-mini")

C#

The agent is configured with specific instructions and metadata:

How to use the Model Context Protocol tool

Key Features

How It Works
1. Environment Setup

var endpoint = Environment.GetEnvironmentVariable("AZURE_FOUNDRY_PROJECT_ENDPOINT")
    ?? throw new InvalidOperationException("AZURE_FOUNDRY_PROJECT_ENDPOINT is not 
set.");
var model = Environment.GetEnvironmentVariable("AZURE_FOUNDRY_PROJECT_MODEL_ID") ?? 
"gpt-4.1-mini";
2. Agent Configuration


C#

This creates an agent specialized for answering questions using Microsoft Learn documentation.

The sample creates an MCP tool definition that points to a hosted MCP server:

C#

Key Components:
serverLabel: A unique identifier for the MCP server instance
serverUrl: The URL of the hosted MCP server
AllowedTools: Specifies which tools from the MCP server the agent can use

The agent is created server-side using the Azure AI Projects SDK:

C#

const string AgentName = "MicrosoftLearnAgent";
const string AgentInstructions = "You answer questions by searching the Microsoft 
Learn content only.";

3. MCP Tool Definition

var mcpTool = new MCPToolDefinition(
    serverLabel: "microsoft_learn",
    serverUrl: "https://learn.microsoft.com/api/mcp");
mcpTool.AllowedTools.Add("microsoft_docs_search");

4. Agent Creation

var aiProjectClient = new AIProjectClient(new Uri(endpoint), new 
DefaultAzureCredential());
var agentVersion = await 
aiProjectClient.AgentAdministrationClient.CreateAgentVersionAsync(
    AgentName,
    new ProjectsAgentVersionCreationOptions( 
        new DeclarativeAgentDefinition(model)
        {
            Instructions = AgentInstructions,
            Tools = { mcpTool }
        }));

２ Warning


This creates a versioned agent that:
Lives on the Foundry service
Has access to the specified MCP tools
Can maintain conversation state across multiple interactions

The created agent is retrieved as an AIAgent instance:

C#

The sample configures tool resources with approval settings:

C#

Key Configuration:
MCPToolResource: Links the MCP server instance to the agent execution 
RequireApproval: Controls when user approval is needed for tool invocations
"never": Tools execute automatically without approval

DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

5. Agent Retrieval and Execution

AIAgent agent = aiProjectClient.AsAIAgent(agentVersion);
6. Tool Resource Configuration

var runOptions = new ChatClientAgentRunOptions()
{
    ChatOptions = new() 
    {
        RawRepresentationFactory = (_) => new ThreadAndRunOptions() 
        {
            ToolResources = new MCPToolResource(serverLabel: "microsoft_learn") 
            {
                RequireApproval = new MCPApproval("never"),
            }.ToToolResources()
        }
    }
};


"always": All tool invocations require user approval 
Custom approval rules can also be configured

The agent is invoked with a question and executes using the configured MCP tools:

C#

The sample demonstrates proper resource cleanup:

C#

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

7. Agent Execution

AgentSession session = await agent.CreateSessionAsync(); 
var response = await agent.RunAsync(
    "Please summarize the Azure AI Agent documentation related to MCP Tool calling?", 
    session,
    runOptions);
Console.WriteLine(response);
8. Cleanup

await aiProjectClient.AgentAdministrationClient.DeleteAgentAsync(agent.Id);

 Tip
See the .NET Foundry Agent Hosted MCP Sample for a complete runnable example.
Next steps
Local MCP Tools


Using MCP tools with Agents
Model Context Protocol is an open standard that defines how applications provide tools and 
contextual data to large language models (LLMs). It enables consistent, scalable integration of 
external tools into model workflows.
Microsoft Agent Framework supports integration with Model Context Protocol (MCP) servers, 
allowing your agents to access external tools and services. This guide shows how to connect to 
an MCP server and use its tools within your agent.

Before connecting, verify that you trust the server command or endpoint URL and the 
organization or publisher that operates or distributes the server.
Your use of Model Context Protocol servers is subject to the terms between you and the service 
provider. When you connect to a non-Microsoft service, some of your data (such as prompt 
content) is passed to the non-Microsoft service, or your application might receive data from the 
non-Microsoft service. You're responsible for your use of non-Microsoft services and data, along 
with any charges associated with that use.
The remote MCP servers that you decide to use with the MCP tool described in this article were 
created by third parties, not Microsoft. Microsoft hasn't tested or verified these servers. Microsoft 
has no responsibility to you or others in relation to your use of any remote MCP servers.
We recommend that you carefully review and track what MCP servers you add to your Agent 
Framework based applications. We also recommend that you rely on servers hosted by trusted 
service providers themselves rather than proxies.
The MCP tool allows you to pass custom headers, such as authentication keys or schemas, that a 
remote MCP server might need. We recommend that you review all data that's shared with 
remote MCP servers and that you log the data for auditing purposes. Be cognizant of non-
Microsoft practices for retention and location of data.

Considerations for using third-party MCP servers

） Important
You can specify per-run headers by including them in tool resources at each run, or 
configure a header_provider on Python local MCP tools. Review any API keys, OAuth access


For more information on MCP security, see:
Security Best Practices on the Model Context Protocol website.
Understanding and mitigating security risks in MCP implementations in the Microsoft 
Security Community Blog.
The .NET version of Agent Framework can be used together with the official MCP C# SDK to 
allow your agent to call MCP tools.
The following sample shows how to:
1. Set up and MCP server
2. Retrieve the list of available tools from the MCP Server
3. Convert the MCP tools to AIFunction's so they can be added to an agent 
4. Invoke the tools from an agent using function calling

First, create an MCP client that connects to your desired MCP server:

C#

In this example:
Name: A friendly name for your MCP server connection
Command: The executable to run the MCP server (here using npx to run a Node.js package) 
Arguments: Command-line arguments passed to the MCP server

Once connected, retrieve the list of tools available from the MCP server:

tokens, or other credentials shared with remote MCP servers.

Setting Up an MCP Client

using ModelContextProtocol.Client;
// Create an MCPClient for the GitHub server
await using var mcpClient = await McpClient.CreateAsync(new 
StdioClientTransport(new()
{
    Name = "MCPServer",
    Command = "npx",
    Arguments = ["-y", "--verbose", "@modelcontextprotocol/server-github"],
}));

Retrieving Available Tools


C#

The ListToolsAsync() method returns a collection of tools that the MCP server exposes. These 
tools are automatically converted to AITool objects that can be used by your agent.

Create your agent and provide the MCP tools during initialization:

C#

Key points:
Instructions: Provide clear instructions that align with the capabilities of your MCP tools 
Tools: Cast the MCP tools to AITool objects and spread them into the tools array
The agent will automatically have access to all tools provided by the MCP server

Once configured, your agent can automatically use the MCP tools to fulfill user requests:

// Retrieve the list of tools available on the GitHub server
var mcpTools = await mcpClient.ListToolsAsync().ConfigureAwait(false);

Create an Agent with MCP Tools

using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI; 
using Microsoft.Extensions.AI;
AIAgent agent = new AIProjectClient(
    new Uri(endpoint),
    new DefaultAzureCredential())
     .AsAIAgent(
         model: deploymentName,
         instructions: "You answer questions related to GitHub repositories only.", 
         tools: [.. mcpTools.Cast<AITool>()]);

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

Using the Agent


C#

The agent will:
1. Analyze the user's request
2. Determine which MCP tools are needed
3. Call the appropriate tools through the MCP server 
4. Synthesize the results into a coherent response

Make sure to set up the required environment variables:

C#

Always properly dispose of MCP client resources:

C#

Using await using ensures the MCP client connection is properly closed when it goes out of 
scope.

Popular MCP servers include:
@modelcontextprotocol/server-github: Access GitHub repositories and data 
@modelcontextprotocol/server-filesystem: File system operations 
@modelcontextprotocol/server-sqlite: SQLite database access

// Invoke the agent and output the text result
Console.WriteLine(await agent.RunAsync("Summarize the last four commits to the 
microsoft/semantic-kernel repository?"));

Environment Configuration

var endpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ?? 
    throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT is not set.");
var deploymentName = 
Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "gpt-4o-mini";
Resource Management

await using var mcpClient = await McpClient.CreateAsync(...);

Common MCP Servers


Each server provides different tools and capabilities that extend your agent's functionality. This 
integration allows your agents to seamlessly access external data and services while maintaining 
the security and standardization benefits of the Model Context Protocol.

You can expose an agent as an MCP server, allowing it to be used as a tool by any MCP-
compatible client (such as VS Code GitHub Copilot Agents or other agents). The agent's name 
and description become the MCP server metadata.
Wrap the agent in a function tool using .AsAIFunction(), create an McpServerTool, and register it 
with an MCP server:

C#

 Tip
The full source code and instructions to run this sample is available at 
https://github.com/microsoft/agent-framework/tree/main/dotnet/samples/02-
agents/ModelContextProtocol/Agent_MCP_Server .
Exposing an Agent as an MCP Server

using System;
using Azure.AI.Projects;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Extensions.DependencyInjection; 
using Microsoft.Extensions.Hosting;
using ModelContextProtocol.Server;
// Create the agent
AIAgent agent = new AIProjectClient(
    new Uri("<your-foundry-project-endpoint>"), 
    new DefaultAzureCredential())
        .AsAIAgent(
            model: "gpt-4o-mini",
            instructions: "You are good at telling jokes.", 
            name: "Joker");
// Convert the agent to an MCP tool
McpServerTool tool = McpServerTool.Create(agent.AsAIFunction());
// Set up the MCP server over stdio
HostApplicationBuilder builder = Host.CreateEmptyApplicationBuilder(settings: null); 
builder.Services
    .AddMcpServer() 
    .WithStdioServerTransport()


Install the required NuGet packages:

.NET CLI

）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/10/2026

    .WithTools([tool]);
await builder.Build().RunAsync();

２ Warning
DefaultAzureCredential is convenient for development but requires careful consideration in 
production. In production, consider using a specific credential (e.g.,
ManagedIdentityCredential) to avoid latency issues, unintended credential probing, and 
potential security risks from fallback mechanisms.

dotnet add package Microsoft.Agents.AI.Foundry --prerelease 
dotnet add package Microsoft.Extensions.Hosting
dotnet add package ModelContextProtocol
Next steps
Conversations & Memory


Workflow capabilities
Workflow capabilities add production behaviors and reusable patterns to functional or graph-
based workflows. For workflow APIs, executors, edges, events, state, and the execution model, see 
Workflows.

Capability Purpose
Agents in workflows Use agents as workflow participants and executors.
Workflows as agents Expose a workflow through the standard agent interface. 
Declarative workflows Define supported workflows through declarative configuration.

Capability Purpose
Human-in-the-loop Pause for external input and resume execution. 
Checkpoints and resuming Save and restore workflow progress.

Capability Purpose
Observability Export workflow spans, metrics, events, and delivery status. 
Visualization Render and export workflow topology.

Composition

ﾉ Expand table

Interaction and durability

ﾉ Expand table

Operations

ﾉ Expand table

Multi-agent orchestration


Orchestrations provide sequential, concurrent, handoff, group-chat, and Magentic patterns for 
coordinating agents.

Last updated on 08/25/2026

Next steps
Use agents in workflows


Agents in Workflows
This tutorial demonstrates how to integrate AI agents into workflows using Agent Framework. 
You'll learn to create workflows that leverage the power of specialized AI agents for content 
creation, review, and other collaborative tasks.

You'll create a workflow that:
Uses Azure Foundry Agent Service to create intelligent agents
Implements a French translation agent that translates input to French 
Implements a Spanish translation agent that translates French to Spanish 
Implements an English translation agent that translates Spanish back to English 
Connects agents in a sequential workflow pipeline
Streams real-time updates as agents process requests
Demonstrates proper resource cleanup for Azure Foundry agents

Agents in Workflows 
Direct edges 
Workflow Builder

.NET 8.0 SDK or later
An Azure Foundry project endpoint and model configured
Azure CLI installed and authenticated (for Azure credential authentication) 
A new console application

First, install the required packages for your .NET project:

.NET CLI

What You'll Build

Concepts Covered

Prerequisites

Step 1: Install NuGet packages


Configure the Azure Foundry client with environment variables and authentication:

C#

Implement a helper method to create Azure Foundry agents with specific instructions:

C#

dotnet add package Microsoft.Agents.AI.Foundry --prerelease 
dotnet add package Microsoft.Agents.AI.Workflows --prerelease
Step 2: Set Up Azure Foundry Client

using Azure.AI.Projects;
using Azure.AI.Projects.Agents;
using Azure.Identity;
using Microsoft.Agents.AI;
using Microsoft.Agents.AI.Foundry; 
using Microsoft.Agents.AI.Workflows; 
using Microsoft.Extensions.AI;
public static class Program
{
    private static async Task Main() 
    {
        // Set up the Azure AI Project client
        var endpoint = Environment.GetEnvironmentVariable("FOUNDRY_PROJECT_ENDPOINT")
            ?? throw new InvalidOperationException("FOUNDRY_PROJECT_ENDPOINT is not 
set.");
        var deploymentName = Environment.GetEnvironmentVariable("FOUNDRY_MODEL") ?? 
"gpt-4o-mini";
        var aiProjectClient = new AIProjectClient(new Uri(endpoint), new 
AzureCliCredential());
Step 3: Create Agent Factory Method

    /// <summary>
    /// Creates a translation agent for the specified target language.
    /// </summary>
    /// <param name="targetLanguage">The target language for translation</param>
    /// <param name="aiProjectClient">The AIProjectClient to create the agent</param> 
    /// <param name="model">The model to use for the agent</param>
    /// <returns>A FoundryAgent configured for the specified language</returns> 
    private static async Task<FoundryAgent> GetTranslationAgentAsync(
        string targetLanguage,
        AIProjectClient aiProjectClient, 
        string model)
    {
        string agentName = $"{targetLanguage}Translator";


Create three translation agents using the helper method:

C#

Connect the agents in a sequential workflow using the WorkflowBuilder:

C#

Run the workflow with streaming to observe real-time updates from all agents:

C#

        var version = await 
aiProjectClient.AgentAdministrationClient.CreateAgentVersionAsync(
            agentName,
            new ProjectsAgentVersionCreationOptions( 
                new DeclarativeAgentDefinition(model)
                {
                    Instructions = $"You are a translation assistant that translates 
the provided text to {targetLanguage}."
                }));
        return aiProjectClient.AsAIAgent(version); 
    }
}
Step 4: Create Specialized Azure Foundry Agents

        // Create agents
        AIAgent frenchAgent = await GetTranslationAgentAsync("French", 
aiProjectClient, deploymentName);
        AIAgent spanishAgent = await GetTranslationAgentAsync("Spanish", 
aiProjectClient, deploymentName);
        AIAgent englishAgent = await GetTranslationAgentAsync("English", 
aiProjectClient, deploymentName);
Step 5: Build the Workflow

        // Build the workflow by adding executors and connecting them 
        var workflow = new WorkflowBuilder(frenchAgent)
            .AddEdge(frenchAgent, spanishAgent)
            .AddEdge(spanishAgent, englishAgent)
            .Build();
Step 6: Execute with Streaming


Properly clean up the Azure Foundry agents after use:

C#

1. Azure Foundry Client Setup: Uses AIProjectClient with Azure CLI credentials for
authentication
2. Agent Creation: Creates versioned agents on Azure Foundry with specific instructions for
translation
3. Sequential Processing: French agent translates input first, then Spanish agent, then English
agent
4. Turn Token Pattern: Agents cache messages and only process when they receive a
TurnToken

        // Execute the workflow
        await using StreamingRun run = await 
InProcessExecution.RunStreamingAsync(workflow, new ChatMessage(ChatRole.User, "Hello 
World!"));
        // Must send the turn token to trigger the agents.
        // The agents are wrapped as executors. When they receive messages,
        // they will cache the messages and only start processing when they receive a 
TurnToken.
        await run.TrySendMessageAsync(new TurnToken(emitEvents: true));
        await foreach (WorkflowEvent evt in run.WatchStreamAsync()) 
        {
            if (evt is AgentResponseUpdateEvent executorComplete) 
            {
                Console.WriteLine($"{executorComplete.ExecutorId}: 
{executorComplete.Data}");
            }
        }
Step 7: Resource Cleanup

        // Cleanup the agents created for the sample. 
        await 
aiProjectClient.AgentAdministrationClient.DeleteAgentAsync(frenchAgent.Name);
        await 
aiProjectClient.AgentAdministrationClient.DeleteAgentAsync(spanishAgent.Name);
        await 
aiProjectClient.AgentAdministrationClient.DeleteAgentAsync(englishAgent.Name);
    }
How It Works


5. Streaming Updates: AgentResponseUpdateEvent provides real-time token updates as agents
generate responses
6. Resource Management: Proper cleanup of Azure Foundry agents using the Administration
API

Azure Foundry Agent Service: Cloud-based AI agents with advanced reasoning capabilities 
AIProjectClient: Client for creating and managing agents on Azure Foundry 
WorkflowEvent: Output events ( type="output") contain agent output data
( AgentResponseUpdate for streaming, AgentResponse for non-streaming)
TurnToken: Signal that triggers agent processing after message caching
Sequential Workflow: Agents connected in a pipeline where output flows from one to the 
next

For the complete working implementation of this Azure Foundry agents workflow, see the 
FoundryAgent Program.cs sample in the Agent Framework repository.

）Note: The author created this article with assistance from AI. Learn more

Last updated on 10/28/2026

Key Concepts

Complete Implementation

Next Steps
Human-in-the-Loop


Microsoft Agent Framework Workflows -
Human-in-the-loop (HITL)
This page provides an overview of Human-in-the-loop (HITL) interactions in the Microsoft Agent 
Framework Workflow system. HITL is achieved through the request and response handling 
mechanism in workflows, which allows executors to send requests to external systems (such as 
human operators) and wait for their responses before proceeding with the workflow execution.

Executors in a workflow can send requests to outside of the workflow and wait for responses. This 
is useful for scenarios where an executor needs to interact with external systems, such as human-
in-the-loop interactions, or any other asynchronous operations.
Let's build a workflow that asks a human operator to guess a number and uses an executor to 
judge whether the guess is correct.

Requests and responses are handled via a special type called RequestPort.
A RequestPort is a communication channel that allows executors to send requests and receive 
responses. When an executor sends a message to a RequestPort, the request port emits a
RequestInfoEvent that contains the details of the request. External systems can listen for these 
events, process the requests, and send responses back to the workflow. The framework 
automatically routes the responses back to the appropriate executor based on the original 
request.

C#

Add the input port to a workflow.

C#

Overview

Enable Request and Response Handling in a Workflow

// Create a request port that receives requests of type NumberSignal and responses of 
type int.
var numberRequestPort = RequestPort.Create<NumberSignal, int>("GuessNumber");


The definition of JudgeExecutor needs a target number and be able to judge whether the guess 
is correct. If it is not correct, it will send another request to ask for a new guess through the
RequestPort.

C#

JudgeExecutor judgeExecutor = new(42);
var workflow = new WorkflowBuilder(numberRequestPort)
    .AddEdge(numberRequestPort, judgeExecutor) 
    .AddEdge(judgeExecutor, numberRequestPort) 
    .WithOutputFrom(judgeExecutor)
    .Build();

internal enum NumberSignal
{
    Init,
    Above,
    Below,
}
internal sealed class JudgeExecutor() : Executor<int>("Judge")
{
    private readonly int _targetNumber; 
    private int _tries;
    public JudgeExecutor(int targetNumber) : this() 
    {
        this._targetNumber = targetNumber; 
    }
    public override async ValueTask HandleAsync(int message, IWorkflowContext context, 
CancellationToken cancellationToken = default)
    {
        this._tries++;
        if (message == this._targetNumber) 
        {
            await context.YieldOutputAsync($"{this._targetNumber} found in 
{this._tries} tries!", cancellationToken);
        }
        else if (message < this._targetNumber) 
        {
            await context.SendMessageAsync(NumberSignal.Below, cancellationToken: 
cancellationToken);
        }
        else
        {
            await context.SendMessageAsync(NumberSignal.Above, cancellationToken: 
cancellationToken);
        }
    }
}


A RequestPort emits a RequestInfoEvent when it receives a request. You can subscribe to these 
events to handle incoming requests from the workflow. When you receive a response from an 
external system, send it back to the workflow using the response mechanism. The framework 
automatically routes the response to the executor that sent the original request.

C#

The RequestPort pattern described above works with custom executors and WorkflowBuilder. 
When using agent orchestrations (such as sequential, concurrent, or group chat workflows), tool 
approval is achieved through the human-in-the-loop request/response mechanism.
Agents can use tools that require human approval before execution. When the agent attempts to 
call an approval-required tool, the workflow pauses and emits a RequestInfoEvent just like the
RequestPort pattern, but the event payload contains a ToolApprovalRequestContent (C# and Go)

Handling Requests and Responses

await using StreamingRun handle = await 
InProcessExecution.RunStreamingAsync(workflow, NumberSignal.Init); 
await foreach (WorkflowEvent evt in handle.WatchStreamAsync())
{
    switch (evt)
    {
        case RequestInfoEvent requestInputEvt:
            // Handle `RequestInfoEvent` from the workflow
            int guess = ...; // Get the guess from the human operator or any external 
system
            await 
handle.SendResponseAsync(requestInputEvt.Request.CreateResponse(guess));
            break;
        case WorkflowOutputEvent outputEvt:
            // The workflow has yielded output
            Console.WriteLine($"Workflow completed with result: {outputEvt.Data}"); 
            return;
    }
}

 Tip
See the full sample for the complete runnable project.
Human-in-the-Loop with Agent Orchestrations


or a Content with type == "function_approval_request" (Python) instead of a custom request 
type.
For interactive scenarios where an agent needs to gather more information from the user and 
iterate before proceeding; rather than only approving or rejecting a tool call; use the handoff 
orchestration. Handoff is interactive by default: when an agent responds without handing off to 
another agent, control returns to the user for the next input, which enables multi-turn back-and-
forth within the orchestration. Sequential, concurrent, and group chat orchestrations do not 
pause for free-form user input on their own; pair them with a RequestPort in a custom
WorkflowBuilder workflow when you need that control between steps.

To learn more about checkpoints, see Checkpoints.
When a checkpoint is created, pending requests are also saved as part of the checkpoint state. 
When you restore from a checkpoint, any pending requests will be re-emitted as
RequestInfoEvent objects, allowing you to capture and respond to them. You can also resume 
from a checkpoint and provide responses in the same call by passing both checkpoint_id and
responses to workflow.run(...).
After restoring, listen for the re-emitted request events and respond through the same response 
mechanism shown earlier for your language.

Learn about sequential orchestration with HITL.
Learn how to manage state in workflows.
Learn how to create checkpoints and resume from them. 
Learn how to monitor workflows.

 Tip
For complete examples with code, see:
Sequential orchestration with HITL 
GroupChatToolApproval sample (C#) 
Sequential tool approval sample (Python) 
Sequential request info sample (Python)
Checkpoints and Requests

Next Steps


Learn how to visualize workflows.

Last updated on 08/25/2026


Microsoft Agent Framework Workflows 
- Checkpoints
This page provides an overview of Checkpoints in the Microsoft Agent Framework Workflow 
system.

Checkpoints allow you to save the state of a workflow at specific points during its execution, and 
resume from those points later. This feature is particularly useful for the following scenarios:
Long-running workflows where you want to avoid losing progress in case of failures. 
Long-running workflows where you want to pause and resume execution at a later time. 
Workflows that require periodic state saving for auditing or compliance purposes. 
Workflows that need to be migrated across different environments or instances.

Remember that workflows are executed in supersteps, as documented in the workflow execution 
model. Checkpoints are created at the end of each superstep, after all executors in that superstep 
have completed their execution. A checkpoint captures the entire state of the workflow,
including:
The current state of all executors
All pending messages in the workflow for the next superstep 
Pending requests and responses
Shared states

To enable checkpointing, a CheckpointManager needs to be provided when running the workflow. 
A checkpoint can then be accessed via a SuperStepCompletedEvent, or through the Checkpoints 
property on the run.

C#

Overview

When Are Checkpoints Created?

Capturing Checkpoints

using Microsoft.Agents.AI.Workflows;


You can resume a workflow from a specific checkpoint directly on the same run.

C#

A rehydrated workflow must preserve the topology and executor identities of the workflow that 
created the checkpoint. How executor identity is resolved depends on the SDK and executor type.
Or you can rehydrate a workflow from a checkpoint into a new run instance.

C#

// Create a checkpoint manager to manage checkpoints
CheckpointManager checkpointManager = CheckpointManager.CreateInMemory();
// Run the workflow with checkpointing enabled 
StreamingRun run = await InProcessExecution
    .RunStreamingAsync(workflow, input, checkpointManager) 
    .ConfigureAwait(false);
await foreach (WorkflowEvent evt in run.WatchStreamAsync().ConfigureAwait(false))
{
    if (evt is SuperStepCompletedEvent superStepCompletedEvt) 
    {
        // Access the checkpoint
        CheckpointInfo? checkpoint = superStepCompletedEvt.CompletionInfo?.Checkpoint;
    }
}
// Checkpoints can also be accessed from the run directly 
IReadOnlyList<CheckpointInfo> checkpoints = run.Checkpoints;
Resuming from Checkpoints

// Assume we want to resume from the 6th checkpoint
CheckpointInfo savedCheckpoint = run.Checkpoints[5];
// Restore the state directly on the same run instance.
await run.RestoreCheckpointAsync(savedCheckpoint).ConfigureAwait(false);
await foreach (WorkflowEvent evt in run.WatchStreamAsync().ConfigureAwait(false))
{
    if (evt is WorkflowOutputEvent workflowOutputEvt) 
    {
        Console.WriteLine($"Workflow completed with result: 
{workflowOutputEvt.Data}");
    }
}
Rehydrating from Checkpoints

// A rehydrated workflow must preserve the topology and executor identities of the 
workflow that


For example, assign an ID that represents the agent's logical role:

C#

// created the checkpoint. This executor-only workflow rebuilds identically because 
its executors
// use fixed ids. Agent-based workflows must recreate each local agent with the same 
// ChatClientAgentOptions.Id (and, if set, the same Name), otherwise the executor ids 
no longer
// match the checkpoint and resume fails.
var newWorkflow = WorkflowFactory.BuildWorkflow();
const int CheckpointIndex = 5;
Console.WriteLine($"\n\nHydrating a new workflow instance from the {CheckpointIndex + 
1}th checkpoint.");
CheckpointInfo savedCheckpoint = checkpoints[CheckpointIndex];
await using StreamingRun newCheckpointedRun =
    await InProcessExecution.ResumeStreamingAsync(newWorkflow, savedCheckpoint, 
checkpointManager);

） Important
The workflow passed to ResumeStreamingAsync must have the same structure and executor 
identities as the workflow that created the checkpoint. If the workflow contains local
ChatClientAgent instances that are reconstructed across requests, dependency injection 
scopes, processes, or deployments, assign each agent a stable ChatClientAgentOptions.Id. If
an agent also sets a Name, keep that Name unchanged as well.

// Give each agent a stable, unique Id so its workflow executor identity stays the 
same when the
// workflow is reconstructed (for example per request or dependency-injection scope), 
which keeps
// checkpoints resumable. If an agent also has a Name, keep that stable too, since the 
executor
// identity includes it. Use a fixed logical role here, not a conversation, request, 
or user id.
internal const string IntakeAgentName = "Assistant";
public AIAgent IntakeAgent { get; } = chatClient.AsAIAgent(new ChatClientAgentOptions
{
    Id = "intake-agent", 
    Name = IntakeAgentName, 
    ChatOptions = new()
    {
        Instructions =
            """
            You receive a user request and are responsible for routing to the correct 
initial expert agent.
            """,


Apply this pattern to every agent that participates in the workflow. Agent IDs must be unique 
within the workflow and must be reused when reconstructing the same logical agent. Don't use 
conversation IDs, request IDs, user IDs, personally identifiable information, or secrets as agent 
IDs.
When an agent Name is set, the current .NET workflow executor identity is derived from both its
Name and Id, so changing either value makes the rebuilt workflow incompatible with the 
checkpoint. Assigning stable values does not repair checkpoints created with different or 
randomly generated IDs; start a new session and checkpoint lineage instead.
For related scenarios, see Workflows as Agents and Handoff orchestration.

To ensure that the state of an executor is captured in a checkpoint, the executor must override 
the OnCheckpointingAsync method and save its state to the workflow context.

C#

Also, to ensure the state is correctly restored when resuming from a checkpoint, the executor 
must override the OnCheckpointRestoredAsync method and load its state from the workflow

    }, 
});

Save Executor States

using Microsoft.Agents.AI.Workflows;
internal sealed partial class CustomExecutor() : Executor("CustomExecutor")
{
    private const string StateKey = "CustomExecutorState";
    private List<string> messages = new();
    [MessageHandler]
    private async ValueTask HandleAsync(string message, IWorkflowContext context) 
    {
        this.messages.Add(message); 
        // Executor logic...
    }
    protected override ValueTask OnCheckpointingAsync(IWorkflowContext context, 
CancellationToken cancellation = default)
    {
        return context.QueueStateUpdateAsync(StateKey, this.messages);
    }
}


context.

C#

Ensure that the storage location used for checkpoints is secured appropriately. Only authorized 
services and users should have read or write access to checkpoint data.

Learn how to monitor workflows.
Learn about state isolation in workflows. 
Learn how to visualize workflows.
）Note: The author created this article with assistance from AI. Learn more

Last updated on 11/01/2026

protected override async ValueTask OnCheckpointRestoredAsync(IWorkflowContext context, 
CancellationToken cancellation = default)
{
    this.messages = await context.ReadStateAsync<List<string>> 
(StateKey).ConfigureAwait(false);
}
Security Considerations
） Important
Checkpoint storage is a trust boundary. Whether you use the built-in storage 
implementations or a custom one, the storage backend must be treated as trusted, private 
infrastructure. Never load checkpoints from untrusted or potentially tampered sources.

Next Steps


Declarative Workflows - Overview
Declarative workflows allow you to define workflow logic using YAML configuration files instead 
of writing programmatic code. This approach makes workflows easier to read, modify, and share 
across teams.

With declarative workflows, you describe what your workflow should do rather than how to 
implement it. The framework handles the underlying execution, converting your YAML definitions 
into executable workflow graphs.
Key benefits:
Readable format: YAML syntax is easy to understand, even for non-developers 
Portable: Workflow definitions can be shared, versioned, and modified without code 
changes
Rapid iteration: Modify workflow behavior by editing configuration files
Consistent structure: Predefined action types ensure workflows follow best practices

Scenario Recommended Approach
Standard orchestration patterns Declarative
Workflows that change frequently Declarative
Non-developers need to modify workflows Declarative
Complex custom logic Programmatic
Maximum flexibility and control Programmatic
Integration with existing Python code Programmatic

Overview

When to Use Declarative vs. Programmatic Workflows
ﾉ Expand table

Basic YAML Structure


The YAML structure differs slightly between C# and Python implementations. See the language-
specific sections below for details.

Declarative workflows support a wide range of action kinds covering variable management, 
control flow, agent and tool invocation, HTTP and MCP integration, human-in-the-loop, and 
conversation control. The complete language-specific reference appears in each zone below; for 
an at-a-glance availability matrix across both languages, see Actions Quick Reference at the 
bottom of this article.

C# declarative workflows use a trigger-based structure:

YAML

Element Required Description
kind Yes Must be Workflow
trigger.kind Yes Trigger type (typically OnConversationStart)
trigger.id Yes Unique identifier for the workflow
trigger.actions Yes List of actions to execute

Action Types

C# YAML Structure

#
# Workflow description as a comment
#
kind: Workflow 
trigger:
  kind: OnConversationStart 
  id: my_workflow
  actions:
    - kind: ActionType
      id: unique_action_id
      displayName: Human readable name 
      # Action-specific properties
Structure Elements

ﾉ Expand table


Before you begin, ensure you have:
.NET 8.0 or later
A Microsoft Foundry project with at least one deployed agent 
The following NuGet packages installed:

Bash

The examples in this article load configuration from user secrets and environment variables, 
which requires the following NuGet packages:

Bash

If you intend to add MCP tool invocation action to your workflow, also install the following 
NuGet package:

Bash

Basic familiarity with YAML syntax 
Understanding of workflow concepts

Let's create a simple workflow that greets a user based on their input.

Create a file named greeting-workflow.yaml:

YAML

Prerequisites

dotnet add package Microsoft.Agents.AI.Workflows.Declarative.Foundry --prerelease

dotnet add package Microsoft.Extensions.Configuration.EnvironmentVariables 
dotnet add package Microsoft.Extensions.Configuration.UserSecrets

dotnet add package Microsoft.Agents.AI.Workflows.Declarative.Mcp --prerelease

Your First Declarative Workflow

Step 1: Create the YAML File

#
# This workflow demonstrates a simple greeting based on user input. 
# The user's message is captured via System.LastMessage.


Create a C# console application to execute the workflow. First, configure the agent provider that 
connects to Foundry:

C#

#
# Example input: 
# Alice
#
kind: Workflow 
trigger:
  kind: OnConversationStart 
  id: greeting_workflow 
  actions:
    # Capture the user's input from the last message 
    - kind: SetVariable
      id: capture_name
      displayName: Capture user name 
      variable: Local.userName
      value: =System.LastMessage.Text
    # Set a greeting prefix 
    - kind: SetVariable
      id: set_greeting
      displayName: Set greeting prefix 
      variable: Local.greeting
      value: Hello
    # Build the full message using an expression 
    - kind: SetVariable
      id: build_message
      displayName: Build greeting message
      variable: Local.message
      value: =Concat(Local.greeting, ", ", Local.userName, "!")
    # Send the greeting to the user 
    - kind: SendActivity
      id: send_greeting
      displayName: Send greeting to user 
      activity: =Local.message
Step 2: Configure the Agent Provider

using Azure.Identity;
using Microsoft.Agents.AI.Workflows;
using Microsoft.Agents.AI.Workflows.Declarative; 
using Microsoft.Extensions.Configuration;
// Load configuration (endpoint should be set in user secrets or environment 
variables)


C#

IConfiguration configuration = new ConfigurationBuilder()
    .AddUserSecrets<Program>() 
    .AddEnvironmentVariables() 
    .Build();
string foundryEndpoint = configuration["FOUNDRY_PROJECT_ENDPOINT"] 
    ?? throw new InvalidOperationException("FOUNDRY_PROJECT_ENDPOINT not configured");
// Create the agent provider that connects to Foundry
// WARNING: DefaultAzureCredential is convenient for development but requires 
// careful consideration in production environments.
AzureAgentProvider agentProvider = new(
    new Uri(foundryEndpoint), 
    new DefaultAzureCredential());
Step 3: Build and Run the Workflow

// Define workflow options with the agent provider 
DeclarativeWorkflowOptions options = new(agentProvider)
{
    Configuration = configuration,
    // LoggerFactory = loggerFactory, // Optional: Enable logging
    // ConversationId = conversationId, // Optional: Continue existing conversation
};
// Build the workflow from the YAML file
string workflowPath = Path.Combine(AppContext.BaseDirectory, "greeting-
workflow.yaml");
Workflow workflow = DeclarativeWorkflowBuilder.Build<string>(workflowPath, options);
Console.WriteLine($"Loaded workflow from: {workflowPath}"); 
Console.WriteLine(new string('-', 40));
// Create a checkpoint manager (in-memory for this example) 
CheckpointManager checkpointManager = CheckpointManager.CreateInMemory();
// Execute the workflow with input
string input = "Alice";
StreamingRun run = await InProcessExecution.RunStreamingAsync(
    workflow, 
    input, 
    checkpointManager);
// Process workflow events
await foreach (WorkflowEvent workflowEvent in run.WatchStreamAsync())
{
    switch (workflowEvent) 
    {
        case AgentResponseEvent responseEvent: 
            Console.WriteLine($"Response: {responseEvent.Response.Text}");
            break;


Declarative workflows in C# use namespaced variables to organize state:

Namespace Description Example
Local.* Variables local to the workflow Local.message
System.* System-provided values System.ConversationId, System.LastMessage

Variable Description
System.ConversationId Current conversation identifier

        case WorkflowErrorEvent errorEvent: 
            Console.WriteLine($"Error: {errorEvent.Data}");
            break;
    }
}
Console.WriteLine("Workflow completed!");
Expected Output

Loaded workflow from: C:\path\to\greeting-workflow.yaml 
----------------------------------------
Response: Hello, Alice! 
Workflow completed!
Core Concepts
Variable Namespaces

ﾉ Expand table

７ Note
C# declarative workflows do not use Workflow.Inputs or Workflow.Outputs namespaces. 
Input is received via System.LastMessage and output is sent via SendActivity actions.

System Variables

ﾉ Expand table


Variable Description
System.LastMessage The most recent user message
System.LastMessage.Text Text content of the last message

Values prefixed with = are evaluated as expressions using the PowerFx expression language:

YAML

Common functions include:
Concat(str1, str2, ...) - Concatenate strings
If(condition, trueValue, falseValue) - Conditional expression 
IsBlank(value) - Check if value is empty
Upper(text) / Lower(text) - Case conversion
Find(searchText, withinText) - Find text within string 
MessageText(message) - Extract text from a message object 
UserMessage(text) - Create a user message from text 
AgentMessage(text) - Create an agent message from text

The DeclarativeWorkflowOptions class provides configuration for workflow execution:

C#

Expression Language

# Literal value (no evaluation) 
value: Hello
# Expression (evaluated at runtime)
value: =Concat("Hello, ", Local.userName)
# Access last message text 
value: =System.LastMessage.Text

Configuration Options

DeclarativeWorkflowOptions options = new(agentProvider)
{
    // Application configuration for variable substitution 
    Configuration = configuration,
    // Continue an existing conversation (optional) 
    ConversationId = "existing-conversation-id",


The AzureAgentProvider connects your workflow to Foundry agents:

C#

Use InProcessExecution to run workflows and handle events. This example displays completed 
responses and handles input requests separately. It doesn't also display streaming updates or

    // Enable logging (optional) 
    LoggerFactory = loggerFactory,
    // MCP tool handler for InvokeMcpTool actions (optional) 
    McpToolHandler = mcpToolHandler,
    // HTTP request handler for HttpRequestAction actions (optional) 
    HttpRequestHandler = new DefaultHttpRequestHandler(),
    // PowerFx expression limits (optional) 
    MaximumCallDepth = 50, 
    MaximumExpressionLength = 10000,
    // Telemetry configuration (optional)
    ConfigureTelemetry = opts => { /* configure telemetry */ }, 
    TelemetryActivitySource = activitySource,
};
Agent Provider Setup

using Azure.Identity;
using Microsoft.Agents.AI.Workflows.Declarative;
// Create the agent provider with Azure credentials 
AzureAgentProvider agentProvider = new(
    new Uri("https://your-project.api.azureml.ms"), 
    new DefaultAzureCredential())
{
    // Optional: Define functions that agents can automatically invoke 
    Functions = [
        AIFunctionFactory.Create(myPlugin.GetData), 
        AIFunctionFactory.Create(myPlugin.ProcessItem),
    ],
    // Optional: Allow concurrent function invocation 
    AllowConcurrentInvocation = true,
    // Optional: Allow multiple tool calls per response 
    AllowMultipleToolCalls = true,
};
Workflow Execution


activity notifications for the same response:

C#

A workflow event stream contains several views of the same action. For example, a text
SendActivity action produces:

using Microsoft.Agents.AI.Workflows;
using Microsoft.Agents.AI.Workflows.Checkpointing;
// Create checkpoint manager (choose in-memory or file-based) 
CheckpointManager checkpointManager = CheckpointManager.CreateInMemory(); 
// Or persist to disk:
// var checkpointFolder = Directory.CreateDirectory("./checkpoints");
// var checkpointManager = CheckpointManager.CreateJson(
//     new FileSystemJsonCheckpointStore(checkpointFolder));
// Start workflow execution
StreamingRun run = await InProcessExecution.RunStreamingAsync(
    workflow, 
    input, 
    checkpointManager);
// Process events as they occur
await foreach (WorkflowEvent workflowEvent in run.WatchStreamAsync())
{
    switch (workflowEvent) 
    {
        case AgentResponseEvent response: 
            Console.WriteLine($"Agent: {response.Response.Text}");
            break;
        case RequestInfoEvent request:
            // Handle external input requests (human-in-the-loop)
            var userInput = await GetUserInputAsync(request);
            await run.SendResponseAsync(request.Request.CreateResponse(userInput)); 
            break;
        case SuperStepCompletedEvent checkpoint:
            // Checkpoint created - can resume from here if needed
            var checkpointInfo = checkpoint.CompletionInfo?.Checkpoint; 
            break;
        case WorkflowErrorEvent error: 
            Console.WriteLine($"Error: {error.Data}");
            break;
    }
}
Choose which response events to display


Event Purpose
MessageActivityEvent An activity notification containing the message text. 
AgentResponseUpdateEvent An AgentResponseUpdate containing text for streaming consumers.
AgentResponseEvent The completed AgentResponse, available as workflow output.

These events don't represent three separate messages or three executions of the action. Printing 
the text from each event displays the same message repeatedly.
There isn't a SendActivity or Question YAML setting that selects AgentResponseEvent instead of
AgentResponseUpdateEvent. Choose what your C# event handler displays:
For completed responses, handle AgentResponseEvent, as in the example above. You can still 
use RunStreamingAsync to receive other workflow events promptly.
For streaming text, handle AgentResponseUpdateEvent. Don't append a completed response's 
text again if its messages were already streamed. For SendActivity, the update and 
completed response share the response ID and message ID. Track the executor ID and 
message ID when correlating streamed and completed messages.
Handle RequestInfoEvent independently so the workflow can receive external input.
Filtering response text doesn't remove the need to answer requests.
When using workflow.AsAIAgent(), the includeWorkflowOutputsInResponse argument controls 
how workflow outputs are included in agent responses. It doesn't change which events a YAML 
action emits and isn't a switch for disabling streaming updates.

Workflows can be resumed from checkpoints for fault tolerance:

C#

ﾉ Expand table

Resuming from Checkpoints

// Save checkpoint info when workflow yields 
CheckpointInfo? lastCheckpoint = null;
await foreach (WorkflowEvent workflowEvent in run.WatchStreamAsync())
{
    if (workflowEvent is SuperStepCompletedEvent checkpointEvent) 
    {
        lastCheckpoint = checkpointEvent.CompletionInfo?.Checkpoint; 
    }
}


When you publish with Native AOT ( dotnet publish -p:PublishAot=true) or otherwise disable
System.Text.Json's reflection fallback
( <JsonSerializerIsReflectionEnabledByDefault>false</JsonSerializerIsReflectionEnabledByDefau
lt>), the default CheckpointManager.CreateJson(store) call fails on checkpoint commit or 
rehydration.
The declarative-workflow package ships a source-generated JsonSerializerOptions instance, 
DeclarativeWorkflowJsonOptions.Default, that covers every declarative-package type flowing
through the checkpoint pipeline. Pass it as the second argument to
CheckpointManager.CreateJson:

C#

// Later: Resume from the saved checkpoint 
if (lastCheckpoint is not null)
{
    // Recreate the workflow (can be on a different machine)
    Workflow workflow = DeclarativeWorkflowBuilder.Build<string>(workflowPath, 
options);
    StreamingRun resumedRun = await InProcessExecution.ResumeStreamingAsync(
        workflow, 
        lastCheckpoint, 
        checkpointManager);
    // Continue processing events...
}
AOT and Trim-Aggressive Checkpointing

using Microsoft.Agents.AI.Workflows.Checkpointing; 
using Microsoft.Agents.AI.Workflows.Declarative;
// AOT-safe: type info is resolved via the source-generated JsonSerializerContext, 
// so no runtime reflection is required.
CheckpointManager checkpointManager = CheckpointManager.CreateJson(
    store,
    DeclarativeWorkflowJsonOptions.Default);

７ Note
Passing DeclarativeWorkflowJsonOptions.Default is safe to use in non-AOT environments 
as well. It is a drop-in upgrade for CheckpointManager.CreateJson(store) — reflection-


DeclarativeWorkflowJsonOptions is marked [Experimental("MAAI001")]. Suppress the diagnostic 
at the call site or in your project file:

XML

If your workflow input, custom ActionExecutorResult.Result payloads, or non-primitive 
approval-request arguments are user-defined types, clone Default and append your own 
source-generated resolver:

C#

Where MyAppJsonContext is a JsonSerializerContext you define for your app's types:

C#

enabled apps see no behavior change. Adopt it unconditionally so the same code keeps 
working if you later publish with AOT or trimming.

<PropertyGroup> 
  <NoWarn>$(NoWarn);MAAI001</NoWarn>
</PropertyGroup>
Registering user-defined types

// Compose: declarative-package types + your app's source-gen context. 
JsonSerializerOptions options = new(DeclarativeWorkflowJsonOptions.Default); 
options.TypeInfoResolverChain.Add(MyAppJsonContext.Default); 
options.MakeReadOnly();
CheckpointManager checkpointManager = CheckpointManager.CreateJson(store, options);

[JsonSourceGenerationOptions(JsonSerializerDefaults.Web)] 
[JsonSerializable(typeof(MyWorkflowInput))] 
[JsonSerializable(typeof(MyCustomResult))]
internal sealed partial class MyAppJsonContext : JsonSerializerContext;

 Tip
For an end-to-end runnable example — including the YAML workflow, an 
AzureCliCredential-backed agent, and an observable "drop the options to see the failure"
mode — see the AotCheckpointing sample in dotnet/samples/03-
workflows/Declarative/AotCheckpointing. The sample's .csproj sets


Actions are the building blocks of declarative workflows. Each action performs a specific 
operation, and actions are executed sequentially in the order they appear in the YAML file.

All actions share common properties:

YAML

Sets a variable to a specified value.

YAML

With an expression:

YAML

Properties:

JsonSerializerIsReflectionEnabledByDefault=false to reproduce the AOT failure mode 
without requiring a full AOT publish.
Actions Reference

Action Structure

- kind: ActionType      # Required: The type of action
  id: unique_id         # Optional: Unique identifier for referencing
  displayName: Name     # Optional: Human-readable name for logging 
  # Action-specific properties...
Variable Management Actions
SetVariable

- kind: SetVariable
  id: set_greeting
  displayName: Set greeting message 
  variable: Local.greeting
  value: Hello World

- kind: SetVariable 
  variable: Local.fullName
  value: =Concat(Local.firstName, " ", Local.lastName)


Property Required Description
variable Yes Variable path (e.g., Local.name, Workflow.Outputs.result)
value Yes Value to set (literal or expression)

Sets multiple variables in a single action.

YAML

Properties:

Property Required Description
variables Yes Map of variable paths to values

Sets a text variable to a specified string value.

YAML

Properties:

ﾉ Expand table

SetMultipleVariables

- kind: SetMultipleVariables
  id: initialize_vars
  displayName: Initialize variables 
  variables:
    Local.counter: 0
    Local.status: pending
    Local.message: =Concat("Processing order ", Local.orderId)

ﾉ Expand table

SetTextVariable

- kind: SetTextVariable
  id: set_text
  displayName: Set text content 
  variable: Local.description
  value: This is a text description

ﾉ Expand table


Property Required Description
variable Yes Variable path for the text value
value Yes Text value to set

Clears a variable's value.

YAML

Properties:

Property Required Description
variable Yes Variable path to reset

Resets all variables in the current context.

YAML

Extracts or converts data into a usable format.

YAML

ResetVariable

- kind: ResetVariable 
  id: clear_counter
  variable: Local.counter

ﾉ Expand table

ClearAllVariables

- kind: ClearAllVariables
  id: clear_all
  displayName: Clear all workflow variables
ParseValue

- kind: ParseValue 
  id: parse_json
  displayName: Parse JSON response 
  source: =Local.rawResponse 
  variable: Local.parsedData


Properties:

Property Required Description
source Yes Expression returning the value to parse
variable Yes Variable path to store the parsed result

Modifies data in a structured table format.

YAML

Properties:

Property Required Description
table Yes Variable path to the table
operation Yes Operation type (add, update, delete)
row Yes Row data for the operation

Executes actions conditionally based on a condition.

YAML

ﾉ Expand table

EditTableV2

- kind: EditTableV2
  id: update_table
  displayName: Update configuration table 
  table: Local.configTable
  operation: update
  row:
    key: =Local.settingName 
    value: =Local.settingValue

ﾉ Expand table

Control Flow Actions
If

- kind: If
  id: check_age


Properties:

Property Required Description
condition Yes Expression that evaluates to true/false
then Yes Actions to execute if condition is true
else No Actions to execute if condition is false

Evaluates multiple conditions like a switch/case statement.

YAML

  displayName: Check user age 
  condition: =Local.age >= 18 
  then:
    - kind: SendActivity
      activity:
        text: "Welcome, adult user!" 
  else:
    - kind: SendActivity
      activity:
        text: "Welcome, young user!"

ﾉ Expand table

ConditionGroup

- kind: ConditionGroup 
  id: route_by_category
  displayName: Route based on category 
  conditions:
    - condition: =Local.category = "electronics"
      id: electronics_branch 
      actions:
        - kind: SetVariable
          variable: Local.department
          value: Electronics Team
    - condition: =Local.category = "clothing"
      id: clothing_branch 
      actions:
        - kind: SetVariable
          variable: Local.department
          value: Clothing Team
  elseActions:
    - kind: SetVariable
      variable: Local.department 
      value: General Support


Properties:

Property Required Description
conditions Yes List of condition/actions pairs (first match wins)
elseActions No Actions if no condition matches

Iterates over a collection.

YAML

Properties:

Property Required Description
source Yes Expression returning a collection
itemName No Variable name for current item (default: item)
indexName No Variable name for current index (default: index)
actions Yes Actions to execute for each item

Exits the current loop immediately.

YAML

ﾉ Expand table

Foreach

- kind: Foreach
  id: process_items
  displayName: Process each item 
  source: =Local.items
  itemName: item
  indexName: index
  actions:
    - kind: SendActivity
      activity:
        text: '=Concat("Processing item ", index, ": ", item)'

ﾉ Expand table

BreakLoop


Skips to the next iteration of the loop.

YAML

Jumps to a specific action by ID.

YAML

- kind: Foreach
  source: =Local.items
  actions:
    - kind: If
      condition: =item = "stop" 
      then:
        - kind: BreakLoop
    - kind: SendActivity
      activity:
        text: =item
ContinueLoop

- kind: Foreach
  source: =Local.numbers
  actions:
    - kind: If
      condition: =item < 0 
      then:
        - kind: ContinueLoop
    - kind: SendActivity
      activity:
        text: '=Concat("Positive number: ", item)'
GotoAction

- kind: SetVariable 
  id: start_label
  variable: Local.attempts 
  value: =Local.attempts + 1
- kind: SendActivity
  activity:
    text: =Concat("Attempt ", Local.attempts)
- kind: If
  condition: =And(Local.attempts < 3, Not(Local.success))
  then:
    - kind: GotoAction
      actionId: start_label


Properties:
Property Required Description
actionId Yes ID of the action to jump to

Sends a message to the user.
A text activity produces both a streaming update and a completed response, in addition to its 
activity notification. See Choose which response events to display to avoid displaying the same 
text more than once.

YAML

With an expression:

YAML

Properties:
Property Required Description
activity Yes The activity to send
activity.text Yes Message text (literal or expression)

Sends a templated text message to the user. Use SendMessage when you only need to send text 
and don't need the full activity object shape.

YAML

Output Actions
SendActivity

- kind: SendActivity 
  id: send_welcome
  displayName: Send welcome message 
  activity:
    text: "Welcome to our service!"

- kind: SendActivity
  activity:
    text: =Concat("Hello, ", Local.userName, "! How can I help you today?")

SendMessage


Properties:
Property Required Description
message Yes Message text to send. Use {Variable.Path} placeholders to include workflow state
values.

Invokes a Foundry agent.
Basic invocation:

YAML

With input and output configuration:

YAML

- kind: SendMessage
  id: show_repo_summary
  message: "Fetched repo: visibility={Local.RepoInfo.visibility}, description= 
{Local.RepoInfo.description}"

７ Note
The C# declarative workflow implementation supports SendMessage. Use SendActivity for 
Python workflows.
Agent Invocation Actions
InvokeAzureAgent

- kind: InvokeAzureAgent
  id: call_assistant
  displayName: Call assistant agent 
  agent:
    name: AssistantAgent
  conversationId: =System.ConversationId

- kind: InvokeAzureAgent
  id: call_analyst
  displayName: Call analyst agent 
  agent:
    name: AnalystAgent
  conversationId: =System.ConversationId
  input:
    messages: =Local.userMessage


With external loop (continues until condition is met):

YAML

Properties:
Property Required Description
agent.name Yes Name of the registered agent
conversationId No Conversation context identifier
input.messages No Messages to send to the agent
input.arguments No Additional arguments for the agent
input.externalLoop.when No Condition to continue agent loop
output.responseObject No Path to store agent response
output.messages No Path to store conversation messages
output.autoSend No Automatically send response to user

Invokes a function tool directly from the workflow without going through an AI agent.

YAML

    arguments:
      topic: =Local.topic 
  output:
    responseObject: Local.AnalystResult 
    messages: Local.AnalystMessages 
    autoSend: true

- kind: InvokeAzureAgent
  id: support_agent 
  agent:
    name: SupportAgent 
  input:
    externalLoop:
      when: =Not(Local.IsResolved)
  output:
    responseObject: Local.SupportResult

Tool and HTTP Actions
InvokeFunctionTool


Properties:
Property Required Description
functionName Yes Name of the function to invoke
conversationId No Conversation context identifier
requireApproval No Whether to require user approval before execution 
arguments No Arguments to pass to the function
output.result No Path to store function result
output.messages No Path to store function messages
output.autoSend No Automatically send result to user

C# Setup for InvokeFunctionTool:
Functions must be registered with the WorkflowRunner or handled via external input:

C#

Invokes a tool on an MCP (Model Context Protocol) server.

- kind: InvokeFunctionTool
  id: invoke_get_data
  displayName: Get data from function 
  functionName: GetUserData 
  conversationId: =System.ConversationId 
  requireApproval: true
  arguments:
    userId: =Local.userId 
  output:
    autoSend: true
    result: Local.UserData
    messages: Local.FunctionMessages

// Define functions that can be invoked 
AIFunction[] functions = [
    AIFunctionFactory.Create(myPlugin.GetUserData), 
    AIFunctionFactory.Create(myPlugin.ProcessOrder),
];
// Create workflow runner with functions
WorkflowRunner runner = new(functions) { UseJsonCheckpoints = true }; 
await runner.ExecuteAsync(workflowFactory.CreateWorkflow, input);
InvokeMcpTool


YAML

With connection name for hosted scenarios:

YAML

Properties:
Property Required Description
serverUrl Yes URL of the MCP server
serverLabel No Human-readable label for the server
toolName Yes Name of the tool to invoke
conversationId No Conversation context identifier
requireApproval No Whether to require user approval
arguments No Arguments to pass to the tool
headers No Custom HTTP headers for the request

- kind: InvokeMcpTool
  id: invoke_docs_search
  displayName: Search documentation
  serverUrl: https://learn.microsoft.com/api/mcp 
  serverLabel: microsoft_docs
  toolName: microsoft_docs_search
  conversationId: =System.ConversationId 
  requireApproval: false
  headers:
    X-Custom-Header: custom-value 
  arguments:
    query: =Local.SearchQuery 
  output:
    autoSend: true
    result: Local.SearchResults

- kind: InvokeMcpTool 
  id: invoke_hosted_mcp
  serverUrl: https://mcp.ai.azure.com
  toolName: my_tool
  # Connection name is used in hosted scenarios to connect to a ProjectConnectionId in 
Foundry.
  # Note: This feature is not fully supported yet.
  connection:
    name: my-foundry-connection
  output:
    result: Local.ToolResult


Property Required Description
connection.name No Named connection for hosted scenarios (connects to ProjectConnectionId in
Foundry; not fully supported yet)
output.result No Path to store tool result
output.messages No Path to store result messages
output.autoSend No Automatically send result to user

C# Setup for InvokeMcpTool:
Configure the McpToolHandler in your workflow factory:

C#
using Azure.Core;
using Azure.Identity;
using Microsoft.Agents.AI.Workflows.Declarative;
// Create MCP tool handler with authentication callback 
DefaultAzureCredential credential = new(); 
DefaultMcpToolHandler mcpToolHandler = new(
    httpClientProvider: async (serverUrl, cancellationToken) => 
    {
        if (serverUrl.StartsWith("https://mcp.ai.azure.com", 
StringComparison.OrdinalIgnoreCase))
        {
            // Acquire token for Azure MCP server
            AccessToken token = await credential.GetTokenAsync(
                new TokenRequestContext(["https://mcp.ai.azure.com/.default"]), 
                cancellationToken);
            HttpClient httpClient = new();
            httpClient.DefaultRequestHeaders.Authorization =
                new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", 
token.Token);
            return httpClient;
        }
        // Return null for servers that don't require authentication 
        return null;
    });
// Configure workflow factory with MCP handler
WorkflowFactory workflowFactory = new("workflow.yaml", foundryEndpoint)
{
    McpToolHandler = mcpToolHandler
};


Sends an HTTP request through the configured IHttpRequestHandler. Successful JSON responses 
are parsed before assignment; non-2xx responses fail the action.

YAML

Properties:
Property Required Description
url Yes Absolute request URL
method No HTTP method; defaults to GET
headers No Request headers
queryParameters No Query parameters appended to the URL
body No Request body; use kind: json, raw, or none
requestTimeoutInMilliseconds No Per-request timeout
conversationId No Adds a successful response body to the conversation
response No Path to store the parsed response body
responseHeaders No Path to store response headers

C# Setup for HttpRequestAction:
Set HttpRequestHandler when building the workflow. Use a custom handler when you need 
retries, or URL allowlisting.

C#

HttpRequestAction

- kind: HttpRequestAction
  id: fetch_repo_info
  method: GET
  url: "https://api.github.com/repos/Microsoft/agent-framework" 
  headers:
    Accept: application/vnd.github+json 
    User-Agent: agent-framework
  queryParameters: 
    per_page: 10
  response: Local.RepoInfo 
  responseHeaders: Local.RepoHeaders

DeclarativeWorkflowOptions options = new(agentProvider)
{


Asks the user a question and stores the response.
For direct workflow execution, handle the question's RequestInfoEvent. Its 
ExternalInputRequest.AgentResponse contains the prompt; the AgentResponse property is a
payload, not a separate AgentResponseEvent. Return an ExternalInputResponse through the 
request to resume the workflow. The autoSend setting below controls how the accepted answer is 
added to the conversation, not which response events are emitted.
The C# and Python SDKs use different field names for the question prompt. This example uses 
the smallest shared behavior: it asks for text and stores the answer in the workflow state.

YAML

Properties:
Property Required Description
prompt Yes Activity template to send as the question. Use kind: Message with a 
text list for message prompts.
property Yes Path to store the extracted response.
entity Yes Entity type used to parse and validate the response. Use
StringPrebuiltEntity for free-text answers.
alwaysPrompt No Forces the question to be asked even when the target property already

    HttpRequestHandler = new DefaultHttpRequestHandler(),
};
Workflow workflow = DeclarativeWorkflowBuilder.Build<string>("workflow.yaml", 
options);
Human-in-the-Loop Actions
Question

- kind: Question 
  id: ask_name
  displayName: Ask for user name 
  property: Local.userName 
  prompt:
    kind: Message 
    text:
      - "What is your name?" 
  entity:
    kind: StringPrebuiltEntity


Property Required Description
has a value.
skipQuestionMode No Controls whether to skip the prompt when the target property already
has a value. Supported values are AlwaysSkipIfVariableHasValue,
SkipOnFirstExecutionIfVariableHasValue, and AlwaysAsk.
repeatCount No Maximum number of invalid or unrecognized responses before storing
defaultValue.
defaultValue No Value to store when repeatCount is reached without a valid response.
defaultValueResponse No Message activity template to send when the default value is used.
invalidPrompt No Message activity template to send when response text doesn't match
the configured entity.
unrecognizedPrompt No Message activity template to send when the response doesn't contain
messages.
autoSend No Adds a valid answer to the workflow conversation and updates
System.LastMessage. Defaults to true.

Requests input from an external system or process.

YAML

Properties:
Property Required Description
prompt.text Yes Description of required input
variable Yes Path to store the input
default No Default value

RequestExternalInput

- kind: RequestExternalInput
  id: request_approval
  displayName: Request manager approval 
  prompt:
    text: "Please provide approval for this request." 
  variable: Local.approvalResult
  default: "pending"

Workflow Control Actions


Terminates the workflow execution.

YAML

Ends the current conversation.

YAML

Creates a new conversation context.

YAML

Properties:
Property Required Description
conversationId Yes Path to store the new conversation ID

Adds a message to a conversation thread.

YAML

EndWorkflow

- kind: EndWorkflow
  id: finish
  displayName: End workflow
EndConversation

- kind: EndConversation
  id: end_chat
  displayName: End conversation
CreateConversation

- kind: CreateConversation
  id: create_new_conv
  displayName: Create new conversation 
  conversationId: Local.NewConversationId

Conversation Actions (C# only)
AddConversationMessage


Properties:
Property Required Description
conversationId Yes Target conversation identifier
message Yes Message to add
message.role Yes Message role (system, user, assistant) 
message.content Yes Message content

Copies messages from one conversation to another.

YAML

Properties:
Property Required Description
sourceConversationId Yes Source conversation identifier
targetConversationId Yes Target conversation identifier
limit No Maximum number of messages to copy

Retrieves a specific message from a conversation.

YAML

- kind: AddConversationMessage
  id: add_system_message
  displayName: Add system context 
  conversationId: =System.ConversationId 
  message:
    role: system
    content: =Local.contextInfo

CopyConversationMessages

- kind: CopyConversationMessages
  id: copy_context
  displayName: Copy conversation context 
  sourceConversationId: =Local.SourceConversation 
  targetConversationId: =System.ConversationId 
  limit: 10

RetrieveConversationMessage


Properties:
Property Required Description
conversationId Yes Conversation identifier
messageId Yes Message identifier to retrieve
variable Yes Path to store the retrieved message

Retrieves multiple messages from a conversation.

YAML

Properties:
Property Required Description
conversationId Yes Conversation identifier
limit No Maximum messages to retrieve (default: 20)
newestFirst No Return in descending order 
after No Cursor for pagination
before No Cursor for pagination
variable Yes Path to store retrieved messages

- kind: RetrieveConversationMessage
  id: get_message
  displayName: Get specific message 
  conversationId: =System.ConversationId 
  messageId: =Local.targetMessageId 
  variable: Local.retrievedMessage

RetrieveConversationMessages

- kind: RetrieveConversationMessages
  id: get_history
  displayName: Get conversation history 
  conversationId: =System.ConversationId 
  limit: 20
  newestFirst: true
  variable: Local.conversationHistory

Actions Quick Reference


Action Category C# Python Description
SetVariable Variable ✅ ✅ Set a single variable
SetMultipleVariables Variable ✅ ✅ Set multiple variables
SetTextVariable Variable ✅ ✅ Set a text variable
ResetVariable Variable ✅ ✅ Clear a variable 
ClearAllVariables Variable ✅ ✅ Clear all variables
ParseValue Variable ✅ ✅ Parse/transform data
EditTableV2 Variable ✅ ✅ Modify table data
If Control Flow ✅ ✅ Conditional branching
ConditionGroup Control Flow ✅ ✅ Multi-branch switch
Foreach Control Flow ✅ ✅ Iterate over collection
BreakLoop Control Flow ✅ ✅ Exit current loop
ContinueLoop Control Flow ✅ ✅ Skip to next iteration
GotoAction Control Flow ✅ ✅ Jump to action by ID
SendActivity Output ✅ ✅ Send message to user
SendMessage Output ✅ ❌ Send a templated text message
InvokeAzureAgent Agent ✅ ✅ Call Azure AI agent
InvokeFunctionTool Tool ✅ ✅ Invoke function directly
InvokeMcpTool Tool ✅ ✅ Invoke MCP server tool 
HttpRequestAction HTTP ✅ ✅ Call HTTP endpoint
Question Human-in-the-Loop ✅ ✅ Ask user a question
RequestExternalInput Human-in-the-Loop ✅ ✅ Request external input
EndWorkflow Workflow Control ✅ ✅ Terminate workflow
EndConversation Workflow Control ✅ ✅ End conversation
CreateConversation Workflow Control ✅ ✅ Create new conversation
AddConversationMessage Conversation ✅ ❌ Add message to thread 
CopyConversationMessages Conversation ✅ ❌ Copy messages


Action Category C# Python Description
RetrieveConversationMessage Conversation ✅ ❌ Get single message
RetrieveConversationMessages Conversation ✅ ❌ Get multiple messages

Pass work through multiple agents in sequence.

YAML

Advanced Patterns
Multi-Agent Orchestration
Sequential Agent Pipeline

#
# Sequential agent pipeline for content creation
#
kind: Workflow 
trigger:
  kind: OnConversationStart 
  id: content_workflow 
  actions:
    # First agent: Research
    - kind: InvokeAzureAgent
      id: invoke_researcher
      displayName: Research phase 
      conversationId: =System.ConversationId 
      agent:
        name: ResearcherAgent
    # Second agent: Write draft 
    - kind: InvokeAzureAgent
      id: invoke_writer
      displayName: Writing phase 
      conversationId: =System.ConversationId 
      agent:
        name: WriterAgent
    # Third agent: Edit
    - kind: InvokeAzureAgent
      id: invoke_editor
      displayName: Editing phase 
      conversationId: =System.ConversationId 
      agent:
        name: EditorAgent


C# Setup:

C#

Route requests to different agents based on conditions.

YAML

using Azure.AI.Projects;
using Azure.AI.Projects.OpenAI; 
using Azure.Identity;
// Ensure agents exist in Foundry
AIProjectClient aiProjectClient = new(foundryEndpoint, new DefaultAzureCredential());
await aiProjectClient.CreateAgentAsync(
    agentName: "ResearcherAgent",
    agentDefinition: new DeclarativeAgentDefinition(modelName) 
    {
        Instructions = "You are a research specialist..."
    },
    agentDescription: "Research agent for content pipeline");
// Create and run workflow
WorkflowFactory workflowFactory = new("content-pipeline.yaml", foundryEndpoint); 
WorkflowRunner runner = new();
await runner.ExecuteAsync(workflowFactory.CreateWorkflow, "Create content about AI");
Conditional Agent Routing

#
# Route to specialized support agents based on category
#
kind: Workflow 
trigger:
  kind: OnConversationStart 
  id: support_router 
  actions:
    # Capture category from user input or set via another action 
    - kind: SetVariable
      id: set_category
      variable: Local.category
      value: =System.LastMessage.Text
    - kind: ConditionGroup
      id: route_request
      displayName: Route to appropriate agent 
      conditions:
        - condition: =Local.category = "billing"
          id: billing_route


Fetch data before calling an agent:

YAML

          actions:
            - kind: InvokeAzureAgent
              id: billing_agent
              agent:
                name: BillingAgent
              conversationId: =System.ConversationId
        - condition: =Local.category = "technical"
          id: technical_route
          actions:
            - kind: InvokeAzureAgent
              id: technical_agent
              agent:
                name: TechnicalAgent
              conversationId: =System.ConversationId
      elseActions:
        - kind: InvokeAzureAgent
          id: general_agent
          agent:
            name: GeneralAgent
          conversationId: =System.ConversationId
Tool Integration Patterns
Pre-fetching Data with InvokeFunctionTool

#
# Pre-fetch menu data before agent interaction
#
kind: Workflow 
trigger:
  kind: OnConversationStart 
  id: menu_workflow
  actions:
    # Pre-fetch today's specials 
    - kind: InvokeFunctionTool
      id: get_specials
      functionName: GetSpecials 
      requireApproval: true 
      output:
        autoSend: true
        result: Local.Specials
    # Agent uses pre-fetched data 
    - kind: InvokeAzureAgent
      id: menu_agent
      conversationId: =System.ConversationId 
      agent:


Call external server using MCP:

YAML

C# Declarative Workflow Samples - Explore complete working examples including:
StudentTeacher - Multi-agent conversation with iterative learning

        name: MenuAgent
      input:
        messages: '=UserMessage("Describe today''s specials: " & Local.Specials)'
