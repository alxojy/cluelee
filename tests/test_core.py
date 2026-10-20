import threading

import numpy as np

from cluelee.core import fakes, ports
from cluelee.core.events import EventBus
from cluelee.core.types import AudioFrames, Prompt, ScreenImage, TranscriptSegment


def test_fakes_satisfy_ports() -> None:
    assert isinstance(fakes.FakeLLM(), ports.LLMProvider)
    assert isinstance(fakes.FakeAudioSource(), ports.AudioSource)
    assert isinstance(fakes.FakeTranscriber(), ports.Transcriber)
    assert isinstance(fakes.FakeTrigger(), ports.TriggerSource)
    assert isinstance(fakes.FakeOverlay(), ports.Overlay)
    assert isinstance(fakes.FakeScreen(), ports.ScreenCapturer)


def test_bus_cross_thread_publish() -> None:
    bus = EventBus()
    got: list[object] = []
    bus.subscribe("t", got.append)
    th = threading.Thread(target=lambda: bus.publish("t", 1))
    th.start()
    th.join()
    assert got == [1]


def test_bus_handler_exception_isolated() -> None:
    bus = EventBus()
    got: list[object] = []

    def boom(_: object) -> None:
        raise RuntimeError("x")

    bus.subscribe("t", boom)
    bus.subscribe("t", got.append)
    bus.publish("t", 2)
    assert got == [2]


def test_bus_unsubscribe_and_call_on_main() -> None:
    calls: list[str] = []
    bus = EventBus(call_on_main=lambda fn: (calls.append("main"), fn()))
    got: list[object] = []
    off = bus.subscribe("t", got.append)
    off()
    bus.publish("t", 1)
    bus.call_on_main(lambda: calls.append("ran"))
    assert got == [] and calls == ["main", "ran"]


async def test_fake_llm_and_transcriber() -> None:
    llm = fakes.FakeLLM(chunks=["a", "b"])
    out = [c async for c in llm.stream(Prompt(system="s", user="t"))]
    assert [c.text for c in out] == ["a", "b", ""] and out[-1].done
    tr = fakes.FakeTranscriber([TranscriptSegment("hi", "mic", 0, 1)])
    tr.close()
    assert [s.text async for s in tr.segments()] == ["hi"]


def test_fake_trigger_audio_overlay_screen() -> None:
    trig = fakes.FakeTrigger()
    seen: list[str] = []
    trig.start(lambda e: seen.append(e.action))
    trig.fire("answer")
    trig.stop()
    trig.fire("clear")
    assert seen == ["answer"]

    frame = AudioFrames(np.zeros(4, dtype=np.float32), "mic", 0.0)
    src = fakes.FakeAudioSource([frame])
    got: list[AudioFrames] = []
    src.start(got.append)
    assert got == [frame]

    ov = fakes.FakeOverlay()
    ov.begin_answer()
    ov.append("x")
    ov.end_answer()
    assert ov.answer == "x" and not ov.answering
    ov.toggle()
    ov.scroll("down")
    assert ov.visible and ov.calls[-2:] == ["toggle", "scroll_down"]


async def test_fake_screen() -> None:
    img = ScreenImage(b"jpg", 1, 1, display_id=1)
    assert img.ocr_text is None
    assert await fakes.FakeScreen(img).capture() == img
    assert await fakes.FakeScreen().capture() is None
