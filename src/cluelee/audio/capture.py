"""Composite `AudioSource`: system audio + microphone, degrading when a permission is missing."""

from __future__ import annotations

from collections.abc import Callable

from cluelee.audio.mic import MicSource
from cluelee.audio.permissions import CapturePermissionError
from cluelee.audio.system_audio import SystemAudioSource
from cluelee.config import Settings
from cluelee.core.ports import AudioSource
from cluelee.core.types import AudioFrames


class CaptureSource:
    """Starts every source; a source whose permission is missing is reported via `on_error`
    and skipped while the others keep running. Raises only if nothing could start."""

    def __init__(
        self,
        sources: list[AudioSource],
        on_error: Callable[[CapturePermissionError], None] | None = None,
    ) -> None:
        self._sources = sources
        self._on_error = on_error or (lambda e: None)
        self._started: list[AudioSource] = []

    def start(self, on_frames: Callable[[AudioFrames], None]) -> None:
        errors: list[CapturePermissionError] = []
        for source in self._sources:
            try:
                source.start(on_frames)
            except CapturePermissionError as e:
                errors.append(e)
                self._on_error(e)
            else:
                self._started.append(source)
        if errors and not self._started:
            raise errors[0]

    def stop(self) -> None:
        for source in self._started:
            source.stop()
        self._started = []


def build_audio_source(
    settings: Settings, on_error: Callable[[CapturePermissionError], None] | None = None
) -> CaptureSource:
    sources: list[AudioSource] = []
    if settings.audio.system_enabled:
        sources.append(SystemAudioSource())
    if settings.audio.mic_enabled:
        sources.append(MicSource(enabled=True, device=settings.audio.mic_device))
    return CaptureSource(sources, on_error)
