"""Voice-activity segmenter: groups per-channel audio into closed speech segments."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from cluelee.core.types import AudioFrames, Channel

SAMPLE_RATE = 16_000
WINDOW = 512  # silero-vad window at 16 kHz (32 ms)
SILENCE_CLOSE_S = 0.6
MAX_SEGMENT_S = 15.0
PAD_S = 0.3

SpeechProbe = Callable[[npt.NDArray[np.float32]], float]


@dataclass(frozen=True)
class SpeechSegment:
    samples: npt.NDArray[np.float32]
    channel: Channel
    start: float
    end: float


def silero_probe() -> SpeechProbe:
    """A stateful speech-probability function backed by the silero-vad ONNX model."""
    import torch
    from silero_vad import load_silero_vad

    model = load_silero_vad(onnx=True)

    def probe(window: npt.NDArray[np.float32]) -> float:
        return float(model(torch.from_numpy(window), SAMPLE_RATE).item())

    return probe


class Segmenter:
    """Per-channel segmenter. `feed` returns segments that closed with this call.

    A segment closes after `silence_close_s` of silence or at `max_segment_s`; each
    carries `pad_s` of audio before and after the speech. Pure silence yields nothing.
    """

    def __init__(
        self,
        channel: Channel,
        probe: SpeechProbe,
        threshold: float = 0.5,
        silence_close_s: float = SILENCE_CLOSE_S,
        max_segment_s: float = MAX_SEGMENT_S,
        pad_s: float = PAD_S,
    ) -> None:
        self.channel: Channel = channel
        self._probe = probe
        self._threshold = threshold
        self._silence_windows = round(silence_close_s * SAMPLE_RATE / WINDOW)
        self._max_samples = int(max_segment_s * SAMPLE_RATE)
        self._pad_windows = max(1, round(pad_s * SAMPLE_RATE / WINDOW))
        self._pending = np.zeros(0, dtype=np.float32)
        self._pending_start = 0.0
        self._pre: deque[npt.NDArray[np.float32]] = deque(maxlen=self._pad_windows)
        self._pre_start = 0.0
        self._active: list[npt.NDArray[np.float32]] = []
        self._active_start = 0.0
        self._silent_run = 0
        self._next_ts: float | None = None

    def feed(self, frames: AudioFrames) -> list[SpeechSegment]:
        if self._next_ts is None or self._pending.size == 0:
            self._pending_start = frames.timestamp
        self._pending = np.concatenate([self._pending, frames.samples])
        out: list[SpeechSegment] = []
        offset = 0
        while self._pending.size - offset >= WINDOW:
            window = self._pending[offset : offset + WINDOW]
            ts = self._pending_start + offset / SAMPLE_RATE
            offset += WINDOW
            seg = self._step(window, ts)
            if seg is not None:
                out.append(seg)
        self._pending = self._pending[offset:]
        self._pending_start += offset / SAMPLE_RATE
        self._next_ts = self._pending_start
        return out

    def flush(self) -> list[SpeechSegment]:
        """Close any open segment (end of stream)."""
        if self._active:
            return [self._close()]
        return []

    def _step(self, window: npt.NDArray[np.float32], ts: float) -> SpeechSegment | None:
        speech = self._probe(window) >= self._threshold
        if not self._active:
            if speech:
                self._active = list(self._pre) + [window]
                self._active_start = ts - len(self._pre) * WINDOW / SAMPLE_RATE
                self._pre.clear()
                self._silent_run = 0
            else:
                self._pre.append(window)
            return None
        self._active.append(window)
        self._silent_run = 0 if speech else self._silent_run + 1
        total = len(self._active) * WINDOW
        if self._silent_run >= self._silence_windows or total >= self._max_samples:
            return self._close()
        return None

    def _close(self) -> SpeechSegment:
        windows = self._active
        # keep only pad_s of trailing silence
        trim = max(0, self._silent_run - self._pad_windows)
        if trim:
            windows = windows[:-trim]
        samples = np.concatenate(windows)
        start = self._active_start
        seg = SpeechSegment(samples, self.channel, start, start + samples.size / SAMPLE_RATE)
        self._active = []
        self._silent_run = 0
        self._pre.clear()
        return seg
