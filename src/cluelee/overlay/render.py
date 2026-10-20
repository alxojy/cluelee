"""`Overlay` port implementation: a WKWebView inside the stealth panel renders Markdown."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from Foundation import NSURL, NSDate, NSRunLoop
from WebKit import WKWebView, WKWebViewConfiguration

from cluelee.overlay.panel import CallOnMain, OverlayOptions, OverlayWindow

log = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).parent / "assets"
HTML_PATH = ASSETS_DIR / "overlay.html"


def js_call(fn: str, *args: object) -> str:
    """A JS call expression whose arguments are JSON literals.

    `ensure_ascii` escapes U+2028/2029 and every non-ASCII char; `<`/`>`/`&` are escaped too
    so the string is inert even if it ever ends up inside an HTML context.
    """
    parts = []
    for a in args:
        lit = json.dumps(a, ensure_ascii=True)
        parts.append(lit.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))
    return f"{fn}({', '.join(parts)})"


def spin_runloop(seconds: float) -> None:
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))


def make_web_view(frame: Any) -> Any:
    view = WKWebView.alloc().initWithFrame_configuration_(
        frame, WKWebViewConfiguration.alloc().init()
    )
    view.setValue_forKey_(False, "drawsBackground")  # transparent over the HUD material
    return view


def load_page(view: Any, timeout: float = 10.0) -> None:
    """Load overlay.html and block (spinning the run loop) until it finished loading."""
    url = NSURL.fileURLWithPath_(str(HTML_PATH))
    view.loadFileURL_allowingReadAccessToURL_(url, NSURL.fileURLWithPath_(str(ASSETS_DIR)))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        spin_runloop(0.02)
        if not view.isLoading() and eval_js_sync(view, "typeof appendChunk") == "function":
            return
    raise TimeoutError("overlay.html did not finish loading")


def eval_js_sync(view: Any, script: str, timeout: float = 5.0) -> Any:
    """Evaluate `script` and return its result; main thread only (spins the run loop)."""
    box: list[Any] = []

    def done(result: Any, error: Any) -> None:
        box.append((result, error))

    view.evaluateJavaScript_completionHandler_(script, done)
    deadline = time.monotonic() + timeout
    while not box and time.monotonic() < deadline:
        spin_runloop(0.01)
    if not box:
        raise TimeoutError(f"JavaScript did not finish: {script[:60]}")
    result, error = box[0]
    if error is not None:
        raise RuntimeError(f"JavaScript error: {error}")
    return result


class WebOverlay:
    """Implements `cluelee.core.ports.Overlay`; safe to call from any thread."""

    def __init__(
        self,
        options: OverlayOptions,
        call_on_main: CallOnMain,
        model: str = "",
        window: OverlayWindow | None = None,
    ) -> None:
        self._call_on_main = call_on_main
        self._model = model
        self.window = window or OverlayWindow(options, call_on_main)
        self.view = make_web_view(self.window.effect_view.bounds())
        self.window.add_content_view(self.view)
        self.window.set_js_runner(self._evaluate)
        load_page(self.view)
        self._evaluate(js_call("setFontSize", options.font_size))

    def _evaluate(self, script: str) -> None:
        self.view.evaluateJavaScript_completionHandler_(script, None)

    def _js(self, fn: str, *args: object) -> None:
        script = js_call(fn, *args)
        self._call_on_main(lambda: self._evaluate(script))

    # -- Overlay port ---------------------------------------------------------------------

    def show(self) -> None:
        self.window.show()

    def hide(self) -> None:
        self.window.hide()

    def toggle(self) -> None:
        self.window.toggle()

    def scroll(self, direction: Literal["up", "down"]) -> None:
        self.window.scroll(direction)

    def set_status(self, text: str) -> None:
        self._js("setStatus", text, self._model, False)

    def set_error(self, text: str) -> None:
        self._js("setStatus", text, self._model, True)

    def begin_answer(self) -> None:
        self._js("beginAnswer")

    def append(self, text: str) -> None:
        self._js("appendChunk", text)

    def end_answer(self) -> None:
        self._js("endAnswer")

    # -- transcript (optional capability, not part of the frozen `Overlay` port) -----------

    def add_transcript(self, who: str, text: str) -> None:
        self._js("addTranscript", who, text)

    def clear_transcript(self) -> None:
        self._js("clearTranscript")

    def toggle_transcript(self) -> None:
        self._js("toggleTranscript")


def run_on_main_default() -> Callable[[Callable[[], None]], None]:
    from PyObjCTools import AppHelper

    return AppHelper.callAfter  # type: ignore[no-any-return]
