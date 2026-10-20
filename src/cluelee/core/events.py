"""Thread-safe publish/subscribe bus with a main-thread dispatch hook."""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

Handler = Callable[[Any], None]


def _run_inline(fn: Callable[[], None]) -> None:
    fn()


class EventBus:
    def __init__(self, call_on_main: Callable[[Callable[[], None]], None] = _run_inline) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)
        self._lock = threading.Lock()
        self._call_on_main = call_on_main

    def subscribe(self, topic: str, handler: Handler) -> Callable[[], None]:
        """Register `handler`; returns an unsubscribe function."""
        with self._lock:
            self._handlers[topic].append(handler)

        def unsubscribe() -> None:
            with self._lock:
                if handler in self._handlers[topic]:
                    self._handlers[topic].remove(handler)

        return unsubscribe

    def publish(self, topic: str, payload: Any = None) -> None:
        """Call every handler on the publishing thread; a failing handler never affects others."""
        with self._lock:
            handlers = list(self._handlers[topic])
        for handler in handlers:
            try:
                handler(payload)
            except Exception:
                log.exception("event handler failed", extra={"topic": topic})

    def call_on_main(self, fn: Callable[[], None]) -> None:
        """Run `fn` on the UI thread (AppHelper.callAfter in the app, inline in tests)."""
        self._call_on_main(fn)
