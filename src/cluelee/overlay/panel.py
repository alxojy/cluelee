"""The stealth NSPanel: capture-excluded, non-activating, on top across Spaces."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSBackingStoreBuffered,
    NSColor,
    NSFloatingWindowLevel,
    NSPanel,
    NSScreen,
    NSScreenSaverWindowLevel,
    NSView,
    NSVisualEffectBlendingModeBehindWindow,
    NSVisualEffectMaterialHUDWindow,
    NSVisualEffectStateActive,
    NSVisualEffectView,
    NSWindowBelow,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorStationary,
    NSWindowSharingNone,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
)
from Foundation import NSMakeRect, NSObject, NSUserDefaults

from cluelee.config import OverlayConfig

log = logging.getLogger(__name__)

ORIGIN_DEFAULTS_KEY = "com.cluelee.overlay.origin"
STATUS_LINE_HEIGHT = 28.0
SCREEN_MARGIN = 20.0

CallOnMain = Callable[[Callable[[], None]], None]
Rect = tuple[float, float, float, float]  # x, y, width, height (Cocoa coordinates)
Point = tuple[float, float]
Level = Literal["floating", "screensaver"]


@dataclass(frozen=True)
class OverlayOptions:
    opacity: float = 0.9
    width: int = 420
    max_height: int = 600
    font_size: int = 14
    click_through: bool = False
    level: Level = "screensaver"
    hide_from_capture: bool = True  # not user-configurable; tests/debugging only

    @classmethod
    def from_settings(cls, section: OverlayConfig) -> OverlayOptions:
        return cls(
            opacity=section.opacity,
            width=section.width,
            max_height=section.max_height,
            font_size=section.font_size,
            click_through=section.click_through,
            level=section.level,
        )


class OriginStore(Protocol):
    def load(self) -> Point | None: ...

    def save(self, origin: Point) -> None: ...


class DefaultsOriginStore:
    """Persists the origin in NSUserDefaults as "x,y"."""

    def load(self) -> Point | None:
        raw = NSUserDefaults.standardUserDefaults().stringForKey_(ORIGIN_DEFAULTS_KEY)
        if not raw:
            return None
        try:
            x, y = (float(p) for p in str(raw).split(","))
        except ValueError:
            return None
        return (x, y)

    def save(self, origin: Point) -> None:
        NSUserDefaults.standardUserDefaults().setObject_forKey_(
            f"{origin[0]},{origin[1]}", ORIGIN_DEFAULTS_KEY
        )


def default_origin(size: tuple[float, float], main_screen: Rect) -> Point:
    """Top-right of `main_screen` (a visible frame)."""
    x, y, w, h = main_screen
    return (x + w - size[0] - SCREEN_MARGIN, y + h - size[1] - SCREEN_MARGIN)


def clamp_origin(origin: Point | None, size: tuple[float, float], screens: Sequence[Rect]) -> Point:
    """Return `origin` moved fully onto the screen it overlaps most.

    `screens` are visible frames with the main screen first. A window that overlaps no screen
    (its monitor was disconnected) goes to the main screen's top-right.
    """
    main = screens[0]
    if origin is None:
        return default_origin(size, main)
    w, h = size

    def overlap(screen: Rect) -> float:
        sx, sy, sw, sh = screen
        dx = min(origin[0] + w, sx + sw) - max(origin[0], sx)
        dy = min(origin[1] + h, sy + sh) - max(origin[1], sy)
        return max(0.0, dx) * max(0.0, dy)

    best = max(screens, key=overlap)
    if overlap(best) == 0.0:
        return default_origin(size, main)
    sx, sy, sw, sh = best
    return (max(sx, min(origin[0], sx + sw - w)), max(sy, min(origin[1], sy + sh - h)))


def ensure_accessory_app() -> Any:
    """No Dock icon, not in ⌘⇥, no Mission Control entry."""
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    return app


class OverlayPanel(NSPanel):  # type: ignore[misc]
    def canBecomeKeyWindow(self) -> bool:
        return False

    def canBecomeMainWindow(self) -> bool:
        return False


class _DragHandle(NSView):  # type: ignore[misc]
    """Transparent strip over the status line; dragging it moves the (non-key) panel."""

    def mouseDownCanMoveWindow(self) -> bool:
        return True


class _MoveObserver(NSObject):  # type: ignore[misc]
    def initWithCallback_(self, callback: Callable[[], None]) -> Any:
        self = objc.super(_MoveObserver, self).init()
        if self is None:
            return None
        self._callback = callback
        return self

    def windowDidMove_(self, _notification: object) -> None:
        self._callback()


def _screen_frames() -> list[Rect]:
    frames: list[Rect] = []
    for screen in NSScreen.screens():
        f = screen.visibleFrame()
        frames.append((f.origin.x, f.origin.y, f.size.width, f.size.height))
    return frames


class OverlayWindow:
    """Owns the NSPanel and its content view. Every public method hops to the main thread."""

    def __init__(
        self,
        options: OverlayOptions,
        call_on_main: CallOnMain,
        origin_store: OriginStore | None = None,
        screen_frames: Callable[[], list[Rect]] = _screen_frames,
    ) -> None:
        self.options = options
        self._call_on_main = call_on_main
        self._origin_store: OriginStore = origin_store or DefaultsOriginStore()
        self._screen_frames = screen_frames
        self._visible = False
        self._restoring = False
        self._js_runner: Callable[[str], None] | None = None
        self.panel: Any = None
        self.effect_view: Any = None
        self._observer: Any = None
        self._build()

    # -- construction (main thread) -------------------------------------------------------

    def _build(self) -> None:
        o = self.options
        size = (float(o.width), float(o.max_height))
        ensure_accessory_app()
        style = NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel
        panel = OverlayPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, *size), style, NSBackingStoreBuffered, False
        )
        if o.hide_from_capture:
            panel.setSharingType_(NSWindowSharingNone)
        panel.setLevel_(
            NSScreenSaverWindowLevel if o.level == "screensaver" else NSFloatingWindowLevel
        )
        panel.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorFullScreenAuxiliary
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        panel.setHidesOnDeactivate_(False)
        panel.setBecomesKeyOnlyIfNeeded_(True)
        panel.setOpaque_(False)
        panel.setBackgroundColor_(NSColor.clearColor())
        panel.setHasShadow_(False)
        panel.setMovableByWindowBackground_(True)
        panel.setReleasedWhenClosed_(False)
        panel.setAlphaValue_(o.opacity)
        panel.setIgnoresMouseEvents_(o.click_through)

        effect = NSVisualEffectView.alloc().initWithFrame_(NSMakeRect(0, 0, *size))
        effect.setMaterial_(NSVisualEffectMaterialHUDWindow)
        effect.setBlendingMode_(NSVisualEffectBlendingModeBehindWindow)
        effect.setState_(NSVisualEffectStateActive)
        effect.setWantsLayer_(True)
        effect.layer().setCornerRadius_(12.0)
        effect.layer().setMasksToBounds_(True)
        panel.setContentView_(effect)

        self.panel = panel
        self.effect_view = effect
        self.add_drag_handle()
        self._place(self._origin_store.load())

        self._observer = _MoveObserver.alloc().initWithCallback_(self._on_moved)
        panel.setDelegate_(self._observer)

    def add_drag_handle(self) -> None:
        o = self.options
        handle = _DragHandle.alloc().initWithFrame_(
            NSMakeRect(0, o.max_height - STATUS_LINE_HEIGHT, o.width, STATUS_LINE_HEIGHT)
        )
        handle.setAutoresizingMask_(2 | 8)  # width-sizable, min-Y margin (pinned to top)
        self.effect_view.addSubview_(handle)

    def _size(self) -> tuple[float, float]:
        return (float(self.options.width), float(self.options.max_height))

    def _place(self, saved: Point | None) -> None:
        screens = self._screen_frames()
        if not screens:
            return
        x, y = clamp_origin(saved, self._size(), screens)
        self._restoring = True
        try:
            self.panel.setFrameOrigin_((x, y))
        finally:
            self._restoring = False

    def _on_moved(self) -> None:
        if self._restoring:
            return
        origin = self.panel.frame().origin
        self._origin_store.save((origin.x, origin.y))

    # -- public API (any thread) ----------------------------------------------------------

    @property
    def visible(self) -> bool:
        return self._visible

    def show(self) -> None:
        self._call_on_main(self._show)

    def hide(self) -> None:
        self._call_on_main(self._hide)

    def toggle(self) -> None:
        self._call_on_main(lambda: self._hide() if self._visible else self._show())

    def scroll(self, direction: Literal["up", "down"]) -> None:
        self._call_on_main(lambda: self.run_js(f"scrollPage({direction!r})"))

    def set_js_runner(self, runner: Callable[[str], None]) -> None:
        self._js_runner = runner

    def run_js(self, script: str) -> None:
        if self._js_runner is None:
            log.debug("run_js without a web view", extra={"script": script[:60]})
            return
        self._js_runner(script)

    def add_content_view(self, view: Any) -> None:
        """Insert `view` below the drag handle, filling the panel."""
        view.setFrame_(self.effect_view.bounds())
        view.setAutoresizingMask_(2 | 16)  # width- and height-sizable
        self.effect_view.addSubview_positioned_relativeTo_(view, NSWindowBelow, None)

    # -- main-thread bodies ---------------------------------------------------------------

    def _show(self) -> None:
        self._visible = True
        self.panel.orderFrontRegardless()  # never makeKeyAndOrderFront: no focus change

    def _hide(self) -> None:
        self._visible = False
        self.panel.orderOut_(None)
