"""The answer state machine: trigger -> `Thinking…` -> context -> prompt -> streamed answer."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Literal

import structlog

from cluelee.config import AnswerConfig
from cluelee.core.ports import LLMProvider, Overlay
from cluelee.core.types import ScreenImage, TranscriptSegment, TriggerEvent
from cluelee.flow.prompt import compose
from cluelee.flow.session import Session

log = structlog.get_logger()

State = Literal["idle", "thinking", "answering", "error"]
THINKING = "Thinking…"
ANSWERING = "Answering"


def error_text(exc: BaseException) -> str:
    """Status-line text; `LLMError`s carry a `kind` (network, auth, ...) and a safe message."""
    kind = getattr(exc, "kind", None)
    message = getattr(exc, "message", None) or str(exc) or type(exc).__name__
    return f"{kind} error: {message}" if kind else f"error: {message}"


class AnswerFlow:
    """Handles trigger actions. `handle_trigger` may be called from any thread; it updates the
    overlay synchronously (so `Thinking…` appears before any await) and then schedules the
    work on `loop`.

    The overlay port is thread-safe in production (it hops to the main thread itself).
    """

    def __init__(
        self,
        *,
        loop: asyncio.AbstractEventLoop,
        llm: LLMProvider,
        overlay: Overlay,
        config: AnswerConfig,
        transcript: Callable[[], Sequence[TranscriptSegment]],
        clear_transcript: Callable[[], None],
        screen: Callable[[], Awaitable[ScreenImage | None]],
        idle_status: str = "Listening",
        on_quit: Callable[[], None] = lambda: None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._loop = loop
        self._llm = llm
        self._overlay = overlay
        self._cfg = config
        self._transcript = transcript
        self._clear_transcript = clear_transcript
        self._screen = screen
        self._idle_status = idle_status
        self._on_quit = on_quit
        self._clock = clock
        self.session = Session(config.history_turns)
        self.state: State = "idle"
        self._generation = 0
        self._task: asyncio.Task[None] | None = None

    # -- trigger entry point (any thread) -------------------------------------------------

    def handle_trigger(self, event: TriggerEvent) -> None:
        match event.action:
            case "answer":
                self._generation += 1
                generation = self._generation
                self.state = "thinking"
                self._overlay.show()
                self._overlay.set_status(THINKING)
                self._loop.call_soon_threadsafe(self._start, generation)
            case "clear":
                self._generation += 1
                generation = self._generation
                self._loop.call_soon_threadsafe(self._clear, generation)
            case "toggle_overlay":
                self._overlay.toggle()
            case "toggle_transcript":
                # Optional overlay capability, so the frozen `Overlay` port stays unchanged.
                toggle = getattr(self._overlay, "toggle_transcript", None)
                if toggle is not None:
                    toggle()
            case "scroll_up":
                self._overlay.scroll("up")
            case "scroll_down":
                self._overlay.scroll("down")
            case "quit":
                self._on_quit()

    async def wait_idle(self) -> None:
        """Wait until the latest scheduled answer has finished (for tests and shutdown)."""
        await asyncio.sleep(0)
        while self._task is not None and not self._task.done():
            await asyncio.wait({self._task})

    def cancel(self) -> None:
        """Cancel any in-flight answer (loop thread)."""
        if self._task is not None and not self._task.done():
            self._task.cancel()

    async def aclose(self) -> None:
        """Cancel any in-flight answer and wait for it to finish (loop thread)."""
        task = self._task
        self.cancel()
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)

    # -- loop thread ----------------------------------------------------------------------

    def _start(self, generation: int) -> None:
        if generation != self._generation:
            return  # superseded before it began
        self.cancel()
        self._task = self._loop.create_task(self._answer(generation))

    def _clear(self, generation: int) -> None:
        self.cancel()
        self._clear_transcript()
        self.session.clear()
        self.state = "idle"
        self._overlay.begin_answer()
        self._overlay.end_answer()
        self._overlay.set_status(self._idle_status)

    def _current(self, generation: int) -> bool:
        return generation == self._generation

    async def _answer(self, generation: int) -> None:
        overlay = self._overlay
        began = False
        parts: list[str] = []
        try:
            screen_task = asyncio.ensure_future(self._screen())
            try:
                segments = self._recent_transcript()
                screen = await screen_task
            finally:
                if not screen_task.done():
                    screen_task.cancel()
            prompt = compose(self._cfg, segments, screen, self.session.history())
            async for chunk in self._llm.stream(prompt):
                if not self._current(generation):
                    return
                if chunk.text:
                    if not began:
                        began = True
                        self.state = "answering"
                        overlay.begin_answer()
                        overlay.set_status(ANSWERING)
                    parts.append(chunk.text)
                    overlay.append(chunk.text)
            if not self._current(generation):
                return
            if not began:
                overlay.begin_answer()
            overlay.end_answer()
            self.session.add("".join(parts))
            self.state = "idle"
            overlay.set_status(self._idle_status)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("answer.failed", error=type(e).__name__)
            if self._current(generation):
                if began:
                    overlay.end_answer()
                self.state = "error"
                overlay.set_status(error_text(e))

    def _recent_transcript(self) -> list[TranscriptSegment]:
        cutoff = self._clock() - self._cfg.transcript_minutes * 60
        return [s for s in self._transcript() if s.end >= cutoff]
