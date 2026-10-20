import numpy as np
import pytest

from cluelee.audio.resample import StreamResampler, resample_to_16k_mono


def sine(rate: int, seconds: float, channels: int, freq: float = 440.0) -> np.ndarray:
    t = np.arange(int(rate * seconds)) / rate
    mono = (0.5 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    return np.repeat(mono[:, None], channels, axis=1).reshape(-1)


def dominant_freq(x: np.ndarray, rate: int = 16000) -> float:
    spec = np.abs(np.fft.rfft(x))
    return float(np.argmax(spec) * rate / len(x))


def test_48k_stereo_to_16k_mono() -> None:
    out = resample_to_16k_mono(sine(48000, 1.0, 2), 48000, 2)
    assert out.dtype == np.float32 and out.ndim == 1
    assert abs(out.size - 16000) < 64
    assert abs(dominant_freq(out) - 440) < 5


def test_44k_mono_to_16k_mono() -> None:
    out = resample_to_16k_mono(sine(44100, 1.0, 1), 44100, 1)
    assert abs(out.size - 16000) < 64
    assert abs(dominant_freq(out) - 440) < 5


def test_stream_timestamps_increase_without_gaps() -> None:
    rs = StreamResampler(48000, 2, "system", clock=lambda: 100.0)
    data = sine(48000, 1.0, 2)
    chunk = 4800 * 2
    frames = [f for i in range(0, data.size, chunk) if (f := rs.process(data[i : i + chunk]))]
    assert all(f.channel == "system" and f.samples.dtype == np.float32 for f in frames)
    for prev, nxt in zip(frames, frames[1:], strict=False):
        assert nxt.timestamp == pytest.approx(prev.timestamp + prev.samples.size / 16000)
    assert frames[0].timestamp == 100.0
