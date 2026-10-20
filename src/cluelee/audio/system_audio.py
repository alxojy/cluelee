"""System audio via a ScreenCaptureKit audio-only stream (no virtual audio driver).

Needs the Screen Recording permission (checked up front). Own-process audio is excluded.
SCK requires a video output, so a 2x2 @ 1 fps stream is configured and its frames discarded.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any

import CoreMedia
import numpy as np
import objc
import ScreenCaptureKit as sck
import structlog
from Foundation import NSObject

from cluelee.audio.permissions import require_screen_recording
from cluelee.audio.resample import StreamResampler
from cluelee.core.types import AudioFrames

log = structlog.get_logger()

SAMPLE_RATE = 48_000
RESTART_DELAY_S = 0.5
START_TIMEOUT_S = 10.0


def _sample_buffer_to_float32(sample_buffer: Any) -> np.ndarray | None:
    """Mono float32 samples of one audio CMSampleBuffer (we request channelCount=1)."""
    block = CoreMedia.CMSampleBufferGetDataBuffer(sample_buffer)
    if block is None:
        return None
    length = CoreMedia.CMBlockBufferGetDataLength(block)
    if length == 0:
        return None
    status, data = CoreMedia.CMBlockBufferCopyDataBytes(block, 0, length, None)
    if status != 0:
        return None
    return np.frombuffer(data, dtype=np.float32).copy()


class _Output(NSObject):  # type: ignore[misc]
    # ScreenCaptureKit must be imported before this class is defined so PyObjC knows the
    # protocol's argument types (otherwise output_type arrives as an object).
    def initWithOwner_(self, owner):  # type: ignore[no-untyped-def]
        self = objc.super(_Output, self).init()
        self.owner = owner
        return self

    def stream_didOutputSampleBuffer_ofType_(  # type: ignore[no-untyped-def]
        self, stream, sample_buffer, output_type
    ):
        if output_type == sck.SCStreamOutputTypeAudio:
            self.owner._on_audio(sample_buffer)

    def stream_didStopWithError_(self, stream, error):  # type: ignore[no-untyped-def]
        self.owner._on_stopped(error)


class SystemAudioSource:
    """`AudioSource` for other apps' audio; frames are tagged `system`."""

    def __init__(
        self,
        preflight: Callable[[], None] = require_screen_recording,
        restart_delay_s: float = RESTART_DELAY_S,
    ) -> None:
        self._preflight = preflight
        self._restart_delay_s = restart_delay_s
        self._on_frames: Callable[[AudioFrames], None] | None = None
        self._resampler: StreamResampler | None = None
        self._stream: Any = None
        self._output: Any = None
        self._keepalive: tuple[Any, ...] = ()
        self._running = False

    def start(self, on_frames: Callable[[AudioFrames], None]) -> None:
        self._preflight()
        self._on_frames = on_frames
        self._running = True
        self._begin()

    def stop(self) -> None:
        self._running = False
        self._end()

    def _begin(self) -> None:
        done = threading.Event()
        box: dict[str, Any] = {}

        def got_content(content: Any, error: Any) -> None:
            box["content"], box["error"] = content, error
            done.set()

        sck.SCShareableContent.getShareableContentWithCompletionHandler_(got_content)
        if not done.wait(START_TIMEOUT_S) or box.get("content") is None:
            raise RuntimeError(f"ScreenCaptureKit: could not list displays: {box.get('error')}")
        displays = box["content"].displays()
        if not displays:
            raise RuntimeError("ScreenCaptureKit: no display available")

        config = sck.SCStreamConfiguration.alloc().init()
        config.setCapturesAudio_(True)
        config.setExcludesCurrentProcessAudio_(True)
        config.setSampleRate_(SAMPLE_RATE)
        config.setChannelCount_(1)
        config.setWidth_(2)
        config.setHeight_(2)
        config.setMinimumFrameInterval_(CoreMedia.CMTimeMake(1, 1))

        content_filter = sck.SCContentFilter.alloc().initWithDisplay_excludingWindows_(
            displays[0], []
        )
        self._output = _Output.alloc().initWithOwner_(self)
        self._resampler = StreamResampler(SAMPLE_RATE, 1, "system", clock=time.monotonic)
        stream = sck.SCStream.alloc().initWithFilter_configuration_delegate_(
            content_filter, config, self._output
        )
        for kind in (sck.SCStreamOutputTypeAudio, sck.SCStreamOutputTypeScreen):
            ok, err = stream.addStreamOutput_type_sampleHandlerQueue_error_(
                self._output, kind, None, None
            )
            if not ok:
                raise RuntimeError(f"ScreenCaptureKit: addStreamOutput failed: {err}")
        started = threading.Event()
        result: dict[str, Any] = {}

        def on_started(error: Any) -> None:
            result["error"] = error
            started.set()

        stream.startCaptureWithCompletionHandler_(on_started)
        if not started.wait(START_TIMEOUT_S) or result.get("error") is not None:
            raise RuntimeError(f"ScreenCaptureKit: start failed: {result.get('error')}")
        self._stream = stream
        self._keepalive = (config, content_filter)

    def _end(self) -> None:
        stream, self._stream = self._stream, None
        if stream is None:
            return
        done = threading.Event()
        stream.stopCaptureWithCompletionHandler_(lambda error: done.set())
        done.wait(START_TIMEOUT_S)

    def _on_audio(self, sample_buffer: Any) -> None:
        resampler, callback = self._resampler, self._on_frames
        if resampler is None or callback is None or not self._running:
            return
        samples = _sample_buffer_to_float32(sample_buffer)
        if samples is None:
            return
        frames = resampler.process(samples)
        if frames is not None:
            callback(frames)

    def _on_stopped(self, error: Any) -> None:
        """The stream died (e.g. output device switched): rebuild it within ~1 s."""
        self._stream = None
        if not self._running:
            return
        log.warning("system_audio_stopped", error=str(error))

        def restart() -> None:
            time.sleep(self._restart_delay_s)
            while self._running:
                try:
                    self._begin()
                    return
                except Exception as e:
                    log.warning("system_audio_restart_failed", error=str(e))
                    time.sleep(1.0)

        threading.Thread(target=restart, daemon=True, name="system-audio-restart").start()
