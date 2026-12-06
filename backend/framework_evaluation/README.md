# Framework evaluation harness

This isolated harness evaluates the existing Microsoft Agent Framework,
CrewAI, and AutoGen adapters against one selected provider at a time. It does
not change the deterministic POCs or their virtual environments. Provider
settings live in [`config.yaml`](config.yaml); secrets remain in the repository
root `.env` or the process environment.

## Provider and model order

| Provider | Primary model | Ordered fallbacks | Notes |
| --- | --- | --- | --- |
| Groq | `openai/gpt-oss-120b` | `openai/gpt-oss-20b` | OpenAI-compatible Chat Completions endpoint. Published unit prices are recorded as conservative list-price estimates, not actual invoice amounts. |
| Gemini | `gemini-3.8-flash` | `gemini-3.6-flash`, `gemini-3.5-flash-lite` | Uses Google's OpenAI-compatible endpoint; not every native Gemini API feature is necessarily available through that compatibility layer. |
| Ollama | `llama3:latest` | None | The default provider. Uses `OLLAMA_BASE_URL` locally and never downloads a model. Installed-model capabilities are checked through Ollama metadata. |

Model IDs and order are fixed in the YAML configuration; environment variables
cannot silently replace them. The three framework adapters use their distinct
native OpenAI-compatible clients. MCP attraction discovery happens in the
controller and the same evidence is passed to each adapter; the framework
calls do not currently invoke MCP tools themselves. Model output is validated
against the shared Pydantic schema after generation. Provider capability
metadata does not imply that tool calls and structured output are combined in
one request.

## Free-tier safeguards

Cloud evaluation is blocked unless both the selected provider's
`*_FREE_TIER_CONFIRMED=true` environment setting and the CLI
`--confirm-free-tier` option are present. Set that value only after verifying
in the provider account that the selected models and usage are covered by a
free tier and that the account cannot bill beyond it. This is an explicit
account-holder attestation; the provider APIs do not expose enough account
billing information for this harness to prove the account cannot incur a
charge.

The public Gemini model documentation describes free-tier availability, but
project access and quotas are account-specific. Groq publishes per-token prices
for the configured models; free-tier eligibility for a particular account
cannot be inferred from model availability. Until account eligibility is
verified, keep the confirmation variables false. The harness never changes
billing settings and does not make live model calls during tests or setup.

## Setup (Windows PowerShell)

The project already has a root `.env`; do not replace it if it contains
credentials. For a new checkout, copy the safe template only when `.env` is
absent:

```powershell
Set-Location D:\Travel-Genie
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Add credentials locally, without printing them:

```text
GROQ_API_KEY=...
GEMINI_API_KEY=...
OLLAMA_BASE_URL=http://localhost:11434
GROQ_FREE_TIER_CONFIRMED=false
GEMINI_FREE_TIER_CONFIRMED=false
```

The confirmation flags should remain `false` until free-tier-only access is
verified in the respective provider consoles. `.env` is Git-ignored. The
controller uses the existing backend Python 3.12 environment; the three
framework adapters remain in their isolated `.venvs`:

```powershell
Set-Location D:\Travel-Genie\backend
& ".venv\Scripts\python.exe" -m pytest "framework_evaluation\tests" -q
```

## Provider preflight

Preflight does not run the travel evaluation. Without `--remote`, it only
reports local configuration. `--remote` performs a metadata/model-list request
for a cloud provider (no model generation or input/output tokens), or checks
Ollama `/api/tags` and `/api/show` locally. It never pulls a model. The report
does not contain credentials or full endpoint URLs:

```powershell
Set-Location D:\Travel-Genie\backend
& ".venv\Scripts\python.exe" -m framework_evaluation preflight --provider ollama --remote
& ".venv\Scripts\python.exe" -m framework_evaluation preflight --provider gemini --remote
& ".venv\Scripts\python.exe" -m framework_evaluation preflight --provider groq --remote
```

Cloud model-list access does not prove a free-tier billing state. Check
`free_tier_attested`, every configured model's `model_access`, and required
capabilities in the JSON report. Provider APIs do not consistently publish
RPM/RPD/TPM/TPD quotas through model-list responses; the harness records safe
rate-limit headers when present, while current account limits must be checked
in the provider console. A live run repeats metadata preflight for only the
selected provider before any inference; this uses no model-generation tokens.

The model capability registry is based on the official provider model
documentation. Ollama capabilities are read from the installed model. An
unknown or unsupported required capability blocks evaluation. No capability
generation probes are sent; preflight reports `inference_requests: 0`.

## Dry-run and request limits

The default provider is local Ollama. With no provider selected, a run never
automatically selects Gemini or Groq. Default scenarios are the first five
live-eligible cases in the shared dataset. Each provider/framework pair is
limited to five scenarios, requests run sequentially, and completed case
results are persisted in SQLite and the JSON report after each case. A cached
failed result is not repeated unless explicitly requested with
`--retry-failed`. An interrupted request with an unknown outcome is not
repeated unless explicitly acknowledged with `--retry-unknown-outcome`.

Run a dry-run first; it does not contact providers:

```powershell
Set-Location D:\Travel-Genie\backend
& ".venv\Scripts\python.exe" -m framework_evaluation run --dry-run --provider ollama --scenario ordinary_city_trip
```

Run one local provider/framework/scenario independently:

```powershell
& ".venv\Scripts\python.exe" -m framework_evaluation run --live --provider ollama --framework autogen --scenario ordinary_city_trip
```

Cloud calls require a manual free-tier attestation. Only set these variables
after verifying account billing restrictions; the examples do not enable paid
billing:

```powershell
$env:GEMINI_FREE_TIER_CONFIRMED = "true"
& ".venv\Scripts\python.exe" -m framework_evaluation run --live --provider gemini --confirm-free-tier --framework autogen --scenario ordinary_city_trip
```

Groq uses the same guarded pattern with `GROQ_FREE_TIER_CONFIRMED` and
`--provider groq`. `--all-enabled` is an explicit opt-in and is never the
default; inspect its dry-run before using it:

```powershell
& ".venv\Scripts\python.exe" -m framework_evaluation run --dry-run --all-enabled
```

After confirming both cloud accounts are restricted to free-tier use, set
both confirmation flags and explicitly opt in to all enabled providers:

```powershell
$env:GROQ_FREE_TIER_CONFIRMED = "true"
$env:GEMINI_FREE_TIER_CONFIRMED = "true"
& ".venv\Scripts\python.exe" -m framework_evaluation run --live --all-enabled --confirm-free-tier
```

This command can evaluate up to five scenarios for each of the nine
framework-provider configurations; it is not run automatically.

The initial evaluation cap is five scenarios per framework-provider
configuration. The configured maximum is two attempts per model for
transient failures, including the first attempt. On HTTP 429 the current
provider stops immediately: there is no retry and no fallback cycling, even
when another model is configured. This avoids assuming fallbacks have an
independent quota. For timeouts and temporary 5xx failures, retries are
bounded and honor `Retry-After` up to the configured cap; an unavailable model
may advance once to the next configured model. Invalid credentials, malformed
requests, and invalid/empty model output do not trigger fallbacks. No
consequential action is automatically retried. Use `--retry-failed` only after
reviewing the stored failure and confirming a new request is appropriate.

The durable attempt ledger is
`framework_evaluation\.runtime\evaluation.sqlite3`; the latest structured
report is `framework_evaluation\results\latest.json`. Results record requested
model order, the actual model used, fallback reasons, request counts,
available usage/latency, rate-limit headers, and cost estimate basis.
Groq's estimate uses published list prices and is not an invoice amount;
Gemini prices are left unset, and local Ollama has no API token cost estimate.

## HITL review

Schema-valid proposals are persisted before review in
`framework_evaluation\.runtime\reviews.sqlite3`. The review result binds the
decision to workflow ID, itinerary version, and content hash. Use the exact
values from the result:

```powershell
& ".venv\Scripts\python.exe" -m framework_evaluation review `
  --workflow-id "<workflow-id>" `
  --version 1 `
  --content-hash "<content-hash>" `
  --decision approve
```

`--decision reject` rejects a proposal. `--decision modify` requires a complete
`ModelProposal` JSON revision and creates a new review version. No approval is
automatic. Restart recovery is tested at the committed review boundary; this
does not claim recovery during model execution.

See [`docs/REAL-LLM-EVALUATION.md`](../../docs/REAL-LLM-EVALUATION.md) for
provider compatibility, limitations, and the current evidence/results
distinctions.
