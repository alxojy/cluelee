"""Port protocols implemented by feature packages and by the fakes in `core.fakes`."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Literal, Protocol, runtime_checkable

from cluelee.core.types import (
    AnswerChunk,
    AudioFrames,
    Prompt,
    ScreenImage,
    TranscriptSegment,
    TriggerEvent,
)


@runtime_checkable
class LLMProvider(Protocol):
    def stream(self, prompt: Prompt) -> AsyncIterator[AnswerChunk]: ...


@runtime_checkable
class AudioSource(Protocol):
    def start(self, on_frames: Callable[[AudioFrames], None]) -> None: ...

    def stop(self) -> None: ...


@runtime_checkable
class Transcriber(Protocol):
    def feed(self, frames: AudioFrames) -> None: ...

    def segments(self) -> AsyncIterator[TranscriptSegment]: ...


@runtime_checkable
class TriggerSource(Protocol):
    def start(self, on_trigger: Callable[[TriggerEvent], None]) -> None: ...

    def stop(self) -> None: ...


@runtime_checkable
class Overlay(Protocol):
    """All methods must be called on the main thread (use `EventBus.call_on_main`)."""

    def show(self) -> None: ...

    def hide(self) -> None: ...

    def set_status(self, text: str) -> None: ...

    def begin_answer(self) -> None: ...

    def append(self, text: str) -> None: ...

    def end_answer(self) -> None: ...

    def toggle(self) -> None: ...

    def scroll(self, direction: Literal["up", "down"]) -> None: ...


@runtime_checkable
class ScreenCapturer(Protocol):
    async def capture(self) -> ScreenImage | None: ...
