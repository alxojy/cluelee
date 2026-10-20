from pathlib import Path

import pytest
from typer.testing import CliRunner

from cluelee import config
from cluelee.cli import app
from cluelee.config import ConfigError, load_config

ROOT = Path(__file__).parent.parent


def write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "config.toml"
    p.write_text(body)
    return p


def test_no_file_uses_defaults(tmp_path: Path) -> None:
    s = load_config(tmp_path / "missing.toml")
    assert s.llm.model == "anthropic/claude-sonnet-5-5"
    assert s.privacy.save_sessions is False


def test_env_overrides_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = write(tmp_path, '[llm]\nmodel = "anthropic/claude-sonnet-5-5"\n')
    monkeypatch.setenv("CLUELEE_LLM__MODEL", "deepseek/deepseek-chat")
    assert load_config(p).llm.model == "deepseek/deepseek-chat"


def test_local_model_needs_no_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = write(tmp_path, '[llm]\nmodel = "ollama/llama3.3"\napi_base = "http://localhost:11434"\n')
    s = load_config(p)
    assert s.llm.api_base == "http://localhost:11434"
    assert config.secret_status(s) == "not required"


def test_unknown_engine(tmp_path: Path) -> None:
    p = write(tmp_path, '[transcription]\nengine = "foo"\n')
    with pytest.raises(ConfigError) as e:
        load_config(p)
    msg = str(e.value)
    assert "transcription.engine" in msg and "'foo'" in msg and "mlx-whisper" in msg


def test_feature_sections(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = write(
        tmp_path,
        '[transcription]\nengine = "deepgram"\n'
        "[audio]\nmic_enabled = false\n"
        '[hotkeys]\nbrightness_down = "clear"\n'
        '[hotkeys.chords]\nanswer = ""\n'
        '[screen]\nmode = "ocr"\n'
        '[answer]\nprofile = "interview"\n',
    )
    monkeypatch.setenv("CLUELEE_HOTKEYS__CHORDS__QUIT", "cmd+alt+q")
    s = load_config(p)
    assert s.transcription.engine == "deepgram"
    assert s.audio.mic_enabled is False
    assert s.hotkeys.brightness_up == "answer" and s.hotkeys.brightness_down == "clear"
    assert s.hotkeys.chords.answer == "" and s.hotkeys.chords.quit == "cmd+alt+q"
    assert s.screen.mode == "ocr" and s.answer.profile == "interview"


def test_unknown_key_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="overlay.opaque"):
        load_config(write(tmp_path, "[overlay]\nopaque = 1\n"))


def test_api_key_in_file_rejected(tmp_path: Path) -> None:
    p = write(tmp_path, '[llm]\napi_key = "sk-abc"\n')
    with pytest.raises(ConfigError, match="cluelee secrets set"):
        load_config(p)


def test_secret_status(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config.keyring, "get_password", lambda *_: None)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    s = load_config(Path("/nonexistent.toml"))
    s.llm.model = "deepseek/deepseek-chat"
    assert config.secret_status(s) == "missing"
    monkeypatch.setattr(config.keyring, "get_password", lambda *_: "k")
    assert config.secret_status(s) == "set (keychain)"
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-secret")
    assert config.secret_status(s) == "set (env)"


def test_example_loads() -> None:
    load_config(ROOT / "config.example.toml")


def test_config_show_redacted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLUELEE_LLM__MODEL", "deepseek/deepseek-chat")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-supersecret")
    r = CliRunner().invoke(app, ["--config", str(tmp_path / "none.toml"), "config", "show"])
    assert r.exit_code == 0
    assert "deepseek/deepseek-chat" in r.output
    assert "set (env)" in r.output
    assert "sk-supersecret" not in r.output


def test_config_show_bad_config_exits(tmp_path: Path) -> None:
    p = write(tmp_path, '[transcription]\nengine = "foo"\n')
    r = CliRunner().invoke(app, ["--config", str(p), "config", "show"])
    assert r.exit_code == 1


def test_run_and_doctor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # doctor checks from feature packages must not depend on this machine's permissions
    monkeypatch.setattr("cluelee.trigger.permissions.accessibility_trusted", lambda: True)
    base = ["--config", str(tmp_path / "none.toml")]
    assert "not wired yet" in CliRunner().invoke(app, [*base, "run"]).output
    assert CliRunner().invoke(app, [*base, "doctor"]).exit_code == 0
