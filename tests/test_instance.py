import shutil
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cluelee import app as app_module
from cluelee.app import AlreadyRunning, InstanceLock, send_stop
from cluelee.cli import app


@pytest.fixture
def short_dir() -> Iterator[Path]:
    # AF_UNIX paths are limited to ~104 bytes, which pytest's tmp_path can exceed.
    d = Path(tempfile.mkdtemp(prefix="cl-", dir="/tmp"))
    yield d
    shutil.rmtree(d, ignore_errors=True)


def test_second_instance_is_refused(short_dir: Path):
    first, second = InstanceLock(short_dir), InstanceLock(short_dir)
    first.acquire(lambda: None)
    try:
        with pytest.raises(AlreadyRunning, match="already running"):
            second.acquire(lambda: None)
    finally:
        first.release()
    second.acquire(lambda: None)  # the lock is free again after release
    second.release()


def test_stop_asks_running_instance_to_quit(short_dir: Path):
    quit_called = threading.Event()
    lock = InstanceLock(short_dir)
    lock.acquire(quit_called.set)
    try:
        assert send_stop(short_dir) is True
        assert quit_called.wait(2)
    finally:
        lock.release()


def test_stop_without_instance_returns_false(short_dir: Path):
    assert send_stop(short_dir) is False


def test_stale_socket_is_replaced(short_dir: Path):
    (short_dir / "cluelee.sock").write_text("stale")
    lock = InstanceLock(short_dir)
    lock.acquire(lambda: None)
    lock.release()


def test_cli_stop_reports_not_running(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(app_module, "send_stop", lambda: False)
    result = CliRunner().invoke(app, ["stop"])
    assert result.exit_code == 1
    assert "not running" in result.output


def test_cli_stop_success(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(app_module, "send_stop", lambda: True)
    result = CliRunner().invoke(app, ["stop"])
    assert result.exit_code == 0


def test_cli_run_refuses_second_instance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    seen: list[bool] = []

    def fake_run(settings: object, echo: bool = False) -> int:
        seen.append(echo)
        return 1

    monkeypatch.setattr(app_module, "run", fake_run)
    result = CliRunner().invoke(app, ["--config", str(tmp_path / "none.toml"), "run", "--echo"])
    assert result.exit_code == 1
    assert seen == [True]


def test_run_uses_full_event_loop_and_keeps_onboarding_controller(
    monkeypatch: pytest.MonkeyPatch, short_dir: Path
):
    """Regression: the console loop never dispatches window events (dead onboarding buttons)."""
    from unittest.mock import MagicMock

    from PyObjCTools import AppHelper

    from cluelee import onboarding
    from cluelee.config import Settings

    full, console = MagicMock(), MagicMock()
    monkeypatch.setattr(AppHelper, "runEventLoop", full)
    monkeypatch.setattr(AppHelper, "runConsoleEventLoop", console)
    monkeypatch.setattr(AppHelper, "installMachInterrupt", MagicMock())
    monkeypatch.setattr("PyObjCTools.MachSignals.signal", MagicMock())
    monkeypatch.setattr("cluelee.overlay.panel.ensure_accessory_app", MagicMock())
    monkeypatch.setattr(app_module, "set_launch_at_login", MagicMock())
    steps = [onboarding.Step("a", "A", "", "", lambda: False, lambda: None)]
    monkeypatch.setattr(onboarding, "missing_steps", lambda settings: steps)
    shown = MagicMock(return_value=object())
    monkeypatch.setattr(onboarding, "show_onboarding", shown)

    assert app_module.run(Settings(), support_dir=short_dir) == 0

    full.assert_called_once()
    console.assert_not_called()
    shown.assert_called_once()
