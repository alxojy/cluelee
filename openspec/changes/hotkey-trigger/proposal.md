# Proposal

## Why

The user wants to ask for an answer by pressing the MacBook brightness keys — a gesture that looks natural on camera, unlike a visible chord. The keys must be intercepted globally while another app (the meeting) has focus, and must not actually change the screen brightness.

## What Changes

- Global interception of the brightness-up / brightness-down keys (both as media keys and as F1/F2 when "use F1, F2 as standard function keys" is on), mapped to configurable actions: by default brightness-up → `answer`, brightness-down → `toggle_overlay`.
- The intercepted key presses are swallowed so brightness does not change (configurable).
- Configurable fallback chords (default ⌘↩ answer, ⌘\\ toggle, ⌘⇧K clear, ⌘↑/⌘↓ scroll) for external keyboards or Macs where brightness keys are not interceptable.
- Key-repeat and debounce handling; automatic recovery if macOS disables the event tap.
- `cluelee trigger test` prints detected actions so the user can confirm their keys work.

## Capabilities

### New Capabilities
- `hotkey-trigger`: global, focus-independent key gestures that fire assistant actions.

### Modified Capabilities

## Impact

- New: `src/cluelee/trigger/` (`event_tap.py`, `keymap.py`, `chords.py`), `tests/trigger/`.
- Requires macOS **Accessibility** permission (event tap that can modify/swallow events).
- Depends on `project-scaffold`.
