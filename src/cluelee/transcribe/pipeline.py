"""`Transcriber` implementation: VAD segmentation -> engine -> filters -> labelled segments."""

from __future__ import annotations

import asyncio
import queue
import time
from collections.abc import AsyncIterator, Callable

import structlog

from cluelee.core.types import AudioFrames, Channel, TranscriptSegment
from cluelee.transcribe.engines import Engine
from cluelee.transcribe.filters import EchoFilter, is_hallucination
from cluelee.transcribe.vad import Segmenter, SpeechProbe, SpeechSegment, silero_probe

log = structlog.get_logger()

_CLOSE = object()


ECHO_HOLD_S = 1.0
POLL_S = 0.25


def _get(inbox: queue.SimpleQueue[AudioFrames | object], timeout: float | None) -> object:
    try:
        return inbox.get(timeout=timeout)
    except queue.Empty:
        return None


class SegmentTranscriber:
    """`feed` is safe to call from OS audio threads: it only enqueues. All VAD and engine
    work happens in `segments()` on the asyncio thread (engines use executors).

    A `me` segment is held for `echo_hold_s` before it is emitted, so the `them` segment it
    may be an echo of (which can finish a moment later) gets the chance to suppress it."""

    def __init__(
        self,
        engine: Engine,
        probe_factory: Callable[[], SpeechProbe] = silero_probe,
        echo_filter: EchoFilter | None = None,
        echo_hold_s: float = ECHO_HOLD_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._engine = engine
        self._probe_factory = probe_factory
        self._echo = echo_filter or EchoFilter()
        self._hold_s = echo_hold_s
        self._clock = clock
        self._inbox: queue.SimpleQueue[AudioFrames | object] = queue.SimpleQueue()
        self._segmenters: dict[Channel, Segmenter] = {}
        self._held: list[tuple[float, TranscriptSegment]] = []

    def feed(self, frames: AudioFrames) -> None:
        self._inbox.put(frames)

    def close(self) -> None:
        self._inbox.put(_CLOSE)

    def _segmenter(self, channel: Channel) -> Segmenter:
        if channel not in self._segmenters:
            self._segmenters[channel] = Segmenter(channel, self._probe_factory())
        return self._segmenters[channel]

    def _due(self, force: bool = False) -> list[TranscriptSegment]:
        now = self._clock()
        ready = [seg for due, seg in self._held if force or due <= now]
        self._held = [(d, s) for d, s in self._held if not (force or d <= now)]
        return ready

    async def segments(self) -> AsyncIterator[TranscriptSegment]:
        loop = asyncio.get_running_loop()
        try:
            while True:
                # Never block a worker thread indefinitely, so shutdown cannot hang on it.
                timeout = POLL_S
                if self._held:
                    timeout = max(0.01, min(POLL_S, min(d for d, _ in self._held) - self._clock()))
                item = await loop.run_in_executor(None, _get, self._inbox, timeout)
                for seg in self._due():
                    yield seg
                if item is None:
                    continue
                if item is _CLOSE:
                    for speech in self._flush():
                        if (out := await self._handle(speech)) is not None:
                            yield out
                    for seg in self._due(force=True):
                        yield seg
                    return
                assert isinstance(item, AudioFrames)
                for speech in self._segmenter(item.channel).feed(item):
                    if (out := await self._handle(speech)) is not None:
                        yield out
        finally:
            self.close()  # release a worker thread still blocked on the inbox

    def _flush(self) -> list[SpeechSegment]:
        return [s for seg in self._segmenters.values() for s in seg.flush()]

    async def _handle(self, speech: SpeechSegment) -> TranscriptSegment | None:
        """Transcribe and filter; `system` segments are returned, `me` segments are held."""
        try:
            text = (await self._engine.transcribe(speech.samples)).strip()
        except Exception as e:  # keep listening after a transient engine failure
            log.warning("transcription_failed", error=str(e))
            return None
        if not text or is_hallucination(text):
            return None
        seg = TranscriptSegment(text, speech.channel, speech.start, speech.end)
        if seg.channel == "system":
            self._echo.remember(seg)
            self._held = [(d, h) for d, h in self._held if self._echo.accept(h)]
            return seg
        if self._echo.accept(seg):
            self._held.append((self._clock() + self._hold_s, seg))
        return None
