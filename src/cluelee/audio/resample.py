"""Convert device audio (any rate / channel count) to 16 kHz mono float32 frames."""

from __future__ import annotations

import time
from collections.abc import Callable

import numpy as np
import numpy.typing as npt
import soxr

from cluelee.core.types import AudioFrames, Channel

TARGET_RATE = 16_000


def to_mono(samples: npt.NDArray[np.floating], channels: int) -> npt.NDArray[np.float32]:
    """Average interleaved `channels`-channel samples (flat or (n, channels)) into mono."""
    data = np.asarray(samples, dtype=np.float32)
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1, dtype=np.float32)
    return np.ascontiguousarray(data.reshape(-1), dtype=np.float32)


class StreamResampler:
    """Stateful converter for one capture stream.

    Timestamps are derived from the number of output samples emitted, so they increase
    without gaps regardless of callback jitter; the origin is the clock at the first call.
    """

    def __init__(
        self,
        rate: float,
        channels: int,
        channel: Channel,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._channels = channels
        self._channel: Channel = channel
        self._clock = clock
        self._stream = soxr.ResampleStream(rate, TARGET_RATE, 1, dtype="float32")
        self._origin: float | None = None
        self._emitted = 0

    def process(self, samples: npt.NDArray[np.floating]) -> AudioFrames | None:
        mono = to_mono(samples, self._channels)
        if self._origin is None:
            self._origin = self._clock()
        out = self._stream.resample_chunk(mono)
        if out.size == 0:
            return None
        frames = AudioFrames(
            samples=np.ascontiguousarray(out.reshape(-1), dtype=np.float32),
            channel=self._channel,
            timestamp=self._origin + self._emitted / TARGET_RATE,
        )
        self._emitted += out.size
        return frames


def resample_to_16k_mono(
    samples: npt.NDArray[np.floating], rate: float, channels: int
) -> npt.NDArray[np.float32]:
    """One-shot conversion of a whole buffer."""
    mono = to_mono(samples, channels)
    out = soxr.resample(mono, rate, TARGET_RATE)
    return np.ascontiguousarray(out, dtype=np.float32)
