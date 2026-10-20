# Design

## Context

Implements the `TriggerSource` port. Permission: **Accessibility** (an active, event-modifying `CGEventTap`). Detection: `AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: False})`; prompting is left to onboarding in `assistant-flow`.

## Goals / Non-Goals

**Goals:** catch and swallow brightness keys and chords globally; never steal focus.

**Non-Goals:** Touch Bar brightness controls; remapping arbitrary media keys (volume etc. could be added to the keymap later); Control Center brightness slider.

## Decisions

### One CGEventTap for media keys and chords
`CGEventTapCreate(kCGSessionEventTap, kCGHeadInsertEventTap, kCGEventTapOptionDefault, mask(NX_SYSDEFINED | keyDown | keyUp | flagsChanged), callback)`, added to the main run loop. Media keys arrive as `NSEventTypeSystemDefined` with `subtype == 8`; `data1 >> 16` is the key type (`NX_KEYTYPE_BRIGHTNESS_UP = 2`, `NX_KEYTYPE_BRIGHTNESS_DOWN = 3`), `(data1 >> 8) & 0xFF` gives key state (`0xA` down, `0xB` up), `data1 & 1` the repeat flag. F1/F2 in function-key mode arrive as `keyDown` with `kVK_F1 = 122`, `kVK_F2 = 120`. Returning `None` from the callback swallows the event. Alternative: `NSEvent.addGlobalMonitorForEvents` — cannot swallow events, rejected. Alternative: Carbon `RegisterEventHotKey` — cannot see media keys, rejected.

### Callback must be fast
The callback only classifies the event and posts `TriggerEvent` to the bus; anything slower risks `kCGEventTapDisabledByTimeout`. On `kCGEventTapDisabledByTimeout`/`ByUserInput` it calls `CGEventTapEnable(tap, True)`.

### Pure keymap module
`keymap.py` turns `(event type, data1/keycode, flags)` into an optional `(key_name, action)` with no PyObjC imports, so all classification, repeat and debounce logic is unit tested headless. `event_tap.py` is the thin PyObjC shell.

### Chord parsing
`chords.py` parses `cmd+shift+k` style strings to `(modifier mask, keycode)` using a static US-layout keycode table; validation errors raise config errors naming the bad chord.

## Risks / Trade-offs

- [On some Apple Silicon MacBooks brightness may be handled below the session event tap, so presses never reach us] → Live check on the dev machine first thing; if not received, investigate an `IOHIDManager` listener on the consumer page (usage `0x6F`/`0x70`, needs Input Monitoring) — that path can detect but not swallow, so document swallow as unsupported there and rely on chords. Record the outcome in the PR.
- [Swallowing brightness keys is surprising when the app runs all day] → `toggle_overlay` hidden state does not stop swallowing; `docs/hotkeys.md` explains `hotkeys.swallow = false`; quitting restores normal keys immediately.
- [Secure input mode (password fields) blocks taps] → documented; nothing to do.
