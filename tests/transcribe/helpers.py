import wave
from pathlib import Path

import numpy as np

from cluelee.core.types import AudioFrames, Channel

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def load_wav(name: str) -> np.ndarray:
    with wave.open(str(FIXTURES / name)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return (data.astype(np.float32) / 32768.0).astype(np.float32)


def chunks(samples: np.ndarray, channel: Channel, size: int = 1600, t0: float = 0.0):
    for i in range(0, samples.size, size):
        yield AudioFrames(samples[i : i + size], channel, t0 + i / 16000)
