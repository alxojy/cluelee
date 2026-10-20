# Proposal

## Why

Many questions refer to what is on screen ("what does this function return?", a coding problem in a shared doc, a slide). Cluely reads the screen as well as the audio; answers are much better with that context.

## What Changes

- Capture the display under the mouse pointer on demand, excluding Cluelee's own overlay, as a downscaled image.
- On-device OCR (Apple Vision framework) so text-only models (e.g. DeepSeek) still get screen content as text.
- `screen.mode = off | image | ocr | auto` (auto: image for vision models, OCR text otherwise).
- `cluelee screen test` saves one capture and prints OCR text for inspection.

## Capabilities

### New Capabilities
- `screen-context`: on-demand capture of what the user currently sees, as an image and/or extracted text.

### Modified Capabilities

## Impact

- New: `src/cluelee/screen/` (`capture.py`, `ocr.py`), `tests/screen/`, `docs/screen.md`; `pyobjc-framework-Vision` is pre-installed by `project-scaffold`.
- Requires macOS **Screen Recording** permission (shared with system audio capture).
- Depends on `project-scaffold`. Uses `llm.capabilities.supports_vision` from `llm-providers` only in `assistant-flow`, not here, so this change has no dependency on it.
