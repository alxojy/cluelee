from cluelee.core.types import TranscriptSegment
from cluelee.transcribe.filters import EchoFilter, is_hallucination


def seg(text, channel, end):
    return TranscriptSegment(text, channel, end - 2, end)


def test_hallucination_phrases() -> None:
    assert is_hallucination("Thank you.")
    assert is_hallucination("Thanks for watching!")
    assert is_hallucination("  ")
    assert not is_hallucination("Thank you for the question about quicksort and its worst case")
    assert not is_hallucination("What is the time complexity of quicksort?")


def test_echo_dropped_within_window() -> None:
    f = EchoFilter()
    assert f.accept(seg("What is the time complexity of quicksort?", "system", 10.0))
    assert not f.accept(seg("what is the time complexity of quick sort", "mic", 11.0))


def test_echo_kept_when_different_or_late() -> None:
    f = EchoFilter()
    f.accept(seg("What is the time complexity of quicksort?", "system", 10.0))
    assert f.accept(seg("It is n log n on average", "mic", 11.0))
    assert f.accept(seg("What is the time complexity of quicksort?", "mic", 30.0))


def test_system_segments_never_dropped() -> None:
    f = EchoFilter()
    assert f.accept(seg("hello there", "mic", 5.0))
    assert f.accept(seg("hello there", "system", 6.0))
