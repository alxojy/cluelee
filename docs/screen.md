# Screen context

When you press the answer hotkey, Cluelee can capture the display under the mouse pointer
and give the model what you are looking at. Cluelee's own overlay is excluded from the
capture. Nothing is captured continuously, and screenshots stay in memory (never written
to disk unless you enable `privacy.save_sessions`).

## Modes

```toml
[screen]
mode = "auto"        # off | image | ocr | auto
max_edge_px = 1568   # long edge of the captured image
prefer_text_for = ["groq"]  # auto mode sends OCR text instead of an image for these providers
```

- `off`: no capture; Screen Recording permission is not needed.
- `image`: send the downscaled screenshot (needs a vision model).
- `ocr`: extract the text on-device (Apple Vision) and send only text.
- `auto`: image for vision-capable models, OCR text otherwise. Providers listed in
  `screen.prefer_text_for` (default `["groq"]`) always get OCR text in `auto` mode, because
  image requests to Groq models were observed timing out at 15 s. Set it to `[]` to send images
  to Groq anyway; an explicit `mode = "image"` always sends the image.

## Permission

Capture needs **Screen Recording** (System Settings > Privacy & Security > Screen &
System Audio Recording) for the terminal or app that runs Cluelee; restart it after
granting. Without it, answers continue with transcript only and the status reports
"screen context unavailable: grant Screen Recording" once per session. `cluelee doctor`
reports the permission state.

## Try it

```sh
uv run cluelee screen test --out /tmp/cap.jpg
```

Saves one capture and prints the OCR text with capture and OCR timings.
