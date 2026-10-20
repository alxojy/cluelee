# Proposal

## Why

The user wants to plug in any model (Claude, DeepSeek, OpenAI, local Ollama, ...) without code changes. Answers must stream into the overlay as they are generated, because the user is waiting in a live conversation.

## What Changes

- Implement the `LLMProvider` port with one adapter backed by LiteLLM, which normalises 100+ providers behind the OpenAI chat format.
- Streaming text output, optional image input (screenshot) when the model supports vision, timeout, cancellation, and an ordered fallback model list.
- Map provider errors (auth, rate limit, context length, network) to typed errors with user-facing messages.
- `cluelee llm test` CLI command: sends a one-line prompt to the configured model and streams the reply.

## Capabilities

### New Capabilities
- `llm-provider`: model-agnostic, streaming answer generation from a prompt (text plus optional image).

### Modified Capabilities

## Impact

- New: `src/cluelee/llm/` (`litellm_provider.py`, `errors.py`, `capabilities.py`, `cli.py`, `doctor.py`), `tests/llm/`, `docs/llm.md`. `litellm` is pre-installed by `project-scaffold`.
- Depends on `project-scaffold`.
