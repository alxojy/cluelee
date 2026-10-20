from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
from AppKit import (
    NSScreenSaverWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorIgnoresCycle,
    NSWindowCollectionBehaviorStationary,
    NSWindowSharingNone,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
)

from cluelee.overlay.panel import (
    OverlayOptions,
    OverlayWindow,
    Point,
    Rect,
    clamp_origin,
    ensure_accessory_app,
)

MAIN: Rect = (0, 0, 1440, 875)
EXTERNAL: Rect = (1440, 0, 1920, 1080)
SIZE = (420.0, 360.0)


class MemoryStore:
    def __init__(self, origin: Point | None = None) -> None:
        self.origin = origin

    def load(self) -> Point | None:
        return self.origin

    def save(self, origin: Point) -> None:
        self.origin = origin


class Recorder:
    """A `call_on_main` that records and runs the work inline."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, fn: Callable[[], None]) -> None:
        self.calls += 1
        fn()


@pytest.fixture
def window() -> Iterator[tuple[OverlayWindow, Recorder, MemoryStore]]:
    rec, store = Recorder(), MemoryStore()
    w = OverlayWindow(OverlayOptions(), rec, store, lambda: [MAIN])
    yield w, rec, store
    w.panel.close()


def test_panel_is_stealthy_and_non_activating(
    window: tuple[OverlayWindow, Recorder, MemoryStore],
) -> None:
    panel = window[0].panel
    assert panel.sharingType() == NSWindowSharingNone
    style = panel.styleMask()
    assert style & NSWindowStyleMaskNonactivatingPanel
    assert style == NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel
    assert panel.level() == NSScreenSaverWindowLevel
    expected = (
        NSWindowCollectionBehaviorCanJoinAllSpaces
        | NSWindowCollectionBehaviorFullScreenAuxiliary
        | NSWindowCollectionBehaviorStationary
        | NSWindowCollectionBehaviorIgnoresCycle
    )
    assert panel.collectionBehavior() & expected == expected
    assert panel.canBecomeKeyWindow() is False
    assert panel.canBecomeMainWindow() is False
    assert panel.hidesOnDeactivate() is False
    assert panel.becomesKeyOnlyIfNeeded() is True
    assert panel.isOpaque() is False


def test_accessory_activation_policy() -> None:
    from AppKit import NSApplicationActivationPolicyAccessory

    assert ensure_accessory_app().activationPolicy() == NSApplicationActivationPolicyAccessory


def test_options_apply(window: tuple[OverlayWindow, Recorder, MemoryStore]) -> None:
    w = window[0]
    assert w.panel.alphaValue() == pytest.approx(0.9)
    assert w.panel.ignoresMouseEvents() is False
    click = OverlayWindow(
        OverlayOptions(click_through=True, level="floating"),
        Recorder(),
        MemoryStore(),
        lambda: [MAIN],
    )
    try:
        assert click.panel.ignoresMouseEvents() is True
        assert click.panel.level() != NSScreenSaverWindowLevel
    finally:
        click.panel.close()


def test_hide_from_capture_false_leaves_sharing_default() -> None:
    w = OverlayWindow(
        OverlayOptions(hide_from_capture=False), Recorder(), MemoryStore(), lambda: [MAIN]
    )
    try:
        assert w.panel.sharingType() != NSWindowSharingNone
    finally:
        w.panel.close()


def test_show_hide_toggle_go_through_call_on_main(
    window: tuple[OverlayWindow, Recorder, MemoryStore],
) -> None:
    w, rec, _ = window
    w.show()
    assert w.visible and rec.calls == 1
    w.toggle()
    assert not w.visible and rec.calls == 2
    w.toggle()
    assert w.visible and rec.calls == 3
    w.hide()
    assert not w.visible and rec.calls == 4


def test_scroll_goes_through_call_on_main(
    window: tuple[OverlayWindow, Recorder, MemoryStore],
) -> None:
    w, rec, _ = window
    scripts: list[str] = []
    w.set_js_runner(scripts.append)
    w.scroll("down")
    w.scroll("up")
    assert rec.calls == 2
    assert scripts == ["scrollPage('down')", "scrollPage('up')"]


def test_moving_the_panel_persists_origin(
    window: tuple[OverlayWindow, Recorder, MemoryStore],
) -> None:
    w, _, store = window
    w.panel.setFrameOrigin_((50.0, 60.0))
    w._on_moved()  # NSWindowDidMove is delivered by the run loop; invoke the handler directly
    assert store.origin == (50.0, 60.0)


def test_restores_saved_origin() -> None:
    w = OverlayWindow(OverlayOptions(), Recorder(), MemoryStore((30.0, 40.0)), lambda: [MAIN])
    try:
        o = w.panel.frame().origin
        assert (o.x, o.y) == (30.0, 40.0)
    finally:
        w.panel.close()


# -- clamp_origin -------------------------------------------------------------------------


def test_clamp_no_saved_origin_is_top_right_of_main() -> None:
    assert clamp_origin(None, SIZE, [MAIN]) == (1440 - 420 - 20, 875 - 360 - 20)


def test_clamp_keeps_valid_origin() -> None:
    assert clamp_origin((100.0, 100.0), SIZE, [MAIN]) == (100.0, 100.0)


def test_clamp_pulls_partially_offscreen_window_in() -> None:
    assert clamp_origin((1300.0, 800.0), SIZE, [MAIN]) == (1440 - 420, 875 - 360)
    assert clamp_origin((-200.0, -100.0), SIZE, [MAIN]) == (0.0, 0.0)


def test_clamp_disconnected_monitor_falls_back_to_main() -> None:
    saved = (2000.0, 300.0)  # was on EXTERNAL
    assert clamp_origin(saved, SIZE, [MAIN]) == clamp_origin(None, SIZE, [MAIN])
    assert clamp_origin(saved, SIZE, [MAIN, EXTERNAL]) == saved


def test_clamp_window_larger_than_screen() -> None:
    assert clamp_origin((5.0, 5.0), (2000.0, 2000.0), [MAIN]) == (0.0, 0.0)
