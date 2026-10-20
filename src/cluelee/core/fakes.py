"""Scriptable in-memory fakes, one per port, so tests run headless."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Sequence
from typing import Literal

from cluelee.core.types import (
    AnswerChunk,
    AudioFrames,
    Prompt,
    ScreenImage,
    TranscriptSegment,
    TriggerAction,
    TriggerEvent,
)


class FakeLLM:
    def __init__(self, chunks: Sequence[str] = ("fake answer",), error: Exception | None = None):
        self.chunks = list(chunks)
        self.error = error
        self.prompts: list[Prompt] = []

    async def stream(self, prompt: Prompt) -> AsyncIterator[AnswerChunk]:
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        for text in self.chunks:
            yield AnswerChunk(text)
        yield AnswerChunk("", done=True)


class FakeAudioSource:
    def __init__(self, frames: Sequence[AudioFrames] = ()):
        self.frames = list(frames)
        self.running = False
        self._on_frames: Callable[[AudioFrames], None] | None = None

    def start(self, on_frames: Callable[[AudioFrames], None]) -> None:
        self.running = True
        self._on_frames = on_frames
        for frame in self.frames:
            on_frames(frame)

    def emit(self, frames: AudioFrames) -> None:
        if self._on_frames is not None and self.running:
            self._on_frames(frames)

    def stop(self) -> None:
        self.running = False


class FakeTranscriber:
    def __init__(self, scripted: Sequence[TranscriptSegment] = ()):
        self.fed: list[AudioFrames] = []
        self._queue: asyncio.Queue[TranscriptSegment | None] = asyncio.Queue()
        for segment in scripted:
            self._queue.put_nowait(segment)

    def feed(self, frames: AudioFrames) -> None:
        self.fed.append(frames)

    def push(self, segment: TranscriptSegment) -> None:
        self._queue.put_nowait(segment)

    def close(self) -> None:
        self._queue.put_nowait(None)

    async def segments(self) -> AsyncIterator[TranscriptSegment]:
        while (segment := await self._queue.get()) is not None:
            yield segment


class FakeTrigger:
    def __init__(self) -> None:
        self.running = False
        self._on_trigger: Callable[[TriggerEvent], None] | None = None

    def start(self, on_trigger: Callable[[TriggerEvent], None]) -> None:
        self.running = True
        self._on_trigger = on_trigger

    def stop(self) -> None:
        self.running = False

    def fire(self, action: TriggerAction) -> None:
        if self._on_trigger is not None and self.running:
            self._on_trigger(TriggerEvent(action))


class FakeOverlay:
    def __init__(self) -> None:
        self.visible = False
        self.status = ""
        self.answer = ""
        self.answering = False
        self.calls: list[str] = []

    def show(self) -> None:
        self.calls.append("show")
        self.visible = True

    def hide(self) -> None:
        self.calls.append("hide")
        self.visible = False

    def set_status(self, text: str) -> None:
        self.calls.append("set_status")
        self.status = text

    def begin_answer(self) -> None:
        self.calls.append("begin_answer")
        self.answer = ""
        self.answering = True

    def append(self, text: str) -> None:
        self.calls.append("append")
        self.answer += text

    def end_answer(self) -> None:
        self.calls.append("end_answer")
        self.answering = False

    def toggle(self) -> None:
        self.calls.append("toggle")
        self.visible = not self.visible

    def scroll(self, direction: Literal["up", "down"]) -> None:
        self.calls.append(f"scroll_{direction}")


class FakeScreen:
    def __init__(self, image: ScreenImage | None = None):
        self.image = image
        self.captures = 0

    async def capture(self) -> ScreenImage | None:
        self.captures += 1
        return self.image
