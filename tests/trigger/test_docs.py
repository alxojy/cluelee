import re
from pathlib import Path

from cluelee.config import load_config

DOC = Path(__file__).parents[2] / "docs" / "hotkeys.md"


def test_doc_config_snippet_parses(tmp_path: Path) -> None:
    snippet = re.search(r"```toml\n(.*?)```", DOC.read_text(), re.DOTALL)
    assert snippet
    path = tmp_path / "config.toml"
    path.write_text(snippet.group(1))
    hotkeys = load_config(path).hotkeys
    assert hotkeys.brightness_up == "answer" and hotkeys.chords.answer == "cmd+enter"
