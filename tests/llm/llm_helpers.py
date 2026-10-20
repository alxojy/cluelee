from __future__ import annotations

import asyncio
from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any


def part(text: str | None) -> Any:
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])


class FakeStream:
    """Stands in for LiteLLM's CustomStreamWrapper."""

    def __init__(self, texts: Sequence[str], delay: float = 0.0, first_delay: float = 0.0):
        self.texts = list(texts)
        self.delay = delay
        self.first_delay = first_delay
        self.closed = False

    def __aiter__(self) -> FakeStream:
        return self

    async def __anext__(self) -> Any:
        if not self.texts:
            raise StopAsyncIteration
        await asyncio.sleep(self.first_delay if self.first_delay else self.delay)
        self.first_delay = 0.0
        return part(self.texts.pop(0))

    async def aclose(self) -> None:
        self.closed = True
