import pytest
from helpers import load_wav

from cluelee.transcribe.engines.mlx import MlxWhisperEngine

pytestmark = pytest.mark.live


async def test_mlx_transcribes_fixture() -> None:
    text = await MlxWhisperEngine().transcribe(load_wav("speech.wav"))
    assert "quicksort" in text.lower().replace(" ", "") or "quick sort" in text.lower()
