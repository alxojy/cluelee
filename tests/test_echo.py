from __future__ import annotations

import io
import time

from cluelee.app import EchoOverlay
from cluelee.core.fakes import FakeOverlay


def test_echo_prints_timestamped_transcript_lines() -> None:
    out = io.StringIO()
    clock = time.mktime((2026, 1, 2, 9, 5, 7, 0, 0, -1))
    echo = EchoOverlay(FakeOverlay(), out, clock=lambda: clock)
    echo.add_transcript("them", "how would you scale this?")
    echo.add_transcript("me", "shard by user id")
    assert out.getvalue().splitlines() == [
        "[09:05:07] them: how would you scale this?",
        "[09:05:07] me: shard by user id",
    ]


def test_echo_forwards_transcript_to_inner_overlay_when_supported() -> None:
    class Inner(FakeOverlay):
        def __init__(self) -> None:
            super().__init__()
            self.got: list[str] = []

        def add_transcript(self, who: str, text: str) -> None:
            self.got.append(f"{who}:{text}")

        def toggle_transcript(self) -> None:
            self.got.append("toggle")

    inner = Inner()
    echo = EchoOverlay(inner, io.StringIO())
    echo.add_transcript("me", "x")
    echo.toggle_transcript()
    echo.clear_transcript()  # inner has no clear: must not raise
    assert inner.got == ["me:x", "toggle"]


async def test_app_echo_prints_segments_end_to_end() -> None:
    import asyncio

    from cluelee.app import App, Ports
    from cluelee.config import Settings
    from cluelee.core.fakes import (
        FakeAudioSource,
        FakeLLM,
        FakeScreen,
        FakeTranscriber,
        FakeTrigger,
    )
    from cluelee.core.types import TranscriptSegment

    out = io.StringIO()
    now = time.monotonic()
    transcriber = FakeTranscriber([TranscriptSegment("hello", "system", now - 2, now - 1)])
    ports = Ports(
        FakeAudioSource(),
        transcriber,
        FakeTrigger(),
        EchoOverlay(FakeOverlay(), out),
        FakeLLM(),
        FakeScreen().capture,
    )
    app = App(Settings(), ports)
    await asyncio.to_thread(app.start)
    try:
        for _ in range(200):
            if "them: hello" in out.getvalue():
                break
            await asyncio.sleep(0.01)
    finally:
        await asyncio.to_thread(app.stop)
    assert "] them: hello" in out.getvalue()
