from __future__ import annotations

import time
from collections.abc import Callable, Sequence

from cluelee.app import App, Ports
from cluelee.config import Settings
from cluelee.core.fakes import (
    FakeAudioSource,
    FakeLLM,
    FakeOverlay,
    FakeScreen,
    FakeTranscriber,
    FakeTrigger,
)
from cluelee.core.types import TranscriptSegment


def wait_for(cond: Callable[[], bool], timeout: float = 3.0) -> None:
    deadline = time.monotonic() + timeout
    while not cond():
        if time.monotonic() > deadline:
            raise AssertionError("condition not met in time")
        time.sleep(0.01)


def recent(text: str, channel: str = "system", age: float = 8.0) -> TranscriptSegment:
    end = time.monotonic() - age
    return TranscriptSegment(text, channel, end - 2, end)  # type: ignore[arg-type]


class Rig:
    """An `App` built entirely from fakes."""

    def __init__(
        self,
        segments: Sequence[TranscriptSegment] = (),
        llm: object | None = None,
        stops: list[bool] | None = None,
    ) -> None:
        self.audio = FakeAudioSource()
        self.transcriber = FakeTranscriber(segments)
        self.trigger = FakeTrigger()
        self.overlay = FakeOverlay()
        self.llm = llm or FakeLLM(["use ", "two pointers"])
        self.screen = FakeScreen()
        self.stops = stops if stops is not None else []
        self.app = App(
            Settings(),
            Ports(
                self.audio,
                self.transcriber,
                self.trigger,
                self.overlay,
                self.llm,  # type: ignore[arg-type]
                self.screen.capture,
            ),
            stop_main_loop=lambda: self.stops.append(True),
        )

    def __enter__(self) -> Rig:
        self.app.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.app.stop()
