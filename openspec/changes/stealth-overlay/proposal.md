# Proposal

## Why

The core promise of Cluely: answers appear on the user's screen but not on anything the other side sees — screen shares, recordings or screenshots — and the overlay never steals focus from the meeting or shows up in the Dock or app switcher.

## What Changes

- A translucent, always-on-top overlay panel excluded from screen capture (`NSWindowSharingNone`), non-activating, visible on all Spaces and over full-screen apps.
- Cluelee runs as an accessory app: no Dock icon, not in ⌘⇥, not in Mission Control.
- Streaming Markdown rendering with code blocks, status line ("Listening", "Thinking…", errors), scroll actions, draggable position remembered across launches, configurable opacity/size, optional click-through.
- `cluelee overlay demo` streams sample text into the overlay for manual checks, and `cluelee overlay verify-hidden` checks the overlay is absent from a fresh screen capture.

## Capabilities

### New Capabilities
- `stealth-overlay`: on-screen answer display that is invisible to screen sharing/recording and does not disturb the focused app.

### Modified Capabilities

## Impact

- New: `src/cluelee/overlay/` (`panel.py`, `render.py`, `assets/` with bundled markdown/highlight JS + CSS), `tests/overlay/`.
- Uses WebKit via `pyobjc-framework-WebKit` (pre-installed by `project-scaffold`). Adds `docs/overlay.md`.
- Verification uses Screen Recording permission; the overlay itself needs none.
- Depends on `project-scaffold`.
