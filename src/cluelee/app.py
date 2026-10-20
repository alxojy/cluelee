"""Composition root: wires the ports to the answer flow and owns the threads.

Main thread: NSApplication run loop (overlay + event tap). Background thread: asyncio loop
(transcript consumer, screen capture, LLM). Trigger callbacks reach the loop through
`call_soon_threadsafe`; overlay calls hop back to the main thread inside the overlay.
"""

from __future__ import annotations

import asyncio
import fcntl
import os
import signal
import socket
import sys
import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, TextIO

import structlog

from cluelee.config import Settings, provider_of
from cluelee.core.ports import (
    AudioSource,
    LLMProvider,
    Overlay,
    Transcriber,
    TriggerSource,
)
from cluelee.core.types import ScreenImage
from cluelee.flow.answer import AnswerFlow
from cluelee.transcribe.buffer import TranscriptBuffer, label

log = structlog.get_logger()

SUPPORT_DIR = Path.home() / "Library" / "Application Support" / "Cluelee"
LOCK_NAME = "cluelee.lock"
SOCKET_NAME = "cluelee.sock"
ALREADY_RUNNING = "Cluelee is already running (use `cluelee stop` to quit it)."


# -- single instance --------------------------------------------------------------------


class AlreadyRunning(RuntimeError):
    pass


class InstanceLock:
    """An exclusive file lock plus a Unix socket that accepts a `quit` command."""

    def __init__(self, directory: Path = SUPPORT_DIR) -> None:
        self._dir = directory
        self._lock_file: Any = None
        self._server: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._closing = threading.Event()

    def acquire(self, on_quit: Callable[[], None]) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        lock_file = open(self._dir / LOCK_NAME, "w")  # noqa: SIM115 - held until release()
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lock_file.close()
            raise AlreadyRunning(ALREADY_RUNNING) from None
        self._lock_file = lock_file
        path = self._dir / SOCKET_NAME
        path.unlink(missing_ok=True)  # stale socket from a crashed run; we hold the lock
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(path))
        server.listen(4)
        server.settimeout(0.25)
        self._server = server
        self._thread = threading.Thread(target=self._serve, args=(on_quit,), daemon=True)
        self._thread.start()

    def _serve(self, on_quit: Callable[[], None]) -> None:
        assert self._server is not None
        while not self._closing.is_set():
            try:
                conn, _ = self._server.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            with conn:
                conn.settimeout(1.0)
                try:
                    command = conn.recv(16).strip()
                    if command == b"quit":
                        conn.sendall(b"ok\n")
                        on_quit()
                except OSError:
                    log.debug("instance.socket_error")

    def release(self) -> None:
        self._closing.set()
        if self._server is not None:
            self._server.close()
            self._server = None
            (self._dir / SOCKET_NAME).unlink(missing_ok=True)
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        if self._lock_file is not None:
            self._lock_file.close()  # also drops the flock
            self._lock_file = None


def send_stop(directory: Path = SUPPORT_DIR) -> bool:
    """Ask a running instance to quit; False if none is running."""
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(3.0)
    try:
        client.connect(str(directory / SOCKET_NAME))
        client.sendall(b"quit")
        return client.recv(16).strip() == b"ok"
    except OSError:
        return False
    finally:
        client.close()


# -- launch at login --------------------------------------------------------------------

SM_STATUS_ENABLED = 1


def set_launch_at_login(enabled: bool, service: Any = None) -> bool:
    """Register/unregister the app as a login item; True when the state now matches."""
    if service is None:
        from ServiceManagement import SMAppService

        service = SMAppService.mainAppService()
    is_enabled = service.status() == SM_STATUS_ENABLED
    if enabled == is_enabled:
        return True
    action = service.registerAndReturnError_ if enabled else service.unregisterAndReturnError_
    ok, error = action(None)
    if not ok:
        log.warning("launch_at_login.failed", enabled=enabled, error=str(error))
    return bool(ok)


# -- the app ----------------------------------------------------------------------------


@dataclass
class Ports:
    audio: AudioSource
    transcriber: Transcriber
    trigger: TriggerSource
    overlay: Overlay
    llm: LLMProvider
    screen: Callable[[], Awaitable[ScreenImage | None]]


class EchoOverlay:
    """Wraps an overlay and mirrors status and streamed text to `out` (`cluelee run --echo`)."""

    def __init__(self, inner: Overlay, out: TextIO, clock: Callable[[], float] = time.time) -> None:
        self._inner = inner
        self._out = out
        self._clock = clock
        self._first_token = False

    def _stamp(self) -> str:
        now = self._clock()
        return time.strftime("%H:%M:%S", time.localtime(now)) + f".{int(now * 1000) % 1000:03d}"

    def _say(self, text: str) -> None:
        print(text, file=self._out, flush=True)

    def show(self) -> None:
        self._inner.show()

    def hide(self) -> None:
        self._inner.hide()

    def toggle(self) -> None:
        self._inner.toggle()

    def scroll(self, direction: Literal["up", "down"]) -> None:
        self._inner.scroll(direction)

    def set_status(self, text: str) -> None:
        self._say(f"[{self._stamp()}] status: {text}")
        self._inner.set_status(text)

    def begin_answer(self) -> None:
        self._first_token = True
        self._inner.begin_answer()

    def append(self, text: str) -> None:
        if self._first_token:
            self._first_token = False
            self._say(f"[{self._stamp()}] first token")
        print(text, end="", file=self._out, flush=True)
        self._inner.append(text)

    def end_answer(self) -> None:
        print(file=self._out, flush=True)
        self._inner.end_answer()

    def add_transcript(self, who: str, text: str) -> None:
        stamp = time.strftime("%H:%M:%S", time.localtime(self._clock()))
        self._say(f"[{stamp}] {who}: {text}")
        forward = getattr(self._inner, "add_transcript", None)
        if forward is not None:
            forward(who, text)

    def clear_transcript(self) -> None:
        forward = getattr(self._inner, "clear_transcript", None)
        if forward is not None:
            forward()

    def toggle_transcript(self) -> None:
        forward = getattr(self._inner, "toggle_transcript", None)
        if forward is not None:
            forward()


class App:
    def __init__(
        self,
        settings: Settings,
        ports: Ports,
        *,
        stop_main_loop: Callable[[], None] = lambda: None,
    ) -> None:
        self.settings = settings
        self.ports = ports
        self._stop_main_loop = stop_main_loop
        self.buffer = TranscriptBuffer(settings.transcription.context_minutes)
        self.flow: AnswerFlow | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._consumer: asyncio.Task[None] | None = None
        self._stopped = False

    def start(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        self._thread = threading.Thread(
            target=loop.run_forever, name="cluelee-asyncio", daemon=True
        )
        self._thread.start()
        model = self.settings.llm.model
        self.flow = AnswerFlow(
            loop=loop,
            llm=self.ports.llm,
            overlay=self.ports.overlay,
            config=self.settings.answer,
            transcript=self.buffer.snapshot,
            clear_transcript=self._clear_transcript,
            screen=self.ports.screen,
            idle_status=f"Listening · {model}",
            on_quit=self.request_quit,
        )
        asyncio.run_coroutine_threadsafe(self._spawn_consumer(), loop).result(timeout=5.0)
        overlay = self.ports.overlay
        overlay.show()
        overlay.set_status(f"Listening · {model}")
        try:
            self.ports.audio.start(self.ports.transcriber.feed)
        except Exception as e:  # keep the hotkeys alive; the user sees why nothing is heard
            log.warning("audio.start_failed", error=str(e))
            overlay.set_status(f"audio error: {e}")
        self.ports.trigger.start(self.flow.handle_trigger)

    async def _spawn_consumer(self) -> None:
        self._consumer = asyncio.get_running_loop().create_task(self._consume())

    async def _consume(self) -> None:
        # Overlay transcript methods are optional capabilities (the `Overlay` port is frozen).
        add = getattr(self.ports.overlay, "add_transcript", None)
        try:
            async for segment in self.ports.transcriber.segments():
                self.buffer.add(segment)
                if add is not None and segment.final:
                    add(label(segment), segment.text)
        except Exception:
            log.exception("transcription.stopped")

    def _clear_transcript(self) -> None:
        self.buffer.clear()
        clear = getattr(self.ports.overlay, "clear_transcript", None)
        if clear is not None:
            clear()

    def request_quit(self) -> None:
        """Ask the main loop to end (safe from any thread)."""
        self._stop_main_loop()

    def stop(self) -> None:
        """Release the event tap, audio and overlay; idempotent."""
        if self._stopped:
            return
        self._stopped = True
        self.ports.trigger.stop()
        self.ports.audio.stop()  # no new frames from here on
        if self._loop is not None:
            # Cancel and await the consumer (and any answer) while the loop is still running, so
            # silero/torch is never entered during interpreter teardown.
            try:
                asyncio.run_coroutine_threadsafe(self._shutdown_tasks(), self._loop).result(
                    timeout=5.0
                )
            except Exception:
                log.warning("app.shutdown_incomplete")
        close = getattr(self.ports.transcriber, "close", None)
        if close is not None:
            close()
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self._loop is not None:
            self._loop.close()
        self.ports.overlay.hide()

    async def _shutdown_tasks(self) -> None:
        if self._consumer is not None:
            self._consumer.cancel()
        if self.flow is not None:
            await self.flow.aclose()
        if self._consumer is not None:
            await asyncio.gather(self._consumer, return_exceptions=True)


# -- real ports -------------------------------------------------------------------------


def build_ports(settings: Settings, echo: bool = False) -> Ports:
    """Real implementations; must run on the main thread (builds the overlay's web view)."""
    from PyObjCTools import AppHelper

    from cluelee.audio.capture import build_audio_source
    from cluelee.llm.capabilities import model_accepts_images
    from cluelee.llm.litellm_provider import LiteLLMProvider
    from cluelee.overlay.panel import OverlayOptions
    from cluelee.overlay.render import WebOverlay
    from cluelee.screen.capture import SCKScreenCapturer
    from cluelee.screen.context import ScreenContext, wants_image
    from cluelee.transcribe.engines import create_engine
    from cluelee.transcribe.pipeline import SegmentTranscriber
    from cluelee.trigger.event_tap import EventTapTrigger

    t = settings.transcription
    overlay: Overlay = WebOverlay(
        OverlayOptions.from_settings(settings.overlay), AppHelper.callAfter
    )
    if echo:
        overlay = EchoOverlay(overlay, sys.stdout)
    context = ScreenContext(
        SCKScreenCapturer(settings.screen.max_edge_px),
        settings.screen.mode,
        on_unavailable=lambda message: log.warning("screen.unavailable", message=message),
    )
    vision = wants_image(
        model_accepts_images(settings.llm.model, settings.llm.vision),
        provider_of(settings.llm.model),
        settings.screen.prefer_text_for,
    )
    return Ports(
        audio=build_audio_source(settings, lambda e: log.warning("audio.permission", error=str(e))),
        transcriber=SegmentTranscriber(create_engine(t.engine, t.model, t.language)),
        trigger=EventTapTrigger(settings.hotkeys),
        overlay=overlay,
        llm=LiteLLMProvider(settings),
        screen=lambda: context.get(vision),
    )


def relaunch() -> None:
    """Start a fresh process (a Screen Recording grant only applies after a relaunch)."""
    os.execv(sys.executable, [sys.executable, *sys.argv])


def run(settings: Settings, echo: bool = False, support_dir: Path = SUPPORT_DIR) -> int:
    """Run until quit; returns the process exit code."""
    from PyObjCTools import AppHelper, MachSignals

    from cluelee.onboarding import missing_steps, show_onboarding
    from cluelee.overlay.panel import ensure_accessory_app

    def stop_main_loop() -> None:
        AppHelper.callAfter(AppHelper.stopEventLoop)

    lock = InstanceLock(support_dir)
    try:
        lock.acquire(stop_main_loop)
    except AlreadyRunning as e:
        print(str(e), file=sys.stderr)
        return 1
    app: App | None = None
    try:
        ensure_accessory_app()
        set_launch_at_login(settings.app.launch_at_login)

        def start() -> None:
            nonlocal app
            app = App(settings, build_ports(settings, echo), stop_main_loop=stop_main_loop)
            app.start()

        steps = missing_steps(settings)
        controller = show_onboarding(steps, start, relaunch) if steps else None
        if controller is None:
            start()
        AppHelper.installMachInterrupt()
        MachSignals.signal(signal.SIGTERM, lambda _sig: AppHelper.stopEventLoop())
        # The full NSApplication loop: the console loop never dispatches window events, so the
        # onboarding buttons would do nothing. `controller` stays referenced until it returns.
        AppHelper.runEventLoop(installInterrupt=False)
        return 0
    finally:
        if app is not None:
            app.stop()
        lock.release()
