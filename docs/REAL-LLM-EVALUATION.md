# Travel-Genie cross-framework real-LLM evaluation

## Status

No live model inference has been run for this provider configuration. Automated
tests use local fakes only. The existing deterministic framework POCs remain
separate and are not measurements of real-LLM quality or performance. The
machine-readable baseline is
[`backend/framework_evaluation/results/latest.json`](../backend/framework_evaluation/results/latest.json).

## Provider/framework integrations

All three adapters use their framework's OpenAI-compatible Chat Completions
integration, but their client configuration and response handling are not
identical.

| Framework | Adapter in harness | Provider compatibility |
| --- | --- | --- |
| Microsoft Agent Framework | `agent_framework.openai.OpenAIChatCompletionClient`, injected `AsyncOpenAI` client | Uses each provider's OpenAI-compatible base URL and exact configured model ID. |
| CrewAI | Native `crewai.LLM(provider="openai")` | Uses CrewAI's OpenAI-compatible provider route, explicit API key/base URL and disabled SDK retries. |
| AutoGen AgentChat | `autogen_ext.models.openai.OpenAIChatCompletionClient` with per-provider `ModelInfo` | Uses custom OpenAI-compatible endpoints; function-calling and structured-output capability flags are enabled only after preflight verification. |

Provider-level compatibility is documented separately from native API
support:

* **Groq:** the configured `openai/gpt-oss` model IDs are used exactly as
  selected. Model documentation lists function calling and structured outputs
  separately; the harness does not combine tool calls and structured output in
  one request. Published list prices are recorded for conservative estimates.
* **Gemini:** uses Google's OpenAI-compatible `/v1beta/openai/` endpoint, not
  the native Gemini SDK. The requested model documentation advertises function
  calling and structured output, but compatibility-layer features can differ
  from the native API and are not exercised as provider-side JSON enforcement
  in this harness.
* **Ollama:** uses its local OpenAI-compatible `/v1` endpoint. Preflight checks
  `llama3:latest` is already installed and reads the model's reported
  capabilities. It never downloads the model. If the local model does not
  report the required capabilities, evaluation is blocked.

The adapters prompt for the common JSON contract and validate output locally
with Pydantic. Attraction discovery is performed once by the controller using
the shared MCP server; each framework receives identical scenario input and
evidence. The framework model calls do not currently invoke MCP tools. A
provider's support for a feature does not imply the harness uses that feature.

Relevant official documentation:

* [Groq supported models](https://console.groq.com/docs/models)
* [Groq rate limits](https://console.groq.com/docs/rate-limits)
* [Gemini models](https://ai.google.dev/gemini-api/docs/models)
* [Gemini OpenAI compatibility](https://ai.google.dev/gemini-api/docs/openai)
* [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)
* [Ollama capabilities](https://docs.ollama.com/capabilities)
* [Ollama OpenAI compatibility](https://docs.ollama.com/openai)

## Authoritative model configuration

The single configuration source is
[`backend/framework_evaluation/config.yaml`](../backend/framework_evaluation/config.yaml).
Environment variables supply secrets and the local Ollama URL only; they
cannot override model IDs or order.

| Provider | Primary | Fallback order | Endpoint |
| --- | --- | --- | --- |
| Groq | `openai/gpt-oss-120b` | `openai/gpt-oss-20b` | `https://api.groq.com/openai/v1` |
| Gemini | `gemini-3.8-flash` | `gemini-3.6-flash`, `gemini-3.5-flash-lite` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| Ollama | `llama3:latest` | None | `OLLAMA_BASE_URL` (default `http://localhost:11434`) |

Secrets are read from `GROQ_API_KEY` and `GEMINI_API_KEY`; local Ollama does
not require a provider key. The root `.env.example` contains placeholders.
`.env` is ignored and was not overwritten. API keys are not included in logs,
worker output, or evaluation reports.

## Free-tier safeguards and account verification

Free-tier-only mode is a hard-coded harness policy. Cloud inference requires
both `GROQ_FREE_TIER_CONFIRMED=true` or `GEMINI_FREE_TIER_CONFIRMED=true` and
the explicit CLI option `--confirm-free-tier`. The attestation must only be
set after checking the provider console for free-only model access and billing
restrictions. The harness does not enable billing, upgrade accounts, or infer
free eligibility from a working API key.

Public Gemini documentation describes free-tier availability for the
configured models, but the project's access, limits and billing state are
account-specific and have not been checked here. Groq publishes per-token
prices for both configured models; the public model list does not prove that a
specific key is eligible for no-charge usage. The provider APIs used for
preflight do not expose enough account billing information to prove a cloud
account cannot incur a charge. For that reason, cloud runs remain blocked
until the account holder explicitly attests to verified free-only access.

Preflight's `--remote` mode sends a provider model-list metadata request (no
generation and no input/output tokens) to check authentication and model
access. It does not verify billing tier. Ollama preflight makes local metadata
requests only. No provider preflight or inference request was made while
implementing this change.

## Budgets, fallback, and resumability

* Default provider is Ollama; cloud providers are never selected implicitly.
* A run uses at most five scenarios for each framework-provider configuration.
* Live requests are sequential (`max_parallel_live_requests: 1`).
* Dry-run prints expected primary and maximum fallback/retry request counts
  without contacting a provider.
* `--all-enabled` explicitly opts into all enabled providers; it is not the
  default and should be preceded by a dry-run.
* Transient timeouts and 5xx errors get at most two attempts per model total.
  `Retry-After` is honored up to the configured cap. Models with a permanent
  unavailable-model response may advance to the next configured model.
* An HTTP 429 immediately stops the provider: no retry, fallback cycle, or
  further scenario calls. Remaining-quota and `Retry-After` headers are
  recorded when available. Rate limits vary by account and can share quota
  among fallback models.
* Invalid credentials, malformed requests, unsupported APIs, and empty or
  schema-invalid output are not retried or treated as successful results.
* Completed case results are persisted in SQLite and the JSON report. Cached
  failures are not repeated unless explicitly requested with `--retry-failed`.
  An interrupted attempt with unknown outcome blocks automatic repetition;
  `--retry-unknown-outcome` requires acknowledgement of possible duplicate
  usage.
* The configured three-request-per-model preflight/smoke ceiling is not
  exceeded: metadata preflight uses zero inference requests and no generative
  capability probes are performed.

Provider quotas are account/tier-specific. The harness records provider limit
headers when it can access them on preflight and error responses. Successful
framework SDK responses do not consistently expose raw HTTP headers, so
remaining quota can be `null` even when the provider has internal quota
information. Check each provider console for current RPM, RPD, TPM, and TPD
limits.

## Dataset, metrics, and HITL

The shared ten-scenario fixture covers city planning, strict budget, differing
traveller interests, limited duration, opening-hour conflicts, insufficient
attraction data, ambiguity, contradictory constraints, MCP failure, and
malformed output. Malformed-output and MCP-failure injection cases are
deterministic and are not reported as live model behavior.

Per-run reports include task completion, Pydantic schema validity, attraction
grounding, unsupported claims, budget and schedule feasibility, MCP calls,
agent/request attempts, token usage when provided by the framework, latency,
model selected, fallback history, available rate-limit headers, and estimated
cost. Cost is `null` when token usage or rates are unavailable. Groq's
configured rates are published list-price estimates, not an invoice amount;
Gemini pricing is unconfigured; local Ollama's non-API compute cost is not
estimated. No subjective scores are used.

The machine-readable report groups results by provider. Compare frameworks
only within the same provider/model and scenario; compare providers only while
holding the framework and scenario constant. Results across the full
framework-provider matrix are not a single ranking, and no composite ranking
is calculated.

Schema-valid proposals are persisted before the review boundary. Review
decisions bind workflow ID, itinerary version, and content hash; stale,
duplicate, rejected, or tampered decisions are rejected. The final itinerary
is the approved revision. Restart recovery is tested at the committed review
boundary only, not during model execution or MCP discovery.

## Results and limitations

| Evidence class | Result | Interpretation |
| --- | --- | --- |
| Deterministic framework POCs | Previously observed: Microsoft Agent Framework 6 passed (1 experimental warning); CrewAI 9 passed (39 deprecation warnings); AutoGen 10 passed; shared backend 28 passed | Separate deterministic suites; not live model results or a controlled framework ranking. |
| Current regression run | Harness 33 passed, 0 warnings; shared backend 28 passed, 0 warnings; Microsoft Agent Framework 6 passed, 1 experimental warning; CrewAI 9 passed, 39 deprecation warnings; AutoGen 10 passed, 0 warnings | All five test groups passed; provider adapter calls used local fakes only. |
| Real LLM | Not run | No live quality, latency, usage, cost, provider access, account tier, or model capability measurements have been recorded. |
| Mocked provider | Local fake Chat Completions server used by adapter smoke tests | Confirms adapter invocation shape only; not provider behavior or billing. |

`pip check` reported no broken requirements in the backend environment, all
three POC environments, or all three isolated evaluation adapter environments.

The latest run report is
[`backend/framework_evaluation/results/latest.json`](../backend/framework_evaluation/results/latest.json).
It must continue to label unexecuted live work as `not_run`. Do not rank the
frameworks by raw latency or test count; the POCs have different workloads.

## Reproducible PowerShell commands

From `D:\Travel-Genie\backend`:

```powershell
& ".venv\Scripts\python.exe" -m framework_evaluation preflight --provider ollama --remote
& ".venv\Scripts\python.exe" -m framework_evaluation preflight --provider gemini --remote
& ".venv\Scripts\python.exe" -m framework_evaluation preflight --provider groq --remote
& ".venv\Scripts\python.exe" -m framework_evaluation run --dry-run --provider ollama --scenario ordinary_city_trip
& ".venv\Scripts\python.exe" -m framework_evaluation run --live --provider ollama --framework autogen --scenario ordinary_city_trip
```

Only after verifying free-only account access, set the corresponding
confirmation flag in the process environment or untracked `.env`, then invoke
one cloud provider explicitly:

```powershell
$env:GEMINI_FREE_TIER_CONFIRMED = "true"
& ".venv\Scripts\python.exe" -m framework_evaluation run --live --provider gemini --confirm-free-tier --framework autogen --scenario ordinary_city_trip
```

Groq uses the same command with `GROQ_FREE_TIER_CONFIRMED` and `--provider
groq`. The initial evaluation is capped at five scenarios per
framework-provider configuration. Do not execute all enabled providers unless
you have reviewed `run --dry-run --all-enabled`. After confirming both cloud
accounts are free-tier-only, explicitly opt in with:

```powershell
$env:GROQ_FREE_TIER_CONFIRMED = "true"
$env:GEMINI_FREE_TIER_CONFIRMED = "true"
& ".venv\Scripts\python.exe" -m framework_evaluation run --live --all-enabled --confirm-free-tier
```
