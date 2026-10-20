import io
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

import cluelee.transcribe.cli as tcli
from cluelee.cli import app
from cluelee.core.fakes import FakeAudioSource, FakeTranscriber
from cluelee.core.types import AudioFrames, TranscriptSegment

runner = CliRunner()


def test_listen_prints_labelled_lines(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    frames = AudioFrames(np.zeros(160, np.float32), "system", 1.0)
    transcriber = FakeTranscriber(
        [
            TranscriptSegment("What is quicksort?", "system", 1.0, 3.0),
            TranscriptSegment("It is a sorting algorithm", "mic", 4.0, 6.0),
        ]
    )
    transcriber.close()
    source = FakeAudioSource([frames])
    monkeypatch.setattr(tcli, "build_runtime", lambda settings, on_error: (source, transcriber))
    result = runner.invoke(app, ["--config", str(tmp_path / "none.toml"), "transcribe", "listen"])
    assert result.exit_code == 0, result.output
    lines = [ln for ln in result.stdout.splitlines() if "them:" in ln or "me:" in ln]
    assert len(lines) == 2
    assert (
        lines[0].startswith("[") and lines[0][3] == ":" and "them: What is quicksort?" in lines[0]
    )
    assert "me: It is a sorting algorithm" in lines[1]
    assert transcriber.fed == [frames] and not source.running


async def test_run_listen_stops_source_when_stream_ends() -> None:
    from cluelee.transcribe.buffer import TranscriptBuffer

    source, transcriber, out = FakeAudioSource(), FakeTranscriber(), io.StringIO()
    transcriber.close()
    await tcli.run_listen(source, transcriber, TranscriptBuffer(), out)
    assert not source.running and out.getvalue() == ""


def test_prefetch_reports_missing_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    monkeypatch.setenv("CLUELEE_TRANSCRIPTION__ENGINE", "deepgram")
    result = runner.invoke(app, ["--config", str(tmp_path / "none.toml"), "transcribe", "prefetch"])
    assert result.exit_code == 1 and "DEEPGRAM_API_KEY" in result.output
