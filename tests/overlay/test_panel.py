from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import MagicMock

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
    JsonPositionStore,
    OverlayOptions,
    OverlayWindow,
    Rect,
    SavedPosition,
    Screen,
    _DragHandle,
    clamp_origin,
    ensure_accessory_app,
    resolve_origin,
)

MAIN: Rect = (0, 0, 1440, 875)
EXTERNAL: Rect = (1440, 0, 1920, 1080)
SIZE = (420.0, 360.0)


BUILTIN = Screen(1, (0, 0, 1470, 932), builtin=True)  # user's layout: external ABOVE built-in
EXTERNAL_ABOVE = Screen(2, (-942, 956, 3440, 1415))
USER_SCREENS = [BUILTIN, EXTERNAL_ABOVE]
MAIN_SCREEN = Screen(1, MAIN, builtin=True)


class MemoryStore:
    def __init__(self, position: SavedPosition | None = None) -> None:
        self.position = position

    @property
    def origin(self) -> tuple[float, float] | None:
        return self.position.origin if self.position else None

    def load(self) -> SavedPosition | None:
        return self.position

    def save(self, position: SavedPosition) -> None:
        self.position = position

    def clear(self) -> None:
        self.position = None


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
    w = OverlayWindow(OverlayOptions(), rec, store, lambda: [MAIN_SCREEN])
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
        lambda: [MAIN_SCREEN],
    )
    try:
        assert click.panel.ignoresMouseEvents() is True
        assert click.panel.level() != NSScreenSaverWindowLevel
    finally:
        click.panel.close()


def test_hide_from_capture_false_leaves_sharing_default() -> None:
    w = OverlayWindow(
        OverlayOptions(hide_from_capture=False), Recorder(), MemoryStore(), lambda: [MAIN_SCREEN]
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
    w = OverlayWindow(
        OverlayOptions(),
        Recorder(),
        MemoryStore(SavedPosition((30.0, 40.0), 1)),
        lambda: [MAIN_SCREEN],
    )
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


# -- display choice and saved positions ---------------------------------------------------


def test_default_placement_builtin_even_when_external_is_main() -> None:
    screens = [EXTERNAL_ABOVE, BUILTIN]  # external listed first (main)
    assert resolve_origin(None, SIZE, screens, "builtin") == (1470 - 420 - 20, 932 - 360 - 20)
    assert resolve_origin(None, SIZE, screens, "main") == (
        -942 + 3440 - 420 - 20,
        956 + 1415 - 360 - 20,
    )


def test_builtin_falls_back_to_main_without_builtin() -> None:
    ext = Screen(2, (0, 0, 1000, 800))
    assert resolve_origin(None, SIZE, [ext], "builtin") == (1000 - 440, 800 - 380)


def test_pointer_display() -> None:
    assert resolve_origin(None, SIZE, USER_SCREENS, "pointer", (0.0, 1000.0)) == (
        -942 + 3440 - 440,
        956 + 1415 - 380,
    )
    assert resolve_origin(None, SIZE, USER_SCREENS, "pointer", (10.0, 10.0))[0] == 1470 - 440


def test_saved_position_on_connected_display_is_honoured() -> None:
    saved = SavedPosition((100.0, 1000.0), 2)
    assert resolve_origin(saved, SIZE, USER_SCREENS, "builtin") == (100.0, 1000.0)


def test_saved_position_on_missing_display_uses_chosen_display() -> None:
    saved = SavedPosition((100.0, 1000.0), 99)
    assert resolve_origin(saved, SIZE, [BUILTIN], "builtin") == (1470 - 440, 932 - 380)


def test_saved_position_overlapping_no_screen_uses_chosen_display() -> None:
    saved = SavedPosition((9000.0, 9000.0), 1)
    assert resolve_origin(saved, SIZE, USER_SCREENS, "builtin") == (1470 - 440, 932 - 380)


# -- position store -----------------------------------------------------------------------


def test_json_store_round_trip_and_clear(tmp_path: Path) -> None:
    store = JsonPositionStore(tmp_path / "sub" / "overlay.json")
    assert store.load() is None
    store.save(SavedPosition((1.5, 2.5), 7))
    assert store.load() == SavedPosition((1.5, 2.5), 7)
    store.clear()
    assert store.load() is None
    store.clear()  # idempotent


def test_json_store_ignores_garbage(tmp_path: Path) -> None:
    path = tmp_path / "overlay.json"
    path.write_text("not json")
    assert JsonPositionStore(path).load() is None


def test_default_store_uses_isolated_support_dir(tmp_path: Path) -> None:
    w = OverlayWindow(OverlayOptions(), Recorder(), screens=lambda: [MAIN_SCREEN])
    try:
        w.panel.setFrameOrigin_((11.0, 12.0))
        w._on_moved()
        assert (tmp_path / "isolated-support" / "overlay.json").exists()
    finally:
        w.panel.close()


def test_move_saves_display_id(window: tuple[OverlayWindow, Recorder, MemoryStore]) -> None:
    w, _, store = window
    w.panel.setFrameOrigin_((50.0, 60.0))
    w._on_moved()
    assert store.position == SavedPosition((50.0, 60.0), 1)


# -- drag handle --------------------------------------------------------------------------


def test_mouse_down_starts_window_drag() -> None:
    handle = _DragHandle.alloc().initWithFrame_(((0, 0), (100, 28)))
    assert handle.mouseDownCanMoveWindow() is True
    window, event = MagicMock(), object()
    handle.window = lambda: window
    handle.mouseDown_(event)
    window.performWindowDragWithEvent_.assert_called_once_with(event)


def test_handle_sits_on_top_edge_above_content(
    window: tuple[OverlayWindow, Recorder, MemoryStore],
) -> None:
    from AppKit import NSView

    w = window[0]
    w.add_content_view(NSView.alloc().initWithFrame_(((0, 0), (10, 10))))
    subviews = list(w.effect_view.subviews())
    assert subviews[-1] is w.drag_handle
    f, bounds = w.drag_handle.frame(), w.effect_view.bounds()
    assert f.origin.y + f.size.height == bounds.size.height
    assert f.size.width == bounds.size.width
