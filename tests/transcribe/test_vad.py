import numpy as np
from helpers import chunks, load_wav

from cluelee.transcribe.vad import Segmenter, silero_probe


def run(name: str, channel="system") -> list:
    seg = Segmenter(channel, silero_probe())
    out = []
    for f in chunks(load_wav(name), channel):
        out += seg.feed(f)
    return out + seg.flush()


def test_speech_gives_one_segment() -> None:
    out = run("speech.wav")
    assert len(out) == 1
    assert 1.5 < out[0].end - out[0].start < 4


def test_silence_gives_nothing() -> None:
    assert run("silence.wav") == []


def test_pause_splits_in_two_with_channel_tag() -> None:
    out = run("speech_pause_speech.wav", "mic")
    assert len(out) == 2
    assert all(s.channel == "mic" for s in out)
    assert out[0].end <= out[1].start


def test_max_segment_length() -> None:
    speech = load_wav("speech.wav")
    long = np.tile(speech, 10)  # ~24 s of continuous speech
    seg = Segmenter("system", lambda w: 1.0)  # always speech
    out = []
    for f in chunks(long, "system"):
        out += seg.feed(f)
    assert out and all(s.end - s.start <= 15.05 for s in out)


def test_segment_closes_after_600ms_of_silence() -> None:
    seg = Segmenter("system", silero_probe())
    speech = load_wav("speech.wav")
    pause = np.zeros(16000, np.float32)
    closed_at = None
    t = 0.0
    for part in (speech, pause):
        for f in chunks(part, "system", t0=t):
            if seg.feed(f) and closed_at is None:
                closed_at = f.timestamp + f.samples.size / 16000
        t += part.size / 16000
    assert closed_at is not None
    pause_start = speech.size / 16000
    assert closed_at - pause_start < 1.0
