# Design

## Context

Implements the `LLMProvider` port frozen in `project-scaffold` (`stream(prompt) -> AsyncIterator[AnswerChunk]`). No macOS permission is needed; only network access and API keys.

## Goals / Non-Goals

**Goals:** one adapter covering every provider; streaming; vision when available; robust failure handling.

**Non-Goals:** prompt wording (owned by `assistant-flow`); tool calling or web search (future change); per-provider native SDKs.

## Decisions

### LiteLLM as the single adapter
`litellm.acompletion(model=..., messages=..., stream=True, api_base=...)` already speaks Anthropic, DeepSeek, OpenAI, Gemini, OpenRouter, Ollama and OpenAI-compatible servers, and reads the conventional env vars. Alternatives: hand-written adapters per vendor (more code, each SDK's streaming differs) or the OpenAI SDK pointed at compatible endpoints (Anthropic's compat layer drops features, no Gemini). Our `LLMProvider` port stays the boundary, so LiteLLM can be swapped later without touching callers. Secrets resolved by `config` (env → keychain) are passed explicitly as `api_key=`, so Keychain-stored keys work.

### Vision detection
`litellm.supports_vision(model)`; unknown models default to the `llm.vision` config override (`auto|on|off`, default `auto` → treat unknown as no vision). Images sent as base64 JPEG data URLs at max 1568 px long edge to keep tokens bounded.

### Cancellation
The consumer cancels the asyncio task; the adapter closes the LiteLLM stream in `finally`. Test with a fake HTTP server that streams slowly.

### Fallback and timeout
First-chunk timeout via `asyncio.wait_for` on the first `__anext__`; after the first chunk only a per-chunk idle timeout (`llm.idle_timeout_s`, default 30). Fallback only before the first chunk is shown, never mid-answer, so the user never sees two half-answers stitched together.

### Error mapping
Map LiteLLM exception classes (`AuthenticationError`, `RateLimitError`, `ContextWindowExceededError`, `APIConnectionError`, `Timeout`) to `LLMError(kind, message)`. Messages built from config, never from raw exception text (which can contain keys or headers).

## Risks / Trade-offs

- [LiteLLM is a large dependency and occasionally lags new model IDs] → pass-through of unknown model strings works; pin version in `uv.lock`.
- [LiteLLM telemetry/callbacks] → set `litellm.telemetry = False` and disable success callbacks at import.
- [Vision support table out of date] → `llm.vision = on|off` override.
