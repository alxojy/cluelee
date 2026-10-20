from __future__ import annotations

import pytest
from typer.testing import CliRunner

from cluelee.cli import app
from cluelee.overlay.cli import (
    CaptureFn,
    PathResult,
    evaluate_captures,
    exit_code,
)
from cluelee.overlay.panel import Rect

OVERLAY: Rect = (100, 500, 200, 150)
CONTROL: Rect = (400, 500, 200, 150)


class FakeShot:
    def __init__(self, overlay: float, control: float) -> None:
        self._by_rect = {OVERLAY: overlay, CONTROL: control}

    def magenta_fraction(self, rect: Rect) -> float:
        return self._by_rect[rect]


def run(captures: dict[str, CaptureFn]) -> list[PathResult]:
    return evaluate_captures(captures, OVERLAY, CONTROL)


def test_all_paths_hidden_exits_zero() -> None:
    results = run({"a": lambda: FakeShot(0.0, 1.0), "b": lambda: FakeShot(0.0, 0.99)})
    assert [r.hidden for r in results] == [True, True]
    assert exit_code(results) == 0


def test_overlay_in_one_capture_fails() -> None:
    results = run({"a": lambda: FakeShot(0.0, 1.0), "b": lambda: FakeShot(0.95, 1.0)})
    assert [r.hidden for r in results] == [True, False]
    assert exit_code(results) == 1


def test_missing_control_window_makes_capture_untrustworthy() -> None:
    results = run({"a": lambda: FakeShot(0.0, 0.0)})
    assert exit_code(results) == 2


def test_capture_failure_is_reported_not_raised() -> None:
    def boom() -> FakeShot:
        raise RuntimeError("no permission")

    results = run({"a": boom})
    assert "no permission" in results[0].detail
    assert exit_code(results) == 2


def test_overlay_commands_are_mounted() -> None:
    out = CliRunner().invoke(app, ["overlay", "--help"]).output
    assert "demo" in out and "verify-hidden" in out


def test_verify_hidden_without_permission_exits_2(monkeypatch: pytest.MonkeyPatch) -> None:
    import Quartz

    monkeypatch.setattr(Quartz, "CGPreflightScreenCaptureAccess", lambda: False)
    result = CliRunner().invoke(app, ["overlay", "verify-hidden"])
    assert result.exit_code == 2
    assert "Screen Recording" in result.output


def test_reset_position_deletes_saved_file(tmp_path: pytest.TempPathFactory) -> None:
    from pathlib import Path

    from cluelee.overlay.panel import JsonPositionStore, SavedPosition

    store = JsonPositionStore()
    store.save(SavedPosition((1.0, 2.0), 3))
    result = CliRunner().invoke(app, ["overlay", "reset-position"])
    assert result.exit_code == 0, result.output
    assert "Deleted saved position" in result.output
    assert "Next launch" in result.output
    assert store.load() is None
    assert isinstance(store.path, Path)
