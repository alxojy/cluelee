"""Shared domain types passed across ports."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import numpy.typing as npt

Channel = Literal["mic", "system"]
TriggerAction = Literal[
    "answer",
    "toggle_overlay",
    "toggle_transcript",
    "clear",
    "scroll_up",
    "scroll_down",
    "quit",
]


@dataclass(frozen=True)
class AudioFrames:
    """16 kHz mono float32 samples from one channel, stamped with a monotonic time (seconds)."""

    samples: npt.NDArray[np.float32]
    channel: Channel
    timestamp: float


@dataclass(frozen=True)
class TranscriptSegment:
    text: str
    channel: Channel
    start: float
    end: float
    final: bool = True


@dataclass
class Transcript:
    segments: list[TranscriptSegment] = field(default_factory=list)

    def add(self, segment: TranscriptSegment) -> None:
        self.segments.append(segment)

    def text(self) -> str:
        return "\n".join(f"[{s.channel}] {s.text}" for s in self.segments)


@dataclass(frozen=True)
class ScreenImage:
    image: bytes  # JPEG
    width: int
    height: int
    display_id: int
    ocr_text: str | None = None


@dataclass(frozen=True)
class TriggerEvent:
    action: TriggerAction


@dataclass(frozen=True)
class Prompt:
    system: str
    user: str
    image: ScreenImage | None = None


@dataclass(frozen=True)
class AnswerChunk:
    text: str
    done: bool = False


@dataclass(frozen=True)
class DoctorCheck:
    """A `cluelee doctor` check; `run` returns (ok, detail). Features list them in `CHECKS`."""

    name: str
    run: Callable[[], tuple[bool, str]]
