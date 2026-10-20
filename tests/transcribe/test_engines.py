import json

import numpy as np
import pytest
from helpers import chunks, load_wav

from cluelee.core.types import AudioFrames
from cluelee.transcribe.engines import ENGINES, create_engine
from cluelee.transcribe.engines.deepgram import DeepgramEngine
from cluelee.transcribe.engines.openai import OpenAIEngine
from cluelee.transcribe.pipeline import SegmentTranscriber
from cluelee.transcribe.vad import silero_probe

SPEECH = load_wav("speech.wav")


def test_registry_lists_engines_and_rejects_unknown() -> None:
    assert set(ENGINES) == {"mlx-whisper", "faster-whisper", "deepgram", "openai"}
    with pytest.raises(ValueError, match="supported engines: mlx-whisper"):
        create_engine("foo", "m")


class FakeWS:
    def __init__(self) -> None:
        self.sent: list[object] = []
        self.closed = False

    async def send(self, data: object) -> None:
        self.sent.append(data)

    def __aiter__(self):
        async def gen():
            yield json.dumps(
                {
                    "type": "Results",
                    "is_final": True,
                    "channel": {"alternatives": [{"transcript": "hello world"}]},
                }
            )

        return gen()

    async def close(self) -> None:
        self.closed = True


async def test_deepgram_with_mocked_socket() -> None:
    ws = FakeWS()
    urls: list[str] = []

    async def connect(url: str, headers: dict[str, str]) -> FakeWS:
        urls.append(url)
        assert headers["Authorization"] == "Token k"
        return ws

    engine = DeepgramEngine("nova-3", "en", api_key="k", connect=connect)
    assert await engine.transcribe(SPEECH) == "hello world"
    assert "interim_results=false" in urls[0] and "smart_format=true" in urls[0]
    assert isinstance(ws.sent[0], bytes) and ws.closed


async def test_openai_with_mocked_post() -> None:
    seen: dict[str, object] = {}

    def post(url: str, headers: dict[str, str], body: bytes) -> bytes:
        seen.update(url=url, headers=headers, body=body)
        return json.dumps({"text": " hi there "}).encode()

    engine = OpenAIEngine(api_key="k", post=post)
    assert await engine.transcribe(SPEECH) == "hi there"
    assert b"gpt-4o-mini-transcribe" in seen["body"] and b"RIFF" in seen["body"]  # type: ignore[operator]


def test_missing_cloud_keys_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="DEEPGRAM_API_KEY"):
        DeepgramEngine().prefetch()
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        OpenAIEngine().prefetch()


class SpyEngine:
    def __init__(self) -> None:
        self.calls = 0

    async def transcribe(self, samples: np.ndarray) -> str:
        self.calls += 1
        return "ok text"

    def prefetch(self) -> None: ...


async def _run(engine: SpyEngine, wav: str) -> list:
    t = SegmentTranscriber(engine, probe_factory=silero_probe)
    for f in chunks(load_wav(wav), "system"):
        t.feed(f)
    t.feed(AudioFrames(np.zeros(16000, np.float32), "system", 100.0))
    t.close()
    return [s async for s in t.segments()]


async def test_silence_never_reaches_engine() -> None:
    engine = SpyEngine()
    assert await _run(engine, "silence.wav") == []
    assert engine.calls == 0


async def test_speech_reaches_engine_once() -> None:
    engine = SpyEngine()
    out = await _run(engine, "speech.wav")
    assert engine.calls == 1 and [s.text for s in out] == ["ok text"]
    assert out[0].channel == "system"


class ScriptedEngine:
    def __init__(self, texts: list[str]) -> None:
        self.texts = texts

    async def transcribe(self, samples: np.ndarray) -> str:
        return self.texts.pop(0)

    def prefetch(self) -> None: ...


async def test_mic_echo_arriving_before_system_is_suppressed() -> None:
    from helpers import load_wav

    speech = load_wav("speech.wav")
    # mic segment is transcribed first, system second: both say the same thing
    engine = ScriptedEngine(["what is quicksort", "What is quicksort?"])
    t = SegmentTranscriber(engine, probe_factory=silero_probe, echo_hold_s=0.2)
    for ch in ("mic", "system"):
        for f in chunks(speech, ch):
            t.feed(f)
    for ch in ("mic", "system"):
        t.feed(AudioFrames(np.zeros(16000, np.float32), ch, 100.0))
    t.close()
    out = [s async for s in t.segments()]
    assert [(s.channel, s.text) for s in out] == [("system", "What is quicksort?")]


async def test_distinct_mic_segment_is_kept_after_hold() -> None:
    from helpers import load_wav

    engine = ScriptedEngine(["my own reply"])
    t = SegmentTranscriber(engine, probe_factory=silero_probe, echo_hold_s=0.05)
    for f in chunks(load_wav("speech.wav"), "mic"):
        t.feed(f)
    t.feed(AudioFrames(np.zeros(16000, np.float32), "mic", 100.0))
    t.close()
    assert [(s.channel, s.text) for s in [x async for x in t.segments()]] == [
        ("mic", "my own reply")
    ]


async def test_mic_echo_arriving_after_system_is_suppressed() -> None:
    from helpers import load_wav

    speech = load_wav("speech.wav")
    engine = ScriptedEngine(["What is quicksort?", "what is quicksort"])
    t = SegmentTranscriber(engine, probe_factory=silero_probe, echo_hold_s=0.05)
    for ch in ("system", "mic"):
        for f in chunks(speech, ch):
            t.feed(f)
        t.feed(AudioFrames(np.zeros(16000, np.float32), ch, 100.0))
    t.close()
    out = [s async for s in t.segments()]
    assert [(s.channel, s.text) for s in out] == [("system", "What is quicksort?")]
