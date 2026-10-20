from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence

from cluelee.config import AnswerConfig
from cluelee.core.fakes import FakeLLM, FakeOverlay, FakeScreen
from cluelee.core.types import TranscriptSegment
from cluelee.flow.answer import AnswerFlow


def seg(text: str, channel: str = "system", start: float = 100.0) -> TranscriptSegment:
    return TranscriptSegment(text, channel, start, start + 2)  # type: ignore[arg-type]


def make_flow(
    llm: object | None = None,
    overlay: FakeOverlay | None = None,
    segments: Sequence[TranscriptSegment] = (),
    config: AnswerConfig | None = None,
    screen: FakeScreen | None = None,
    clear: Callable[[], None] = lambda: None,
) -> tuple[AnswerFlow, FakeOverlay]:
    overlay = overlay or FakeOverlay()
    screen = screen or FakeScreen()
    flow = AnswerFlow(
        loop=asyncio.get_running_loop(),
        llm=llm or FakeLLM(["hello ", "world"]),  # type: ignore[arg-type]
        overlay=overlay,
        config=config or AnswerConfig(),
        transcript=lambda: segments,
        clear_transcript=clear,
        screen=screen.capture,
        idle_status="Listening · test",
        clock=lambda: 110.0,
    )
    return flow, overlay
