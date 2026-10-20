# Stealth overlay

The overlay shows answers in a translucent panel that screen sharing, screen recording and
screenshots do not capture. It never takes focus, has no Dock icon, is absent from ⌘⇥ and
Mission Control, and floats over full-screen apps on every Space.

## What it hides from (and what it cannot)

Hidden (window sharing type `NSWindowSharingNone`): Zoom, Google Meet, Teams, QuickTime
recording, `screencapture`, ScreenCaptureKit-based capture.

Not hidden:

- **Someone physically looking at your screen.**
- **MDM / endpoint-monitoring tools** and **remote-control sessions that read the framebuffer
  directly** (they see the composited display, including the overlay).
- A future macOS release may stop honouring the sharing type. Run `verify-hidden` (below)
  after OS updates.

Permissions: the overlay itself needs none. `verify-hidden` needs **Screen Recording** for the
terminal that runs it (detected with `CGPreflightScreenCaptureAccess`).

## Configuration

`[overlay]` in `~/.config/cluelee/config.toml`:

| Key | Default | Meaning |
|---|---|---|
| `opacity` | `0.9` | Window alpha |
| `width` | `420` | Panel width in points |
| `max_height` | `600` | Panel height in points; the answer scrolls inside |
| `font_size` | `14` | Answer font size |
| `click_through` | `false` | Clicks pass to the window beneath |
| `level` | `"screensaver"` | `"screensaver"` (over full-screen apps) or `"floating"` |
| `display` | `"builtin"` | Where the overlay first appears: `"builtin"` (the Mac's own display, else the main one), `"main"` (first in `NSScreen.screens()`), or `"pointer"` (the display under the mouse at launch). Placed at that display's top-right. |

## Moving the panel

Drag the status line (the cursor becomes an open hand) to move the panel; it works without
focusing the panel. The position and the display it was on are saved in
`~/Library/Application Support/Cluelee/overlay.json`. On launch the saved spot is used only if
its display is still connected and the panel overlaps it; otherwise the overlay goes to the
`overlay.display` choice. The old `NSUserDefaults` key is ignored and deleted.

```sh
uv run cluelee overlay reset-position   # forget the saved spot; prints where it will appear next
```

## Transcript

While listening (no answer shown) the overlay shows the last 3 transcript lines under the
status line. `toggle_transcript` (⌘⇧T) switches the body between the current answer and the
full rolling transcript. Transcript text is HTML-escaped.

## Commands

```sh
uv run cluelee overlay demo          # streams a canned Markdown answer, loops; Ctrl-C quits
uv run cluelee overlay reset-position
uv run cluelee overlay verify-hidden # exit 0 = hidden in both capture paths
```

`verify-hidden` paints the overlay magenta at a known rect next to an ordinary magenta control
window, captures the display with `screencapture -x -m` and with `SCScreenshotManager`, and
checks the overlay rect is not magenta while the control rect is. Exit codes: `0` hidden,
`1` overlay captured, `2` capture untrustworthy (permission missing or control window not
captured).
