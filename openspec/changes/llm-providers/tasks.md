# Tasks

## 1. Adapter

- [x] 1.1 Disable LiteLLM telemetry and callbacks on import of `cluelee.llm`; verify a test asserting `litellm.telemetry is False`
- [x] 1.2 Implement `llm/litellm_provider.py` mapping `Prompt` (system, user text, optional `ScreenImage`) to chat messages and streaming `AnswerChunk`s; verify unit tests with a mocked `acompletion` stream, including `api_base` pass-through
- [x] 1.3 Implement vision gating in `llm/capabilities.py` (`supports_vision` + `llm.vision` override, image resize to 1568 px JPEG); verify tests for vision model, text-only model warning, and override

## 2. Robustness

- [x] 2.1 Implement first-token timeout, idle timeout and `fallback_models` (fallback only before first chunk); verify tests with a fake slow stream
- [x] 2.2 Implement cancellation closing the underlying stream within 500 ms; verify a test against a local aiohttp server streaming SSE slowly
- [x] 2.3 Implement `llm/errors.py` mapping to `auth|rate_limit|context_too_long|network|timeout|other`; verify one test per kind and a test that no message contains the configured key

## 3. CLI and docs

- [x] 3.1 Add `llm/cli.py` with `cluelee llm test [--model M] [--image PATH]` streaming the reply to stdout; verify a CLI test using the fake provider
- [x] 3.2 Write `docs/llm.md` ("Choosing a model") with config snippets for Claude, DeepSeek, OpenAI, Gemini, OpenRouter, Ollama; verify snippets parse with the config loader in a test

## 4. E2E verification

- [x] 4.1 `make verify` passes; paste tail into PR
- [ ] 4.2 Live (needs keys; run `orca orchestration check` first): `CLUELEE_LLM__MODEL=anthropic/claude-sonnet-5-5 uv run cluelee llm test` and `CLUELEE_LLM__MODEL=deepseek/deepseek-chat uv run cluelee llm test --image tests/fixtures/code_screenshot.png`; paste both outputs (the second must show the "screenshot ignored" warning). If a key is missing, say so in the PR instead of skipping silently
