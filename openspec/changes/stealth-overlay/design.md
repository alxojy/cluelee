# Design

## Context

Implements the `Overlay` port. Permissions: none for the overlay itself. The `verify-hidden` check needs **Screen Recording** to take a capture (detected with `CGPreflightScreenCaptureAccess()`).

## Goals / Non-Goals

**Goals:** undetectable to the other side of a share; zero focus disturbance; readable streaming answers.

**Non-Goals:** hiding from someone physically looking at the screen; hiding from MDM/endpoint tools or a remote-control session that reads the framebuffer directly; text input inside the overlay (future change).

## Decisions

### Window
`NSPanel` subclass with style `NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel`, `canBecomeKeyWindow → False`, `canBecomeMainWindow → False`, `setSharingType_(NSWindowSharingNone)`, `setLevel_(NSScreenSaverWindowLevel)`, collection behaviour `CanJoinAllSpaces | FullScreenAuxiliary | Stationary | IgnoresCycle`, `setHidesOnDeactivate_(False)`, `setBecomesKeyOnlyIfNeeded_(True)`, transparent background with an `NSVisualEffectView` (HUD material) and rounded corners. Shown with `orderFrontRegardless()` — never `makeKeyAndOrderFront`. App uses `NSApplicationActivationPolicyAccessory` (and `LSUIElement` in the bundle built by `assistant-flow`).

### Rendering: WKWebView with bundled assets
A local HTML page with vendored `marked` + `highlight.js` (no network). Text is pushed by `evaluateJavaScript("appendChunk(...)")` with JSON-escaped strings; the page re-renders the accumulated Markdown on `requestAnimationFrame` so per-token updates stay cheap. Alternative: `NSTextView` with `NSAttributedString` Markdown — no syntax highlighting and poor incremental rendering. All Overlay port methods are dispatched to the main thread via `core.events.call_on_main`.

### Position persistence
Frame origin stored in `NSUserDefaults` (`com.cluelee.overlay.origin`); on restore, intersect with `NSScreen.screens()` visible frames and fall back to top-right of the main screen.

### verify-hidden
Shows the overlay filled with a solid magenta test card at a known rect, captures the display via `screencapture -x` and via `SCScreenshotManager`, and checks the sampled region is not magenta. Exit 0 = hidden. This is the regression test for the core promise.

## Risks / Trade-offs

- [Newer macOS versions may stop honouring `NSWindowSharingNone` for ScreenCaptureKit-based capture, which modern Zoom/Meet/Teams use] → This is the project's biggest risk. `verify-hidden` checks both capture paths; the live E2E matrix tests real apps on the dev machine (macOS 27). If SCK ignores it, escalate to the coordinator immediately — options include per-app exclusion behaviour or a different window technique, and they need a user decision.
- [WKWebView startup ~150 ms] → create the panel and load the page at app start, hidden.
- [Screen-saver level may cover system alerts] → `overlay.level = "floating" | "screensaver"` setting, default `screensaver` only so it works over full-screen apps.
