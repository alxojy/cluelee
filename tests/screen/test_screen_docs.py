import re
import tomllib
from pathlib import Path

from cluelee.config import ScreenConfig

DOC = Path(__file__).parent.parent.parent / "docs" / "screen.md"


def test_docs_config_snippet_parses() -> None:
    block = re.search(r"```toml\n(.*?)```", DOC.read_text(), re.S)
    assert block is not None
    screen = tomllib.loads(block.group(1))["screen"]
    assert ScreenConfig(**screen).mode == "auto"


def test_docs_mention_prefer_text_for() -> None:
    assert ScreenConfig().prefer_text_for == ["groq"]
    assert "prefer_text_for" in DOC.read_text()
