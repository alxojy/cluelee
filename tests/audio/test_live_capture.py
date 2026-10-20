import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

from cluelee.audio.mic import MicSource
from cluelee.audio.system_audio import SystemAudioSource
from cluelee.core.types import AudioFrames

SPEECH = Path(__file__).resolve().parents[1] / "fixtures" / "speech.wav"

pytestmark = pytest.mark.live


def test_system_audio_receives_played_speech() -> None:
    got: list[AudioFrames] = []
    source = SystemAudioSource()
    source.start(got.append)
    try:
        time.sleep(1)
        subprocess.run(["afplay", "-v", "0.3", str(SPEECH)], check=True)
        time.sleep(0.5)
    finally:
        source.stop()
    assert got and all(f.channel == "system" and f.samples.dtype == np.float32 for f in got)
    assert max(float(np.abs(f.samples).max()) for f in got) > 0.01


def test_mic_receives_frames() -> None:
    got: list[AudioFrames] = []
    mic = MicSource()
    mic.start(got.append)
    try:
        time.sleep(2)
    finally:
        mic.stop()
    assert got and all(f.channel == "mic" for f in got)
