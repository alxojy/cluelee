from __future__ import annotations

import re
from pathlib import Path

from typer.testing import CliRunner

import cluelee.llm.cli as llm_cli
from cluelee.cli import app
from cluelee.config import load_config
from cluelee.core.fakes import FakeLLM

ROOT = Path(__file__).parent.parent.parent


def test_llm_test_streams_reply(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    fake = FakeLLM(["Hello ", "there"])
    monkeypatch.setattr(llm_cli, "make_provider", lambda settings: fake)
    result = CliRunner().invoke(app, ["--config", str(tmp_path / "c.toml"), "llm", "test"])
    assert result.exit_code == 0, result.output
    assert "Hello there" in result.output
    assert fake.prompts[0].image is None


def test_llm_test_image_and_model_override(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    fake = FakeLLM(["ok"])
    seen: list[str] = []

    def make(settings):  # type: ignore[no-untyped-def]
        seen.append(settings.llm.model)
        return fake

    monkeypatch.setattr(llm_cli, "make_provider", make)
    img = ROOT / "tests" / "llm" / "fixtures" / "code_screenshot.png"
    result = CliRunner().invoke(
        app,
        [
            "--config",
            str(tmp_path / "c.toml"),
            "llm",
            "test",
            "--model",
            "x/y",
            "--image",
            str(img),
        ],
    )
    assert result.exit_code == 0, result.output
    assert seen == ["x/y"]
    assert fake.prompts[0].image is not None
    assert fake.prompts[0].image.width == 64


def test_docs_snippets_parse(tmp_path: Path) -> None:
    import tomllib

    text = (ROOT / "docs" / "llm.md").read_text()
    snippets = re.findall(r"```toml\n(.*?)```", text, re.S)
    assert len(snippets) >= 6
    models = set()
    for i, snippet in enumerate(snippets):
        path = tmp_path / f"c{i}.toml"
        path.write_text(snippet)
        models.add(load_config(path).llm.model)
        assert tomllib.loads(snippet)
    for prefix in ("anthropic/", "deepseek/", "openai/", "gemini/", "openrouter/", "ollama/"):
        assert any(m.startswith(prefix) for m in models), prefix
