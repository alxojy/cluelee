# Design

## Context

All ports are implemented by the feature changes. This change owns the wiring in `app.py`, the answer state machine, prompts, onboarding and packaging. Permissions used: Microphone, Screen Recording, Accessibility (aggregated from the features; each feature already exposes its preflight check).

## Goals / Non-Goals

**Goals:** trigger-to-`Thinking…` < 150 ms; one place where the end-to-end behaviour is tested headlessly with fakes; a double-clickable app.

**Non-Goals:** typed chat input in the overlay; web search/tool use; multi-language UI; code signing/notarisation for distribution (local ad-hoc signing only).

## Decisions

### Composition root
`app.py` builds the real port implementations from config and hands them to `AnswerFlow`; tests build `AnswerFlow` with `core.fakes`. Main thread: `NSApplication` run loop (overlay + event tap). Background thread: asyncio loop (capture consumers, STT, LLM). Trigger callbacks post to the asyncio loop with `call_soon_threadsafe`; overlay calls go back via `call_on_main`.

### Answer state machine
States `idle → thinking → answering → idle|error`. `answer` in any state cancels the current task (`asyncio.Task.cancel`) then starts a new one. The `Thinking…` status is set synchronously from the trigger handler before any await, which is how the 150 ms budget is met. Screen capture and transcript snapshot run concurrently (`asyncio.gather`) before the LLM call.

### Prompt layout
System: profile Markdown + user context file + instructions + fixed rules (be concise, lead with the answer, code in fenced blocks, no preamble). User message: `<transcript>` with `[mm:ss] them|me:` lines, `<screen_text>` (OCR, labelled approximate) or an attached image, `<previous_answers>`, then the task line. Profiles live in `flow/profiles/*.md` so users can copy and edit them.

### Single instance and stop
A lock file + Unix socket at `~/Library/Application Support/Cluelee/cluelee.sock`; `cluelee stop` sends `quit` over it.

### Packaging: py2app
py2app produces a self-contained `.app` with `LSUIElement=true`, `NSMicrophoneUsageDescription`, bundle id `com.cluelee.app`, ad-hoc signed (`codesign -s -`) so TCC permission grants stick to the bundle. Alternative: PyInstaller — works too, but py2app handles PyObjC frameworks and Info.plist more naturally. Login item via `SMAppService.mainAppService().registerAndReturnError_`.

### Onboarding
A small, normal (shareable) window shown only when permissions are missing, with one step per permission: explanation, "Open Settings" button (`x-apple.systempreferences:` URL), and polling the preflight until granted. Accessibility uses `AXIsProcessTrustedWithOptions(prompt=True)`; Screen Recording `CGRequestScreenCaptureAccess()`; Microphone `AVCaptureDevice.requestAccessForMediaType_`.

## Risks / Trade-offs

- [Screen Recording grant requires app relaunch on macOS] → onboarding tells the user and offers "Relaunch".
- [Ad-hoc signed bundles lose TCC grants on each rebuild] → document; `make app` keeps a stable bundle id and path.
- [Latency dominated by model choice] → doctor prints measured time-to-first-token for the configured model.
