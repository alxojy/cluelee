"""The stealth NSPanel: capture-excluded, non-activating, on top across Spaces."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSBackingStoreBuffered,
    NSColor,
    NSCursor,
    NSEvent,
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
from Quartz import CGDisplayIsBuiltin

from cluelee.config import OverlayConfig

log = logging.getLogger(__name__)

ORIGIN_DEFAULTS_KEY = "com.cluelee.overlay.origin"
POSITION_FILE = "overlay.json"
STATUS_LINE_HEIGHT = 28.0
SCREEN_MARGIN = 20.0

CallOnMain = Callable[[Callable[[], None]], None]
Rect = tuple[float, float, float, float]  # x, y, width, height (Cocoa coordinates)
Point = tuple[float, float]
Level = Literal["floating", "screensaver"]
DisplayChoice = Literal["builtin", "main", "pointer"]


@dataclass(frozen=True)
class OverlayOptions:
    opacity: float = 0.9
    width: int = 420
    max_height: int = 600
    font_size: int = 14
    click_through: bool = False
    level: Level = "screensaver"
    display: DisplayChoice = "builtin"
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
            display=section.display,
        )


@dataclass(frozen=True)
class Screen:
    display_id: int
    frame: Rect  # visibleFrame, Cocoa coordinates
    builtin: bool = False


@dataclass(frozen=True)
class SavedPosition:
    origin: Point
    display_id: int | None = None


class PositionStore(Protocol):
    def load(self) -> SavedPosition | None: ...

    def save(self, position: SavedPosition) -> None: ...

    def clear(self) -> None: ...


def support_dir() -> Path:
    """`~/Library/Application Support/Cluelee` (override with CLUELEE_SUPPORT_DIR for tests)."""
    override = os.environ.get("CLUELEE_SUPPORT_DIR")
    if override:
        return Path(override)
    return Path.home() / "Library" / "Application Support" / "Cluelee"


def remove_legacy_defaults() -> None:
    """Drop the origin once kept in NSUserDefaults (domain `python`, shared by every script)."""
    defaults = NSUserDefaults.standardUserDefaults()
    if defaults.objectForKey_(ORIGIN_DEFAULTS_KEY) is not None:
        defaults.removeObjectForKey_(ORIGIN_DEFAULTS_KEY)


class JsonPositionStore:
    """Persists {"x", "y", "display_id"} in `<support dir>/overlay.json`."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or support_dir() / POSITION_FILE

    def load(self) -> SavedPosition | None:
        try:
            data = json.loads(self.path.read_text())
            display = data.get("display_id")
            return SavedPosition(
                (float(data["x"]), float(data["y"])), int(display) if display is not None else None
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def save(self, position: SavedPosition) -> None:
        payload = {
            "x": position.origin[0],
            "y": position.origin[1],
            "display_id": position.display_id,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(payload))
        except OSError as e:
            log.warning("could not save overlay position: %s", e)

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)


def default_origin(size: tuple[float, float], main_screen: Rect) -> Point:
    """Top-right of `main_screen` (a visible frame)."""
    x, y, w, h = main_screen
    return (x + w - size[0] - SCREEN_MARGIN, y + h - size[1] - SCREEN_MARGIN)


def _overlap(origin: Point, size: tuple[float, float], screen: Rect) -> float:
    sx, sy, sw, sh = screen
    dx = min(origin[0] + size[0], sx + sw) - max(origin[0], sx)
    dy = min(origin[1] + size[1], sy + sh) - max(origin[1], sy)
    return max(0.0, dx) * max(0.0, dy)


def _clamp_to(origin: Point, size: tuple[float, float], screen: Rect) -> Point:
    sx, sy, sw, sh = screen
    return (max(sx, min(origin[0], sx + sw - size[0])), max(sy, min(origin[1], sy + sh - size[1])))


def clamp_origin(origin: Point | None, size: tuple[float, float], screens: Sequence[Rect]) -> Point:
    """Return `origin` moved fully onto the screen it overlaps most.

    `screens` are visible frames with the main screen first. A window that overlaps no screen
    (its monitor was disconnected) goes to the main screen's top-right.
    """
    main = screens[0]
    if origin is None:
        return default_origin(size, main)
    best = max(screens, key=lambda s: _overlap(origin, size, s))
    if _overlap(origin, size, best) == 0.0:
        return default_origin(size, main)
    return _clamp_to(origin, size, best)


def choose_screen(
    choice: DisplayChoice, screens: Sequence[Screen], pointer: Point | None
) -> Screen:
    """`screens` has the main screen first."""
    if choice == "builtin":
        for screen in screens:
            if screen.builtin:
                return screen
    elif choice == "pointer" and pointer is not None:
        for screen in screens:
            x, y, w, h = screen.frame
            if x <= pointer[0] < x + w and y <= pointer[1] < y + h:
                return screen
    return screens[0]


def resolve_origin(
    saved: SavedPosition | None,
    size: tuple[float, float],
    screens: Sequence[Screen],
    choice: DisplayChoice,
    pointer: Point | None = None,
) -> Point:
    """Where to put the panel: the saved spot if its display is still there, else `choice`."""
    if saved is not None:
        connected = {s.display_id for s in screens}
        if saved.display_id is None or saved.display_id in connected:
            best = max(screens, key=lambda s: _overlap(saved.origin, size, s.frame))
            if _overlap(saved.origin, size, best.frame) > 0.0:
                return _clamp_to(saved.origin, size, best.frame)
    return default_origin(size, choose_screen(choice, screens, pointer).frame)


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
    """Transparent strip over the status line; dragging it moves the (non-key) panel.

    `mouseDownCanMoveWindow` alone does not move a non-activating, non-key panel, so the drag
    is started explicitly.
    """

    def mouseDownCanMoveWindow(self) -> bool:
        return True

    def acceptsFirstMouse_(self, _event: object) -> bool:
        return True

    def mouseDown_(self, event: Any) -> None:
        window = self.window()
        if window is not None:
            window.performWindowDragWithEvent_(event)

    def resetCursorRects(self) -> None:
        self.addCursorRect_cursor_(self.bounds(), NSCursor.openHandCursor())


class _MoveObserver(NSObject):  # type: ignore[misc]
    def initWithCallback_(self, callback: Callable[[], None]) -> Any:
        self = objc.super(_MoveObserver, self).init()
        if self is None:
            return None
        self._callback = callback
        return self

    def windowDidMove_(self, _notification: object) -> None:
        self._callback()


def _screens() -> list[Screen]:
    screens: list[Screen] = []
    for screen in NSScreen.screens():
        f = screen.visibleFrame()
        number = int(screen.deviceDescription()["NSScreenNumber"])
        screens.append(
            Screen(
                number,
                (f.origin.x, f.origin.y, f.size.width, f.size.height),
                bool(CGDisplayIsBuiltin(number)),
            )
        )
    return screens


def _pointer_location() -> Point:
    p = NSEvent.mouseLocation()
    return (p.x, p.y)


class OverlayWindow:
    """Owns the NSPanel and its content view. Every public method hops to the main thread."""

    def __init__(
        self,
        options: OverlayOptions,
        call_on_main: CallOnMain,
        position_store: PositionStore | None = None,
        screens: Callable[[], list[Screen]] = _screens,
        pointer: Callable[[], Point] = _pointer_location,
    ) -> None:
        self.options = options
        self._call_on_main = call_on_main
        if position_store is None:
            remove_legacy_defaults()
            position_store = JsonPositionStore()
        self._store: PositionStore = position_store
        self._screens = screens
        self._pointer = pointer
        self._visible = False
        self._restoring = False
        self._js_runner: Callable[[str], None] | None = None
        self.panel: Any = None
        self.effect_view: Any = None
        self.drag_handle: Any = None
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
        self._place(self._store.load())

        self._observer = _MoveObserver.alloc().initWithCallback_(self._on_moved)
        panel.setDelegate_(self._observer)

    def add_drag_handle(self) -> None:
        bounds = self.effect_view.bounds()  # the panel's real size, not max_height
        handle = _DragHandle.alloc().initWithFrame_(
            NSMakeRect(
                0, bounds.size.height - STATUS_LINE_HEIGHT, bounds.size.width, STATUS_LINE_HEIGHT
            )
        )
        handle.setAutoresizingMask_(2 | 8)  # width-sizable, min-Y margin (pinned to top)
        self.effect_view.addSubview_(handle)  # added last: above the web view
        self.drag_handle = handle

    def _size(self) -> tuple[float, float]:
        return (float(self.options.width), float(self.options.max_height))

    def _place(self, saved: SavedPosition | None) -> None:
        screens = self._screens()
        if not screens:
            return
        x, y = resolve_origin(saved, self._size(), screens, self.options.display, self._pointer())
        self._restoring = True
        try:
            self.panel.setFrameOrigin_((x, y))
        finally:
            self._restoring = False

    def _on_moved(self) -> None:
        if self._restoring:
            return
        frame = self.panel.frame()
        origin = (frame.origin.x, frame.origin.y)
        size = (frame.size.width, frame.size.height)
        screens = self._screens()
        display = max(screens, key=lambda s: _overlap(origin, size, s.frame), default=None)
        self._store.save(SavedPosition(origin, display.display_id if display else None))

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
