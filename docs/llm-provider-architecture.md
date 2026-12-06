# Unified LLM Provider Architecture (Milestone 5.4.1)

## 1. Overview
`backend/app/llm/` defines a provider-independent LLM abstraction (`LLMProvider`, `LLMRequest`, `LLMResponse`, `LLMProviderRegistry`, and normalized `LLMProviderError` subclasses) for future **Google Gemini**, **Groq**, and **Ollama** adapters (deferred to Milestone 5.4.2).

## 2. Contracts & Error Hierarchy
- **`LLMProvider` Protocol:** `generate(request)`, `generate_structured(request, schema)`, and `health_check()`.
- **Normalized Exceptions:** `ProviderAuthenticationError`, `ProviderRateLimitError`, `ProviderTimeoutError`, `ProviderUnavailableError`, `ProviderResponseError`, `ProviderConfigurationError`.

## 3. Registry & Configuration
- `LLMProviderRegistry` registers lazy factory callables so no live clients are constructed at module import.
- Settings in `backend/app/core/config.py`: `LLM_PROVIDER` (default `"mock"`), `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `LLM_TEMPERATURE`, `LLM_MAX_OUTPUT_TOKENS`, and `OLLAMA_BASE_URL` (default `http://localhost:11434`).

## 4. AutoGen 0.7.5 Adapter Boundary (Milestone 7.2)
- `LLMProviderChatCompletionClient` in `backend/app/llm/autogen_adapter.py` bridges any `LLMProvider` (`mock`, `gemini`, `groq`, `ollama`) into AutoGen 0.7.5's `ChatCompletionClient` interface (`create`, `create_stream`, `count_tokens`, `remaining_tokens`, `capabilities`, `model_info`).
- In `backend/app/agents/specialists.py`, `run_bounded_specialist()` uses `_default_client()` when no `client_factory` is injected:
  - When `settings.llm_provider == "mock"`, `_default_client()` returns `_grounded_client()` (`ReplayChatCompletionClient`) so deterministic offline tests remain unchanged.
  - When `settings.llm_provider` is `"gemini"`, `"groq"`, or `"ollama"`, `_default_client()` resolves the provider from `default_registry` and wraps it in `LLMProviderChatCompletionClient` without silent mock fallback on failure.

## 5. Google Gemini Adapter (Milestone 5.4.2)
- Implemented in `backend/app/llm/gemini.py` (`GeminiLLMProvider`) using `httpx` (`0.28.1`) against `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` with `x-goog-api-key` header.
- Supports `generate()`, `generate_structured()` (`responseMimeType: "application/json"` + Pydantic validation), `health_check()`, bounded retries on `429`/5xx/timeouts, and normalized error mapping.
- Configure via `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, and `LLM_MODEL` (default `gemini-2.5-flash`).

## 6. Groq Adapter (Milestone 5.4.3)
- Implemented in `backend/app/llm/groq.py` (`GroqLLMProvider`) using `httpx` against `https://api.groq.com/openai/v1/chat/completions` with `Authorization: Bearer <GROQ_API_KEY>`.
- Supports `generate()`, `generate_structured()` (`response_format={"type": "json_object"}` + Pydantic validation), `health_check()`, bounded retries on `429`/5xx/timeouts, and normalized error mapping.
- Configure via `LLM_PROVIDER=groq`, `GROQ_API_KEY`, and `LLM_MODEL` (default `llama-3.3-70b-versatile`).

## 7. Ollama Adapter (Milestone 5.4.4)

- Implemented in `backend/app/llm/ollama.py` (`OllamaLLMProvider`) using `httpx` against Ollama's **native** `/api/chat` endpoint (default base URL `http://localhost:11434`, configurable via `OLLAMA_BASE_URL`).
- Supports `generate()`, `generate_structured()` (native `format: "json"` + Pydantic validation), `health_check()`, and the richer `check_health() -> OllamaHealth` result (`service_available`, `model_available`).
- No API key is required for a normal local Ollama installation.
- Maps errors into the unified hierarchy: connection refused/service unavailable → `ProviderUnavailableError`; request timeout → `ProviderTimeoutError`; HTTP 429 → `ProviderRateLimitError`; HTTP 5xx → `ProviderUnavailableError`; malformed JSON / invalid request / missing model → `ProviderResponseError`; missing service/model details degrade to `health_check() == False`.
- Bounded retries only for transient failures (timeout, connection error, 429, 5xx); invalid requests and missing models are not retried.
- Token usage is normalized from Ollama's `usage` object (`prompt_eval_count`/`completion_eval_count`/`total_eval_count`, with `prompt_tokens`/`completion_tokens`/`total_tokens` fallbacks); missing usage yields `usage=None` without fabrication.
- Health checks use the native `/api/tags` endpoint; a reachable server with a missing configured model reports `model_available == False`.
- No automatic model downloads occur during provider initialization or health checks.
- Registered in `default_registry` under `"ollama"` via lazy factory; mock remains the offline default.

## 8. Verification

- `backend/tests/test_ollama_provider.py` (Milestone 5.4.4): 19 mocked-HTTP tests using `httpx.MockTransport`, no live Ollama requests.
- `backend/tests/test_gemini_provider.py`, `backend/tests/test_groq_provider.py`, and `backend/tests/test_llm_provider.py`: all passing alongside the Ollama suite (34 provider-related tests total).
- `backend/tests/test_ollama_and_autogen_adapter.py` (Milestone 7.2): offline mocked tests covering `OllamaLLMProvider`, `LLMProviderChatCompletionClient` with AutoGen `AssistantAgent`, provider switching (`mock`, `gemini`, `groq`, `ollama`), and error propagation without silent mock fallback.
