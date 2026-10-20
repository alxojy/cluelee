import pytest
from typer.testing import CliRunner

from cluelee import cli
from cluelee.cli import app
from cluelee.core.fakes import FakeLLM
from cluelee.core.types import DoctorCheck
from cluelee.flow import doctor


def run_doctor(monkeypatch: pytest.MonkeyPatch, checks: list[DoctorCheck], tmp_path):
    monkeypatch.setattr(cli, "_doctor_checks", lambda: checks)
    return CliRunner().invoke(app, ["--config", str(tmp_path / "none.toml"), "doctor"])


def test_doctor_all_green(monkeypatch: pytest.MonkeyPatch, tmp_path):
    result = run_doctor(monkeypatch, [DoctorCheck("a", lambda: (True, "fine"))], tmp_path)
    assert result.exit_code == 0
    assert "ok   config" in result.output
    assert "ok   a: fine" in result.output


def test_doctor_fails_non_zero(monkeypatch: pytest.MonkeyPatch, tmp_path):
    checks = [DoctorCheck("a", lambda: (True, "fine")), DoctorCheck("b", lambda: (False, "fix it"))]
    result = run_doctor(monkeypatch, checks, tmp_path)
    assert result.exit_code == 1
    assert "FAIL b: fix it" in result.output


def test_flow_checks_are_registered():
    names = [c.name for c in cli._doctor_checks()]
    assert {"llm", "speech engine", "brightness keys"} <= set(names)


def test_llm_check_reports_ttft():
    ok, detail = doctor.check_llm(lambda settings: FakeLLM(["ok"]))
    assert ok
    assert "first token in" in detail


def test_llm_check_reports_typed_failure():
    class Err(Exception):
        kind = "auth"
        message = "set ANTHROPIC_API_KEY"

    ok, detail = doctor.check_llm(lambda settings: FakeLLM(error=Err()))
    assert not ok
    assert detail == "auth: set ANTHROPIC_API_KEY"


def test_brightness_check_skipped_when_not_interactive():
    ok, detail = doctor.check_brightness_keys(interactive=False)
    assert ok
    assert "skipped" in detail


def test_stt_check_cloud_engine_needs_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CLUELEE_TRANSCRIPTION__ENGINE", "deepgram")
    monkeypatch.setenv("CLUELEE_SECRETS_FILE", "/nonexistent/secrets.ini")
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    monkeypatch.setattr("cluelee.config.get_secret", lambda p: (None, "missing"))
    monkeypatch.setattr(
        "cluelee.transcribe.engines.deepgram.get_secret", lambda p: (None, "missing"), raising=False
    )
    ok, detail = doctor.check_stt_engine()
    assert not ok
    assert "DEEPGRAM_API_KEY" in detail or "key" in detail.lower()
