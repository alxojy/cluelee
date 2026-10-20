from cluelee.core.types import TranscriptSegment
from cluelee.transcribe.buffer import TranscriptBuffer, label


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def seg(text: str, channel="system", end: float = 1000.0) -> TranscriptSegment:
    return TranscriptSegment(text, channel, end - 1, end)


def test_labels() -> None:
    assert label(seg("q")) == "them"
    assert label(seg("a", "mic")) == "me"


def test_interleaved_order_kept() -> None:
    buf = TranscriptBuffer(clock=Clock())
    buf.add(seg("question"))
    buf.add(seg("reply", "mic"))
    assert [(s.channel, s.text) for s in buf.snapshot()] == [
        ("system", "question"),
        ("mic", "reply"),
    ]


def test_old_segments_expire() -> None:
    clock = Clock()
    buf = TranscriptBuffer(context_minutes=10, clock=clock)
    buf.add(seg("old", end=1000.0))
    clock.now += 601
    buf.add(seg("new", end=clock.now))
    assert [s.text for s in buf.snapshot()] == ["new"]


def test_clear_drops_earlier_even_if_late() -> None:
    clock = Clock()
    buf = TranscriptBuffer(clock=clock)
    buf.add(seg("before"))
    clock.now += 5
    buf.clear()
    buf.add(seg("straggler", end=clock.now - 1))  # spoken before the clear
    assert buf.snapshot() == ()
    buf.add(seg("after", end=clock.now + 1))
    assert [s.text for s in buf.snapshot()] == ["after"]


def test_snapshot_is_immutable() -> None:
    buf = TranscriptBuffer(clock=Clock())
    buf.add(seg("x"))
    snap = buf.snapshot()
    buf.clear()
    assert len(snap) == 1
