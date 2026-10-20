"""`cluelee doctor` checks that need the whole configuration: LLM round trip, speech engine,
brightness-key reception."""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import Callable

from cluelee.config import ConfigError, Settings, load_config
from cluelee.core.ports import LLMProvider
from cluelee.core.types import DoctorCheck, Prompt

KEY_WAIT_SECONDS = 10.0
CLOUD_ENGINES = ("deepgram", "openai")


def _settings() -> Settings:
    return load_config()


async def measure_ttft(llm: LLMProvider) -> float:
    """Seconds until the first text chunk of a one-token request."""
    prompt = Prompt(system="Reply with the single word: ok", user="ping")
    start = time.perf_counter()
    async for chunk in llm.stream(prompt):
        if chunk.text:
            return time.perf_counter() - start
    return time.perf_counter() - start


def check_llm(make_llm: Callable[[Settings], LLMProvider] | None = None) -> tuple[bool, str]:
    try:
        settings = _settings()
        if make_llm is None:
            from cluelee.llm.litellm_provider import LiteLLMProvider

            make_llm = LiteLLMProvider
        settings.llm.max_tokens = 1
        ttft = asyncio.run(measure_ttft(make_llm(settings)))
    except ConfigError as e:
        return False, str(e)
    except Exception as e:
        kind = getattr(e, "kind", None)
        message = getattr(e, "message", None) or type(e).__name__
        return False, f"{kind + ': ' if kind else ''}{message}"
    return True, f"{settings.llm.model} first token in {ttft * 1000:.0f} ms"


def check_stt_engine() -> tuple[bool, str]:
    try:
        settings = _settings()
        from cluelee.transcribe.engines import create_engine

        t = settings.transcription
        engine = create_engine(t.engine, t.model, t.language)
        if t.engine in CLOUD_ENGINES:
            engine.prefetch()  # raises when the API key is missing
            return True, f"{t.engine}: API key found"
        model = getattr(engine, "model", None)
        if isinstance(model, str):
            from huggingface_hub import snapshot_download

            snapshot_download(model, local_files_only=True)
            return True, f"{t.engine}: model {model} present"
        return True, f"{t.engine}: model loads on first use"
    except Exception as e:
        return False, f"{e} (run `cluelee transcribe prefetch` to download the model)"


def check_brightness_keys(
    wait: float = KEY_WAIT_SECONDS,
    make_source: Callable[..., object] | None = None,
    interactive: bool | None = None,
) -> tuple[bool, str]:
    """Ask the user to press brightness-up and wait for the event tap to see it."""
    if interactive is None:
        interactive = sys.stdin.isatty()
    if not interactive:
        return True, "skipped (not interactive); run `cluelee trigger test` to try the keys"
    import Quartz

    from cluelee.trigger.event_tap import AccessibilityError, EventTapTrigger

    settings = _settings()
    seen: list[str] = []
    source: EventTapTrigger = (make_source or EventTapTrigger)(
        settings.hotkeys, lambda key, action: seen.append(key)
    )  # type: ignore[assignment]
    try:
        source.start(lambda event: None)
    except AccessibilityError as e:
        return False, str(e)
    print(f"press the brightness-up key within {wait:.0f}s ...", flush=True)
    try:
        deadline = time.monotonic() + wait
        while not seen and time.monotonic() < deadline:
            Quartz.CFRunLoopRunInMode(Quartz.kCFRunLoopDefaultMode, 0.1, False)
    finally:
        source.stop()
    if seen:
        return True, f"received {seen[0]}"
    return False, (
        "no key received; use the fallback chords (hotkeys.chords) or enable Accessibility "
        "and Input Monitoring for this app"
    )


CHECKS: list[DoctorCheck] = [
    DoctorCheck("llm", check_llm),
    DoctorCheck("speech engine", check_stt_engine),
    DoctorCheck("brightness keys", check_brightness_keys),
]
