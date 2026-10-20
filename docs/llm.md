# Choosing a model

Cluelee talks to any model through LiteLLM. Set `llm.model` to `<provider>/<model-id>`; no code
changes are needed. API keys never go in the config file: export the provider's variable
(e.g. `ANTHROPIC_API_KEY`) or run `cluelee secrets set <provider>` to store it in the Keychain.

Check your setup with `cluelee llm test` (add `--model M` to try another model, `--image PATH`
to send a screenshot).

## Claude

```toml
[llm]
model = "anthropic/claude-sonnet-5-5"
```

## DeepSeek (text only; screenshots are dropped with a warning)

```toml
[llm]
model = "deepseek/deepseek-chat"
```

## OpenAI

```toml
[llm]
model = "openai/gpt-4o"
```

## Google Gemini

```toml
[llm]
model = "gemini/gemini-2.0-flash"
```

## OpenRouter

```toml
[llm]
model = "openrouter/anthropic/claude-sonnet-5-5"
```

## Ollama (local, no key)

```toml
[llm]
model = "ollama/llama3.2"
api_base = "http://localhost:11434"
```

## OpenAI-compatible server

```toml
[llm]
model = "openai/my-model"
api_base = "http://localhost:8000/v1"
```

## Timeouts, fallback and vision

```toml
[llm]
model = "anthropic/claude-sonnet-5-5"
fallback_models = ["deepseek/deepseek-chat"]  # tried in order if no first token arrives
first_token_timeout_s = 15
idle_timeout_s = 30
vision = "auto"                               # auto | on | off, for models LiteLLM doesn't know
```

Fallback happens only before the first token is shown, never mid-answer.
Errors are reported as `auth`, `rate_limit`, `context_too_long`, `network`, `timeout` or `other`.

## Listing models and errors

`cluelee llm models [--provider P]` lists the chat models your key can use (openai, groq,
deepseek, openrouter, gemini). Error kinds from `cluelee llm test`: `model_not_found` (check
the id with `llm models`), `unavailable` (provider overloaded; set `llm.fallback_models`) and
`billing` (add credits at the provider).

## Reasoning effort

`llm.reasoning_effort` (`default`, `none`, `low`, `medium`, `high`) is passed to the model when
not `default`. If the model does not support it, the request is retried once without it and a
warning is logged.
