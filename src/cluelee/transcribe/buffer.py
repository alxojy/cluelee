"""Rolling, lock-protected transcript of the last N minutes."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from cluelee.core.types import TranscriptSegment


class TranscriptBuffer:
    """Segments are stamped with the monotonic clock, so expiry compares `segment.end`
    against `clock()`."""

    def __init__(
        self, context_minutes: float = 10, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._window_s = context_minutes * 60
        self._clock = clock
        self._lock = threading.Lock()
        self._segments: list[TranscriptSegment] = []
        self._cleared_at = float("-inf")

    def add(self, segment: TranscriptSegment) -> None:
        with self._lock:
            if segment.end <= self._cleared_at:
                return
            self._segments.append(segment)
            self._expire()

    def clear(self) -> None:
        with self._lock:
            self._segments.clear()
            self._cleared_at = self._clock()

    def snapshot(self) -> tuple[TranscriptSegment, ...]:
        with self._lock:
            self._expire()
            return tuple(self._segments)

    def _expire(self) -> None:
        cutoff = self._clock() - self._window_s
        self._segments = [s for s in self._segments if s.end >= cutoff]


LABELS = {"system": "them", "mic": "me"}


def label(segment: TranscriptSegment) -> str:
    return LABELS[segment.channel]
