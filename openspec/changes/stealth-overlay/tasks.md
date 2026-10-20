# Tasks

## 1. Panel

- [x] 1.1 Implement `overlay/panel.py` (NSPanel config per design.md, accessory activation policy, `orderFrontRegardless`); verify a unit test asserting sharingType, style mask, level, collection behaviour and `canBecomeKeyWindow() is False` on a panel created in-process
- [x] 1.2 Implement show/hide/toggle and scroll actions, all marshalled to the main thread; verify tests using an injected `call_on_main` that records calls
- [x] 1.3 Implement drag-by-status-line, opacity/size/click-through config, and position persistence with off-screen clamping; verify unit tests for the clamping function with synthetic screen frames

## 2. Rendering

- [x] 2.1 Vendor `marked` and `highlight.js` (pinned versions, license files) into `overlay/assets/`; build `overlay.html` with `appendChunk`, `beginAnswer`, `endAnswer`, `setStatus`, follow-unless-scrolled-up behaviour; verify by loading it in a headless test (`WKWebView` + `evaluateJavaScript`) and asserting rendered HTML for a fixture with a fenced code block
- [x] 2.2 Implement `overlay/render.py` `Overlay` port binding JS calls with safe JSON escaping; verify a test that text containing `</script>`, backticks and quotes renders literally
- [x] 2.3 Implement `overlay/cli.py` with `cluelee overlay demo` (streams a canned Markdown answer at ~30 tokens/s) and `cluelee overlay verify-hidden` (magenta test card, `screencapture` + SCScreenshotManager check); verify CLI tests with mocked capture functions

## 3. Docs

- [x] 3.1 Write `docs/overlay.md` (what it hides from and what it cannot — physical viewers, MDM, framebuffer-level remote control), config options, demo and verify commands; verify commands as written

## 4. E2E verification

- [x] 4.1 `make verify` passes; paste tail into PR
- [ ] 4.2 Live (needs Screen Recording for the terminal): `uv run cluelee overlay verify-hidden` exits 0 for both capture paths; paste output
- [ ] 4.3 Live manual matrix while `uv run cluelee overlay demo` runs: QuickTime screen recording, Zoom "share entire screen" test meeting, Chrome Google Meet share, ⌘⇥, Mission Control, full-screen Safari on another Space, typing in TextEdit during streaming. Record pass/fail per row in the PR with screenshots of each capture. Any capture showing the overlay is an escalation to the coordinator, not a TODO
