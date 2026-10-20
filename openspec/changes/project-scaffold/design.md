# Design

## Context

Empty repo. Six feature changes (`llm-providers`, `audio-transcription`, `hotkey-trigger`, `stealth-overlay`, `screen-context`, then `assistant-flow`) will be built in parallel by separate workers. They can only avoid conflicts if the shared contracts exist first and each change owns one package.

## Goals / Non-Goals

**Goals:**
- Freeze the port interfaces and domain types so feature workers code against them without touching shared files.
- A `make verify` that runs headless on a CI Mac with no permissions, keys or network.

**Non-Goals:**
- Any real OS integration or provider call (owned by later changes).
- App bundling / signing (owned by `assistant-flow`).

## Decisions

### Python + PyObjC, not Swift
Every needed macOS API — `NSPanel.sharingType`, `CGEventTap`, ScreenCaptureKit, AVFoundation — is reachable through PyObjC (`pyobjc-framework-Cocoa`, `-Quartz`, `-ScreenCaptureKit`, `-AVFoundation`). Keeping one language keeps the model/STT ecosystem (LiteLLM, faster-whisper, mlx-whisper) native. Alternative: Swift app + Python sidecar — rejected for two processes and IPC with no capability gain. A Swift helper remains an escape hatch per change if a PyObjC path fails, but the change must document why.

### Layout
```
src/cluelee/
  core/types.py    # TranscriptSegment, Transcript, ScreenImage(image: JPEG bytes, width, height, display_id, ocr_text), TriggerEvent, Prompt(system, user, image), AnswerChunk
  core/ports.py    # typing.Protocol for each port (below)
  core/events.py   # thread-safe pub/sub bus; UI-thread dispatch hook
  core/fakes.py    # FakeLLM, FakeAudioSource, FakeTranscriber, FakeTrigger, FakeOverlay, FakeScreen
  config.py        # pydantic-settings models
  cli.py           # typer app: run, config show, doctor, secrets set
  llm/ audio/ transcribe/ trigger/ overlay/ screen/   # one package per feature change
  app.py           # wiring (owned by assistant-flow)
docs/<feature>.md  # one per feature change; README only links to them
```

### Keeping parallel workers off shared files
All third-party dependencies are added here up front (no `uv.lock` merge conflicts). Each feature package may expose `cli.py` (a typer `app`, mounted under the package name) and `doctor.py` (`CHECKS: list[DoctorCheck]`), discovered by `cluelee.cli` at import time. Feature docs go in `docs/<feature>.md`.

### Ports (frozen by this change)
- `LLMProvider.stream(prompt: Prompt) -> AsyncIterator[AnswerChunk]`
- `AudioSource.start(on_frames: Callable[[AudioFrames], None]) / stop()`; `AudioFrames` = 16 kHz mono float32 + `channel: Literal["mic","system"]` + monotonic timestamp
- `Transcriber.feed(frames) / segments() -> AsyncIterator[TranscriptSegment]`
- `TriggerSource.start(on_trigger: Callable[[TriggerEvent], None]) / stop()`; `TriggerEvent.action: Literal["answer","toggle_overlay","clear","scroll_up","scroll_down","quit"]`
- `Overlay.show() / hide() / toggle() / scroll("up"|"down") / set_status(str) / begin_answer() / append(str) / end_answer()` — must be called on the main thread; the bus provides `call_on_main`.
- `async ScreenCapturer.capture() -> ScreenImage | None`

Changing a port after this merges requires a dedicated change, not an edit inside a feature change.

### Config: pydantic-settings
`env_nested_delimiter="__"` gives `CLUELEE_LLM__MODEL`. Alternative: hand-rolled TOML + dict merge — rejected, validation messages come for free with pydantic. Secrets via `keyring` (Keychain backend).

### Threading model
The Cocoa run loop owns the main thread (required for windows and event taps). An asyncio loop runs on a background thread for STT/LLM. The bus marshals UI calls with `AppHelper.callAfter`. Documented here so every feature change follows it.

### Tooling
uv, ruff, mypy `--strict` (PyObjC modules ignored via overrides), pytest + pytest-asyncio. `@pytest.mark.live` tests are skipped unless `CLUELEE_LIVE=1`. CI: GitHub Actions `macos-latest`, `uv sync --frozen && make verify`.

## Risks / Trade-offs

- [Ports turn out wrong once features are built] → Feature workers raise a `question` to the coordinator instead of editing `core/`; coordinator ships a small port change before continuing.
- [PyObjC + mypy friction] → `ignore_missing_imports` for `AppKit`, `Quartz`, `ScreenCaptureKit`, `AVFoundation`; thin typed wrappers inside each feature package.
- [System Python is 3.9] → uv-managed 3.12 pinned in `.python-version`.
