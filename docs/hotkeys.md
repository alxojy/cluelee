# Hotkeys

Cluelee fires actions from global key gestures while any app has focus. By default the
MacBook brightness keys are used, and they are swallowed so brightness never changes.

## Defaults

| Gesture | Action |
|---|---|
| Brightness up (F2 in function-key mode) | `answer` |
| Brightness down (F1 in function-key mode) | `toggle_overlay` |
| ⌘↩ | `answer` |
| ⌘\ | `toggle_overlay` |
| ⌘⇧T | `toggle_transcript` |
| ⌘⇧K | `clear` |
| ⌘↑ / ⌘↓ | `scroll_up` / `scroll_down` |
| ⌘⇧Q | `quit` |

Chords are the fallback for external keyboards or Macs where brightness keys never reach
the app. A matched chord is swallowed, so the focused app does not receive it.

## Function-key mode

With "Use F1, F2, etc. keys as standard function keys" on, the keys arrive as plain F1/F2
presses; Cluelee maps F2 to `brightness_up` and F1 to `brightness_down` (without modifiers).

## Configuration

```toml
[hotkeys]
brightness_up = "answer"          # answer | toggle_overlay | toggle_transcript | clear | scroll_up | scroll_down | quit | none
brightness_down = "toggle_overlay"
swallow = true                    # false: brightness changes normally and the action still fires
debounce_ms = 250

[hotkeys.chords]                  # modifiers cmd/shift/ctrl/alt + a key; "" disables a chord
answer = "cmd+enter"
toggle_overlay = "cmd+backslash"
toggle_transcript = "cmd+shift+t"
clear = "cmd+shift+k"
scroll_up = "cmd+up"
scroll_down = "cmd+down"
quit = "cmd+shift+q"
```

Holding a key fires once: auto-repeat is ignored, and presses of the same key within
`debounce_ms` are dropped. Swallowing keeps going while the overlay is hidden; quit Cluelee
(or set `swallow = false`) to get normal brightness keys back.

## Accessibility permission

An event tap that can swallow keys needs **Accessibility**: System Settings > Privacy &
Security > Accessibility, enable your terminal (or Cluelee), then restart it. `cluelee doctor`
reports whether it is granted. Secure input (e.g. password fields) blocks event taps.

## Check your keys

`uv run cluelee trigger test` prints a line such as `toggle_overlay  (brightness_down)` for
each detected action until you press Ctrl-C.
