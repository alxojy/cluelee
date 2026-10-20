# Spec Delta

## Purpose

Defines how the user configures Cluelee — which model and transcription engine to use, hotkeys, overlay and privacy options — and how secrets and invalid settings are handled.

## ADDED Requirements

### Requirement: Layered configuration sources
The system SHALL resolve each setting from, in increasing precedence: built-in defaults, the TOML file at `~/.config/cluelee/config.toml` (overridable with `--config <path>`), then `CLUELEE_*` environment variables.

#### Scenario: No config file
- **WHEN** the app starts and no config file exists
- **THEN** it runs with built-in defaults and logs the path it looked for

#### Scenario: Env var overrides file
- **WHEN** the file sets `llm.model = "anthropic/claude-sonnet-5-5"` and `CLUELEE_LLM__MODEL=deepseek/deepseek-chat` is set
- **THEN** the effective model is `deepseek/deepseek-chat`

### Requirement: Model selected by a provider-qualified string
The system SHALL select the answering model solely from the `llm.model` setting in `<provider>/<model-id>` form, with optional `llm.api_base` for self-hosted or OpenAI-compatible endpoints. No code change SHALL be needed to switch providers.

#### Scenario: Switching provider
- **WHEN** the user changes `llm.model` from `anthropic/claude-sonnet-5-5` to `deepseek/deepseek-chat` and restarts
- **THEN** answers come from DeepSeek with no other change

#### Scenario: Local model
- **WHEN** `llm.model = "ollama/llama3.3"` and `llm.api_base = "http://localhost:11434"`
- **THEN** requests go to the local endpoint and no API key is required

### Requirement: Secrets are never stored in the config file
The system SHALL read provider API keys only from, in order: environment variables (the provider's conventional name, e.g. `GEMINI_API_KEY`), a git-ignored `secrets.ini` (`[keys]` section), or the macOS Keychain service `cluelee`. It SHALL never print a key in logs or `config show` output.

#### Scenario: Key in config file rejected
- **WHEN** the config file contains a field named `api_key`
- **THEN** startup fails with a message telling the user to use an env var or `cluelee secrets set <provider>` instead

#### Scenario: Key from secrets.ini
- **WHEN** `secrets.ini` contains `gemini = <key>` under `[keys]`, no `GEMINI_API_KEY` is set, and `llm.model = "gemini/gemini-2.5-flash"`
- **THEN** requests use that key and `config show` reports it as `set (file)`

#### Scenario: Redacted display
- **WHEN** the user runs `cluelee config show`
- **THEN** effective settings are printed with each key shown only as `set (env)`, `set (file)`, `set (keychain)` or `missing`

### Requirement: Invalid configuration fails fast with a precise message
The system SHALL validate the full configuration at startup and, on error, exit non-zero naming the offending key, the bad value and the accepted values, before any OS permission prompt or network call.

#### Scenario: Unknown transcription engine
- **WHEN** `transcription.engine = "foo"`
- **THEN** startup exits with an error naming `transcription.engine`, `foo`, and the list of supported engines

### Requirement: Privacy-preserving defaults
The system SHALL by default keep audio, transcripts and screenshots in memory only. Persisting transcripts or answers to disk SHALL require `privacy.save_sessions = true`.

#### Scenario: Default run leaves no artifacts
- **WHEN** a session runs with default config and then exits
- **THEN** no audio, transcript or screenshot files exist under the Cluelee data directory
