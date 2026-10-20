# Cluelee

A macOS clone of [Cluely](https://cluely.com): it listens to your meeting audio, keeps a live transcript, and on a hotkey (the brightness keys by default) asks an LLM for an answer shown in an overlay that screen sharing and recording cannot see. Python 3.12 + PyObjC; Apple Silicon, macOS 14+.

## Setup

```sh
uv sync
uv run cluelee --help
make verify      # ruff, mypy --strict, pytest (headless, no keys or permissions)
```

## Configuration

Settings resolve from defaults, then `~/.config/cluelee/config.toml` (or `--config <path>`), then `CLUELEE_*` env vars (`CLUELEE_LLM__MODEL=...`). See [`config.example.toml`](config.example.toml). `uv run cluelee config show` prints the effective settings with keys redacted.

API keys never go in the config file. Use, in order of precedence: the provider's env var (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`, ...), a git-ignored `secrets.ini` in the repo (`cp secrets.example.ini secrets.ini && chmod 600 secrets.ini`, then fill in `[keys]`), or `uv run cluelee secrets set <provider>` (macOS Keychain).

Pick the model with one string, `llm.model = "<provider>/<model-id>"`:

| Provider | Config |
|---|---|
| Claude | `model = "anthropic/claude-sonnet-5-5"` |
| DeepSeek | `model = "deepseek/deepseek-chat"` |
| OpenAI | `model = "openai/gpt-4o"` |
| Ollama (local, no key) | `model = "ollama/llama3.3"` and `api_base = "http://localhost:11434"` |

## Architecture

Every hardware/OS boundary is a port in `src/cluelee/core/ports.py` with a fake in `core/fakes.py`:

```
AudioSource -> Transcriber -> Transcript --+
ScreenCapturer ----------------------------+--> LLMProvider -> Overlay
TriggerSource (hotkeys) --------------------^
```

Feature docs: [llm](docs/llm.md), [transcription](docs/transcription.md), [hotkeys](docs/hotkeys.md), [overlay](docs/overlay.md), [screen](docs/screen.md).

## Live checks

Checks that need real hardware, permissions or API keys run with `CLUELEE_LIVE=1 uv run pytest -m live`; see [`.claude/skills/macos-live-check/SKILL.md`](.claude/skills/macos-live-check/SKILL.md).
