# Choosing a model

Cluelee talks to any model through LiteLLM. Set `llm.model` to `<provider>/<model-id>`; no code
changes are needed. API keys never go in the config file: export the provider's variable
(e.g. `ANTHROPIC_API_KEY`), put it under `[keys]` in a git-ignored `secrets.ini` in the repo
(`cp secrets.example.ini secrets.ini && chmod 600 secrets.ini`; other worktrees can point at it with
`CLUELEE_SECRETS_FILE`), or run `cluelee secrets set <provider>` to store it in the Keychain.
That is also the lookup order.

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
model = "gemini/gemini-3.8-flash"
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

## Field notes (tested October 2026)

Measured with `cluelee llm test` and live runs. Providers change quickly, so check again with
`cluelee llm models --provider P` before relying on any of this.

| Provider | Finding |
|---|---|
| Groq | Fastest: about 1 to 1.5 s to first token (`groq/qwen/qwen3.8-27b`, `groq/openai/gpt-oss-120b`). With an image attached, qwen hit the 15 s first-token timeout, so `screen.prefer_text_for` defaults to `["groq"]` (OCR text instead). The free tier returns 429 (`rate_limit`) after a few quick requests. |
| Gemini | `gemini-2.5-flash` returns 404 for new keys ("no longer available to new users"), so use `gemini-3.8-flash`. It takes 5 to 8 s to the first token, and up to a minute with thinking on. It often returns 503 (`unavailable`), so keep it as a fallback rather than the main model. |
| OpenAI | A valid key on an account with no credits fails with `billing` ("You have no credits remaining"). |

A setup that worked well for interviews:

```toml
[llm]
model = "groq/qwen/qwen3.8-27b"
fallback_models = ["groq/openai/gpt-oss-120b", "gemini/gemini-3.8-flash"]

[answer]
profile = "interview"
# optional: answers you can say out loud
# instructions = "Reply in a natural spoken style: 3-4 short sentences, then one real-world example. No code unless asked."
```

