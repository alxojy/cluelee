from pathlib import Path

import pytest
from typer.testing import CliRunner

from cluelee.core.fakes import FakeScreen
from cluelee.core.types import ScreenImage
from cluelee.screen import cli

FIXTURE = Path(__file__).parent.parent / "fixtures" / "code_screenshot.png"


def test_screen_test_with_fake_capturer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    shot = ScreenImage(image=FIXTURE.read_bytes(), width=900, height=200, display_id=1)
    monkeypatch.setattr(cli, "SCKScreenCapturer", lambda max_edge: FakeScreen(shot))
    out = tmp_path / "cap.jpg"
    result = CliRunner().invoke(cli.app, ["--out", str(out)])
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == shot.image
    assert "def total_price" in result.output
    assert "ms" in result.output


def test_screen_test_without_capture(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "SCKScreenCapturer", lambda max_edge: FakeScreen(None))
    result = CliRunner().invoke(cli.app, ["--out", str(tmp_path / "x.jpg")])
    assert result.exit_code == 1
