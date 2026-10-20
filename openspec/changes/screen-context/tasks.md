# Tasks

## 1. Capture

- [x] 1.1 Implement `screen/capture.py` (display under pointer, exclude own app, scaled capture, 5 s shareable-content cache) as a `ScreenCapturer`; verify unit tests for display selection and scale math with synthetic frames, plus a `live` test that a capture returns an image of the expected size in < 300 ms
- [x] 1.2 Implement permission preflight and degrade-once behaviour, registered in `screen/doctor.py`; verify unit test with preflight mocked returning False
- [x] 1.3 Implement `screen.mode` handling (`off|image|ocr|auto`, with `auto` taking a `supports_vision: bool` argument from the caller); verify unit tests per mode

## 2. OCR

- [x] 2.1 Implement `screen/ocr.py` (Vision text recognition, reading-order line grouping); verify a test OCRing `tests/fixtures/code_screenshot.png` returns the function's lines in order
- [x] 2.2 Implement `screen/cli.py` with `cluelee screen test` (writes capture to a path given by `--out`, prints OCR text and timing); verify CLI test with a fake capturer

## 3. Docs

- [x] 3.1 Write `docs/screen.md` (modes, privacy, permission); verify config snippet parses in a test

## 4. E2E verification

- [x] 4.1 `make verify` passes; paste tail into PR
- [ ] 4.2 Live (needs Screen Recording): open a code file in an editor, run `uv run cluelee screen test --out /tmp/cap.jpg`; attach the image and OCR output to the PR with the measured latency (overlay exclusion is checked end-to-end in `assistant-flow`)
