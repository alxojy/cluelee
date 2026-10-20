# Proposal

## Why

Cluelee is a from-scratch clone of Cluely: a macOS assistant that listens to a call, transcribes it, and on a brightness-key press asks an LLM for an answer, shown in an overlay that screen sharing cannot see. Six feature changes will be built in parallel by separate workers, so they need a shared skeleton first: package layout, the port interfaces each feature implements, configuration, and one `make verify` gate.

## What Changes

- Create the uv-managed Python 3.12 project `cluelee` (`src/` layout) with PyObjC, ruff, mypy, pytest.
- Define shared domain types and the port protocols (`LLMProvider`, `AudioSource`, `Transcriber`, `TriggerSource`, `Overlay`, `ScreenCapturer`) plus an in-process event bus, with fake implementations of every port for tests.
- Add layered configuration: defaults → `~/.config/cluelee/config.toml` → `CLUELEE_*` env vars, with validation and clear error messages. API keys come from env vars or the macOS Keychain, never the config file.
- Add `make verify`, `make run`, a `cluelee` CLI entry point (`cluelee run`, `cluelee config show`, `cluelee doctor` stub), structured logging, and a GitHub Actions workflow running `make verify` on `macos-latest`.
- Add `.claude/skills/macos-live-check` documenting how workers run live (permission-requiring) checks.

## Capabilities

### New Capabilities
- `app-config`: how the user configures Cluelee (model, transcription engine, hotkeys, overlay, privacy) and how invalid config and secrets are handled.

### Modified Capabilities

## Impact

- New: `pyproject.toml`, `uv.lock`, `Makefile`, `src/cluelee/{__init__,__main__,cli,config,logging}.py`, `src/cluelee/core/{types,ports,events,fakes}.py`, empty feature packages (`llm/`, `audio/`, `transcribe/`, `trigger/`, `overlay/`, `screen/`), `tests/`, `.github/workflows/ci.yml`, `config.example.toml`, `README.md`.
- All later changes depend on this one and must merge after it.
