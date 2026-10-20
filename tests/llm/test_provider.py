from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest
from llm_helpers import FakeStream

import cluelee.llm  # noqa: F401
from cluelee.config import Settings
from cluelee.core.types import Prompt, ScreenImage
from cluelee.llm.errors import LLMError
from cluelee.llm.litellm_provider import LiteLLMProvider


def settings(**llm: Any) -> Settings:
    return Settings.model_validate({"llm": llm})


async def collect(provider: LiteLLMProvider, prompt: Prompt) -> str:
    return "".join([c.text async for c in provider.stream(prompt)])


PROMPT = Prompt(system="sys", user="hi")
IMAGE = ScreenImage(image=b"jpegbytes", width=100, height=100, display_id=1)


class Calls(list[dict[str, Any]]):
    streams: dict[str, FakeStream]


@pytest.fixture
def acompletion(monkeypatch: pytest.MonkeyPatch) -> Calls:
    calls = Calls()
    streams: dict[str, FakeStream] = {}

    async def fake(**kwargs: Any) -> FakeStream:
        calls.append(kwargs)
        return streams.get(kwargs["model"]) or FakeStream(["Hel", "lo"])

    monkeypatch.setattr("litellm.acompletion", fake)
    calls.streams = streams
    return calls


def test_telemetry_disabled() -> None:
    import litellm

    assert litellm.telemetry is False
    assert litellm.success_callback == []


async def test_streams_text_and_passes_api_base(acompletion: Calls) -> None:
    p = LiteLLMProvider(
        settings(model="openai/my-model", api_base="http://localhost:8000/v1", max_tokens=50)
    )
    chunks = [c async for c in p.stream(PROMPT)]
    assert [c.text for c in chunks] == ["Hel", "lo", ""]
    assert chunks[-1].done
    call = acompletion[0]
    assert call["model"] == "openai/my-model"
    assert call["api_base"] == "http://localhost:8000/v1"
    assert call["max_tokens"] == 50
    assert call["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hi"},
    ]


async def test_first_chunk_delivered_before_stream_finishes(
    acompletion: Calls,
) -> None:
    acompletion.streams["anthropic/claude-sonnet-5-5"] = FakeStream(["a", "b"], delay=0.3)
    p = LiteLLMProvider(settings())
    start = time.monotonic()
    agen = p.stream(PROMPT)
    first = await anext(agen)
    assert first.text == "a"
    assert time.monotonic() - start < 0.5
    await agen.aclose()


async def test_vision_model_gets_image(acompletion: Calls, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("litellm.supports_vision", lambda model: True)
    p = LiteLLMProvider(settings())
    await collect(p, Prompt(system="s", user="u", image=IMAGE))
    content = acompletion[0]["messages"][1]["content"]
    assert content[0] == {"type": "text", "text": "u"}
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert p.warnings == []


async def test_text_only_model_drops_image_with_warning(
    acompletion: Calls, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("litellm.supports_vision", lambda model: False)
    p = LiteLLMProvider(settings(model="deepseek/deepseek-chat"))
    assert await collect(p, Prompt(system="s", user="u", image=IMAGE)) == "Hello"
    assert acompletion[0]["messages"][1]["content"] == "u"
    assert p.warnings == ["screenshot ignored: model has no vision"]


@pytest.mark.parametrize(
    ("override", "supported", "sent"), [("on", False, True), ("off", True, False)]
)
async def test_vision_override(
    acompletion: Calls,
    monkeypatch: pytest.MonkeyPatch,
    override: str,
    supported: bool,
    sent: bool,
) -> None:
    monkeypatch.setattr("litellm.supports_vision", lambda model: supported)
    p = LiteLLMProvider(settings(vision=override))
    await collect(p, Prompt(system="s", user="u", image=IMAGE))
    assert isinstance(acompletion[0]["messages"][1]["content"], list) is sent


def test_resize_caps_long_edge() -> None:
    from pathlib import Path

    from cluelee.llm.capabilities import resize_jpeg

    src = Path(__file__).parent / "fixtures" / "code_screenshot.png"
    img = ScreenImage(image=src.read_bytes(), width=3000, height=2000, display_id=0)
    out = resize_jpeg(img, max_edge=32)
    assert out[:2] == b"\xff\xd8"  # JPEG magic


async def test_first_token_timeout_falls_back(acompletion: Calls) -> None:
    acompletion.streams["anthropic/claude-sonnet-5-5"] = FakeStream(["slow"], first_delay=5)
    acompletion.streams["deepseek/deepseek-chat"] = FakeStream(["backup"])
    p = LiteLLMProvider(
        settings(first_token_timeout_s=0.1, fallback_models=["deepseek/deepseek-chat"])
    )
    assert await collect(p, PROMPT) == "backup"
    assert [c["model"] for c in acompletion] == [
        "anthropic/claude-sonnet-5-5",
        "deepseek/deepseek-chat",
    ]


async def test_no_fallback_after_first_chunk(acompletion: Calls) -> None:
    acompletion.streams["anthropic/claude-sonnet-5-5"] = FakeStream(
        ["a", "b"], delay=0.3, first_delay=0.01
    )
    p = LiteLLMProvider(
        settings(
            first_token_timeout_s=1, idle_timeout_s=0.05, fallback_models=["deepseek/deepseek-chat"]
        )
    )
    got: list[str] = []
    with pytest.raises(LLMError) as exc:
        async for c in p.stream(PROMPT):
            got.append(c.text)
    assert got == ["a"]
    assert exc.value.kind == "timeout"
    assert [c["model"] for c in acompletion] == ["anthropic/claude-sonnet-5-5"]


async def test_all_models_fail_reports_primary_error(acompletion: Calls) -> None:
    acompletion.streams["anthropic/claude-sonnet-5-5"] = FakeStream(["x"], first_delay=5)
    p = LiteLLMProvider(settings(first_token_timeout_s=0.05))
    with pytest.raises(LLMError) as exc:
        await collect(p, PROMPT)
    assert exc.value.kind == "timeout"
    assert "anthropic/claude-sonnet-5-5" in exc.value.message


async def test_stream_closed_on_completion_and_cancel(
    acompletion: Calls,
) -> None:
    s = FakeStream(["a", "b", "c"], delay=0.2)
    acompletion.streams["anthropic/claude-sonnet-5-5"] = s
    p = LiteLLMProvider(settings())

    async def consume() -> None:
        async for _ in p.stream(PROMPT):
            pass

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.3)
    t0 = time.monotonic()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert time.monotonic() - t0 < 0.5
    assert s.closed


async def test_missing_key_is_auth_error(
    acompletion: Calls, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "cluelee.llm.litellm_provider.get_secret", lambda provider: (None, "missing")
    )
    p = LiteLLMProvider(settings())
    with pytest.raises(LLMError) as exc:
        await collect(p, PROMPT)
    assert exc.value.kind == "auth"
    assert "ANTHROPIC_API_KEY" in exc.value.message
    assert "cluelee secrets set anthropic" in exc.value.message
    assert acompletion == []


def test_debug_info_suppressed() -> None:
    import litellm

    assert litellm.suppress_debug_info is True


async def test_reasoning_effort_default_sends_nothing(acompletion: Calls) -> None:
    await collect(LiteLLMProvider(settings()), PROMPT)
    assert "reasoning_effort" not in acompletion[0]


async def test_reasoning_effort_passed(acompletion: Calls) -> None:
    await collect(LiteLLMProvider(settings(reasoning_effort="low")), PROMPT)
    assert acompletion[0]["reasoning_effort"] == "low"


async def test_reasoning_effort_unsupported_retries_without(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import litellm

    calls: list[dict[str, Any]] = []

    async def fake(**kwargs: Any) -> FakeStream:
        calls.append(kwargs)
        if "reasoning_effort" in kwargs:
            raise litellm.exceptions.UnsupportedParamsError("nope", "anthropic", "m")
        return FakeStream(["ok"])

    monkeypatch.setattr("litellm.acompletion", fake)
    p = LiteLLMProvider(settings(reasoning_effort="high"))
    assert await collect(p, PROMPT) == "ok"
    assert len(calls) == 2 and "reasoning_effort" not in calls[1]


async def test_midstream_503_before_first_chunk_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import litellm

    class Failing(FakeStream):
        async def __anext__(self) -> Any:
            original = litellm.exceptions.ServiceUnavailableError("x", "anthropic", "m")
            raise litellm.exceptions.MidStreamFallbackError(
                "x", "m", "anthropic", original_exception=original
            )

    async def fake(**kwargs: Any) -> FakeStream:
        return Failing([]) if kwargs["model"].startswith("anthropic") else FakeStream(["backup"])

    monkeypatch.setattr("litellm.acompletion", fake)
    p = LiteLLMProvider(settings(fallback_models=["deepseek/deepseek-chat"]))
    assert await collect(p, PROMPT) == "backup"


async def test_unavailable_without_fallback_reports_kind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import litellm

    async def fake(**kwargs: Any) -> FakeStream:
        raise litellm.exceptions.ServiceUnavailableError("x", "anthropic", "m")

    monkeypatch.setattr("litellm.acompletion", fake)
    with pytest.raises(LLMError) as exc:
        await collect(LiteLLMProvider(settings()), PROMPT)
    assert exc.value.kind == "unavailable"
