# Cluelee

A macOS clone of [Cluely](https://cluely.com): it listens to your meeting audio, keeps a live transcript, and on a hotkey (the brightness keys by default) asks an LLM for an answer shown in an overlay that screen sharing and recording cannot see. Python 3.12 + PyObjC; Apple Silicon, macOS 14+.

## Quickstart

```sh
uv sync
cp secrets.example.ini secrets.ini && chmod 600 secrets.ini   # add your LLM key under [keys]
uv run cluelee transcribe prefetch    # download the speech model once
uv run cluelee doctor                 # permissions, LLM round trip, speech engine, brightness keys
uv run cluelee run                    # terminal mode; Ctrl-C or ⌘⇧Q quits
```

Or build a double-clickable app, so permissions are granted to **Cluelee** instead of your terminal:

```sh
make app                              # dist/Cluelee.app, ad-hoc signed, no Dock icon
open dist/Cluelee.app
```

On first launch a small setup window walks through the permissions it needs, one at a time, and opens the matching System Settings pane:

| Permission | Why | Needed when |
|---|---|---|
| Microphone | your side of the transcript | `audio.mic_enabled` |
| Screen Recording | other participants' audio, screen context | `audio.system_enabled` or `screen.mode != "off"` (macOS applies it after a relaunch; the window has a **Relaunch** button) |
| Accessibility | the brightness-key / shortcut event tap | always |

Ad-hoc signed bundles lose their permission grants whenever the signature changes (every rebuild); grant them again after `make app`. Set `app.launch_at_login = true` to start Cluelee at login (works from the app bundle).

Development: `make verify` runs ruff, mypy --strict and pytest (headless, no keys or permissions).

## Usage

- **Brightness-up** (or `⌘↩`): answer. `Thinking…` shows at once, then the answer streams into the overlay. Pressing again interrupts and restarts with fresh context; follow-ups include the last `answer.history_turns` answers.
- **Brightness-down** (or `⌘\`): show/hide the overlay. `⌘↑`/`⌘↓` scroll, `⌘⇧K` clears the transcript and answer history (new call), `⌘⇧Q` quits.
- `cluelee run --echo` also prints status changes (with timestamps) and the streamed answer to the terminal, which is handy because normal screenshots do not show the overlay. `cluelee stop` quits a running instance.
- **Profiles**: `answer.profile` is `general`, `interview`, `sales`, `meeting`, or a path to your own Markdown file (copy one from `src/cluelee/flow/profiles/`).
- **Context file**: `answer.context_file = "~/resume.md"` is added to the system prompt (a résumé, product notes, ...); `answer.instructions` adds one-off guidance.
- **Screen**: `screen.mode = "auto"` sends a screenshot to vision models and OCR text to the others.

## Troubleshooting

Run `uv run cluelee doctor`. Each line is `ok`/`FAIL` with a fix hint, and the exit code is non-zero if a required check fails: config validity, Screen Recording, Microphone, Accessibility, an LLM 1-token request (prints the time to first token), the speech engine (model present or key set), and a prompt to press brightness-up to confirm the keys reach Cluelee. If the keys never arrive, use the fallback chords or enable Accessibility and Input Monitoring for the app that runs Cluelee. The app refuses to start twice; `cluelee stop` quits the running one.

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

Checks that need real hardware, permissions or API keys run with `CLUELEE_LIVE=1 uv run pytest -m live`; see [`.claude/skills/macos-live-check/SKILL.md`](.claude/skills/macos-live-check/SKILL.md). To check the full flow end to end (spoken question, synthetic brightness press, streamed answer), follow [`.claude/skills/live-answer-test/SKILL.md`](.claude/skills/live-answer-test/SKILL.md).
