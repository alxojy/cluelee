"""`cluelee overlay demo` and `cluelee overlay verify-hidden`."""

from __future__ import annotations

import subprocess
import tempfile
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import typer

from cluelee.config import ConfigError, load_config
from cluelee.overlay.panel import (
    JsonPositionStore,
    OverlayOptions,
    Rect,
    choose_screen,
    default_origin,
    ensure_accessory_app,
    remove_legacy_defaults,
)

app = typer.Typer(help="Stealth overlay tools.", no_args_is_help=True)

DEMO_ANSWER = """\
## Suggested answer

You could say that the **migration is on track**, with two caveats:

- the data backfill finishes *Thursday*
- the rollback plan is already tested

```python
def backfill(rows):
    for batch in chunks(rows, 500):
        write(batch)  # idempotent, safe to retry
```

Want me to draft the follow-up email?
"""
DEMO_TOKENS_PER_SECOND = 30
MAGENTA_MIN_FRACTION_VISIBLE = 0.9  # a control window must be this magenta in a capture
MAGENTA_MAX_FRACTION_HIDDEN = 0.01  # the overlay must be at most this magenta


class Shot(Protocol):
    """A captured display image that can be sampled."""

    def magenta_fraction(self, rect: Rect) -> float:
        """Share of pixels in `rect` (Cocoa points, bottom-left origin) that are magenta."""
        ...


CaptureFn = Callable[[], Shot]


@dataclass(frozen=True)
class PathResult:
    path: str
    hidden: bool  # overlay region is not magenta
    control_visible: bool  # a normal window at the control rect *was* captured
    detail: str


def evaluate_captures(
    captures: Mapping[str, CaptureFn], overlay_rect: Rect, control_rect: Rect
) -> list[PathResult]:
    results: list[PathResult] = []
    for name, capture in captures.items():
        try:
            shot = capture()
        except Exception as e:  # capture failure is a result, not a crash
            results.append(PathResult(name, False, False, f"capture failed: {e}"))
            continue
        hidden_frac = shot.magenta_fraction(overlay_rect)
        control_frac = shot.magenta_fraction(control_rect)
        results.append(
            PathResult(
                name,
                hidden=hidden_frac <= MAGENTA_MAX_FRACTION_HIDDEN,
                control_visible=control_frac >= MAGENTA_MIN_FRACTION_VISIBLE,
                detail=f"overlay magenta={hidden_frac:.3f} control magenta={control_frac:.3f}",
            )
        )
    return results


def exit_code(results: list[PathResult]) -> int:
    """0 hidden on every path; 2 a capture was not trustworthy; 1 the overlay was captured."""
    if any(not r.control_visible for r in results):
        return 2
    return 0 if all(r.hidden for r in results) else 1


def _options(ctx: typer.Context) -> OverlayOptions:
    path = (ctx.obj or {}).get("config")
    if path is None:
        return OverlayOptions()
    try:
        return OverlayOptions.from_settings(load_config(path).overlay)
    except ConfigError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e


@app.command("reset-position")
def reset_position(ctx: typer.Context) -> None:
    """Forget the saved overlay position and say where it will appear next launch."""
    from cluelee.overlay.panel import _pointer_location, _screens

    options = _options(ctx)
    store = JsonPositionStore()
    had = store.load() is not None
    store.clear()
    remove_legacy_defaults()
    screens = _screens()
    screen = choose_screen(options.display, screens, _pointer_location())
    x, y = default_origin((float(options.width), float(options.max_height)), screen.frame)
    typer.echo(
        ("Deleted saved position. " if had else "No saved position. ")
        + (
            f"Next launch: top-right of the {options.display} display "
            f"(display {screen.display_id}, origin {x:.0f},{y:.0f})."
        )
    )


@app.command()
def demo(ctx: typer.Context) -> None:
    """Stream a canned Markdown answer into the overlay (Ctrl-C quits)."""
    from PyObjCTools import AppHelper

    from cluelee.overlay.render import WebOverlay

    app_ = ensure_accessory_app()
    overlay = WebOverlay(_options(ctx), AppHelper.callAfter, model="demo-model")
    overlay.show()

    def stream() -> None:
        while True:
            overlay.set_status("Thinking…")
            time.sleep(1.0)
            overlay.begin_answer()
            overlay.set_status("Answering")
            for token in DEMO_ANSWER.splitlines(keepends=True):
                for word in token.split(" "):
                    overlay.append(word if word.endswith("\n") else word + " ")
                    time.sleep(1 / DEMO_TOKENS_PER_SECOND)
            overlay.end_answer()
            overlay.set_status("Listening")
            time.sleep(8.0)

    threading.Thread(target=stream, daemon=True).start()
    typer.echo("overlay demo running; Ctrl-C to quit")
    app_.finishLaunching()
    AppHelper.runConsoleEventLoop(installInterrupt=True)


# -- verify-hidden: real capture paths (macOS only, Screen Recording permission) --------------


class ImageShot:
    """Wraps a CGImage of the main display; `scale` is pixels per point."""

    def __init__(self, image: Any, screen_height_pts: float) -> None:
        from Quartz import CGImageGetHeight, CGImageGetWidth

        self._image = image
        self._height_pts = screen_height_pts
        self._scale = CGImageGetHeight(image) / screen_height_pts
        self._pixels = _rgba_pixels(image)
        self._w = CGImageGetWidth(image)
        self._h = CGImageGetHeight(image)

    def magenta_fraction(self, rect: Rect) -> float:
        x, y, w, h = rect
        s = self._scale
        left, right = int(x * s), int((x + w) * s)
        top, bottom = int((self._height_pts - (y + h)) * s), int((self._height_pts - y) * s)
        total = magenta = 0
        for py in range(max(0, top), min(self._h, bottom), 4):
            row = py * self._w * 4
            for px in range(max(0, left), min(self._w, right), 4):
                r, g, b = self._pixels[row + px * 4 : row + px * 4 + 3]
                total += 1
                if r > 200 and g < 60 and b > 200:
                    magenta += 1
        return magenta / total if total else 0.0


def _rgba_pixels(image: Any) -> bytes:
    from Quartz import (
        CGBitmapContextCreate,
        CGColorSpaceCreateDeviceRGB,
        CGContextDrawImage,
        CGImageGetHeight,
        CGImageGetWidth,
        kCGImageAlphaPremultipliedLast,
    )

    w, h = CGImageGetWidth(image), CGImageGetHeight(image)
    buf = bytearray(w * h * 4)
    ctx = CGBitmapContextCreate(
        buf, w, h, 8, w * 4, CGColorSpaceCreateDeviceRGB(), kCGImageAlphaPremultipliedLast
    )
    CGContextDrawImage(ctx, ((0, 0), (w, h)), image)
    return bytes(buf)


def capture_screencapture(screen_height_pts: float) -> Shot:
    from Foundation import NSURL
    from Quartz import CGImageSourceCreateImageAtIndex, CGImageSourceCreateWithURL

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "shot.png"
        subprocess.run(["screencapture", "-x", "-m", str(out)], check=True, timeout=15)
        src = CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(str(out)), None)
        image = CGImageSourceCreateImageAtIndex(src, 0, None)
        return ImageShot(image, screen_height_pts)


def capture_screencapturekit(screen_height_pts: float) -> Shot:
    from ScreenCaptureKit import (
        SCContentFilter,
        SCScreenshotManager,
        SCShareableContent,
        SCStreamConfiguration,
    )

    from cluelee.overlay.render import spin_runloop

    def wait(box: list[Any], what: str) -> Any:
        deadline = time.monotonic() + 15
        while not box and time.monotonic() < deadline:
            spin_runloop(0.02)
        if not box:
            raise TimeoutError(what)
        value, error = box[0]
        if error is not None:
            raise RuntimeError(f"{what}: {error}")
        return value

    content_box: list[Any] = []
    SCShareableContent.getShareableContentWithCompletionHandler_(
        lambda content, error: content_box.append((content, error))
    )
    content = wait(content_box, "SCShareableContent")
    display = content.displays()[0]
    filt = SCContentFilter.alloc().initWithDisplay_excludingWindows_(display, [])
    cfg = SCStreamConfiguration.alloc().init()
    cfg.setWidth_(display.width() * 2)
    cfg.setHeight_(display.height() * 2)
    image_box: list[Any] = []
    SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_(
        filt, cfg, lambda image, error: image_box.append((image, error))
    )
    return ImageShot(wait(image_box, "SCScreenshotManager"), screen_height_pts)


def _show_test_windows(
    options: OverlayOptions, overlay_rect: Rect, control_rect: Rect
) -> list[Any]:
    """Magenta overlay-class window at `overlay_rect`; ordinary magenta window at control."""
    from AppKit import (
        NSBackingStoreBuffered,
        NSColor,
        NSScreenSaverWindowLevel,
        NSWindow,
        NSWindowStyleMaskBorderless,
    )
    from Foundation import NSMakeRect

    from cluelee.overlay.render import WebOverlay, eval_js_sync

    overlay = WebOverlay(options, lambda f: f())
    overlay.window.panel.setFrame_display_(NSMakeRect(*overlay_rect), True)
    overlay.window.panel.setAlphaValue_(1.0)
    eval_js_sync(overlay.view, 'setTestCard("#ff00ff")')
    overlay.show()

    control = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        NSMakeRect(*control_rect), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
    )
    control.setBackgroundColor_(NSColor.colorWithSRGBRed_green_blue_alpha_(1, 0, 1, 1))
    control.setLevel_(NSScreenSaverWindowLevel)
    control.setReleasedWhenClosed_(False)
    control.orderFrontRegardless()
    return [overlay, control]


@app.command("verify-hidden")
def verify_hidden(ctx: typer.Context) -> None:
    """Check the overlay is absent from fresh screen captures (needs Screen Recording)."""
    from AppKit import NSScreen
    from Quartz import CGPreflightScreenCaptureAccess

    from cluelee.overlay.render import spin_runloop

    if not CGPreflightScreenCaptureAccess():
        typer.echo(
            "FAIL Screen Recording permission missing for this terminal "
            "(System Settings > Privacy & Security > Screen Recording)",
            err=True,
        )
        raise typer.Exit(2)

    ensure_accessory_app()
    screen = NSScreen.mainScreen().frame()
    options = OverlayOptions(width=200, max_height=150, hide_from_capture=True)
    overlay_rect: Rect = (100.0, screen.size.height - 300.0, 200.0, 150.0)
    control_rect: Rect = (400.0, screen.size.height - 300.0, 200.0, 150.0)
    keepalive = _show_test_windows(options, overlay_rect, control_rect)
    spin_runloop(1.0)  # let the compositor present the windows

    height = float(screen.size.height)
    captures: dict[str, CaptureFn] = {
        "screencapture": lambda: capture_screencapture(height),
        "ScreenCaptureKit": lambda: capture_screencapturekit(height),
    }
    results = evaluate_captures(captures, overlay_rect, control_rect)
    del keepalive
    for r in results:
        state = "hidden" if r.hidden else "VISIBLE IN CAPTURE"
        trust = "" if r.control_visible else " (capture invalid: control window missing)"
        typer.echo(f"{r.path}: {state}; {r.detail}{trust}")
    code = exit_code(results)
    typer.echo("verify-hidden: PASS" if code == 0 else f"verify-hidden: FAIL (exit {code})")
    raise typer.Exit(code)
