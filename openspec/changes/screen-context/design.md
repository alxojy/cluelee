# Design

## Context

Implements the `ScreenCapturer` port. Permission: **Screen Recording**, detected with `CGPreflightScreenCaptureAccess()`.

## Goals / Non-Goals

**Goals:** fast single-frame capture excluding our own windows; OCR fallback for text-only models.

**Non-Goals:** continuous screen monitoring; capturing a specific window chosen by the user (future); cloud OCR.

## Decisions

### ScreenCaptureKit single frame
`SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_` → find the `SCDisplay` under `NSEvent.mouseLocation()`; `SCContentFilter(display, excludingApplications=[our SCRunningApplication], exceptingWindows=[])`; `SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_` with width/height preset to the scaled size so scaling happens in the capture. Excluding our own application does not rely on `sharingType`, so the overlay is excluded even if that flag stops being honoured. Shareable content is cached for 5 s to keep latency under 300 ms. Alternative: `CGWindowListCreateImage` — deprecated and doesn't exclude by app cleanly.

### OCR via Vision
`VNRecognizeTextRequest`, `recognitionLevel = accurate`, `usesLanguageCorrection = False` (better for code); observations sorted top-to-bottom then left-to-right with line grouping by bounding-box overlap. Runs in a thread executor; budget ~400 ms on Apple Silicon, so `auto` mode runs OCR only for non-vision models.

### Output
`ScreenImage(jpeg_bytes, width, height, display_id, ocr_text: str | None)` — the port type from `core/types.py`. Bytes never written to disk unless `privacy.save_sessions`.

## Risks / Trade-offs

- [SCK async completion handlers + PyObjC] → wrap in `asyncio.Future` resolved via `loop.call_soon_threadsafe`; covered by a live test.
- [OCR noise on dense UIs] → text is labelled as "approximate screen text" in the prompt (owned by `assistant-flow`).
